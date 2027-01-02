"""NemotronLabs VoiceChat through ``mlx-audio``, restarted before and when it breaks down."""

from __future__ import annotations

import copy
import re
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from ..models import VOICECHAT
from ..resample import StreamResampler
from .base import FrameOut

SAMPLE_RATE = 24_000  # of the audio helper. The model hears 16 kHz and speaks at 22.05 kHz
FRAME_SECONDS = 0.08

LIMIT_NOTICE = "VoiceChat started fresh, as it does about every 2 minutes: it no longer knows what you said before"
STUCK_NOTICE = "VoiceChat stopped answering, so it started fresh: please say that again"
LOOP_NOTICE = "VoiceChat kept repeating itself, so it started fresh: please say that again"
MUTE_NOTICE = "VoiceChat lost its voice, so it started fresh: please say that again"
NOISE_NOTICE = "VoiceChat made noise instead of speech, so it started fresh: please say that again"


class Watch:
    """Decides when a conversation must start fresh. Times are in seconds.

    The model was trained on at most 2 minutes of sound. After that it repeats itself, goes silent and can
    get loud without words. In our tests replies began within 1 s, rarely 3 s, speech went on for at most
    7.5 s after its last text, and no frame of it was louder than -17 dBFS. The noise was around -8 dBFS.
    """

    SOFT_LIMIT = 100  # from here, at the first quiet moment
    HARD_LIMIT = 150
    QUIET_MOMENT = 1.0
    NO_REPLY = 5.0  # after you stop talking
    NO_REPLY_WHILE_TALKING = 45.0
    MIN_SPEECH = 0.5  # shorter sounds, such as a cough, need no reply
    WORDLESS = 10.0
    SOUNDLESS = 3.0  # after the first word of a reply
    LOOP_WORDS, LOOP_TIMES = 12, 3  # the same words in a row, this often. At 8 words, good conversations set it off
    LOUD_FRAMES = 3
    QUIET_DB, LOUD_DB = -45.0, -15.0

    def __init__(self):
        self._age = self._both_quiet = self._user_quiet = 0.0
        self._unanswered = self._waiting = 0.0  # your speech since the model's last text, and the time since it began
        self._wordless = 0.0
        self._loud = 0
        self._said = ""
        self._soundless: float | None = None  # time since a word that has had no sound yet

    def update(self, user: np.ndarray, reply: np.ndarray, text: str) -> str | None:
        """Take one frame of both sides. Returns what to tell the user if it is time to start fresh."""
        self._said += text
        text = re.search(r"\w", text)  # when it breaks down it can write only dots
        user_talks, reply_db = _db(user) > self.QUIET_DB, _db(reply)
        step = FRAME_SECONDS
        self._age += step
        self._user_quiet = 0.0 if user_talks else self._user_quiet + step
        self._both_quiet = 0.0 if user_talks or reply_db > self.QUIET_DB or text else self._both_quiet + step
        if text:
            self._unanswered = self._waiting = self._wordless = 0.0
        elif reply_db > self.QUIET_DB:
            self._wordless += step
        if reply_db > self.QUIET_DB:
            self._soundless = None
        elif self._soundless is not None:
            self._soundless += step
        elif text:
            self._soundless = 0.0
        if user_talks:
            self._unanswered += step
        if self._unanswered:
            self._waiting += step
        self._loud = self._loud + 1 if reply_db > self.LOUD_DB else 0

        if self._loud >= self.LOUD_FRAMES or self._wordless >= self.WORDLESS:
            return NOISE_NOTICE
        if self._soundless is not None and self._soundless >= self.SOUNDLESS:
            return MUTE_NOTICE
        if text and self._repeats():
            return LOOP_NOTICE
        expects_reply = self._unanswered >= self.MIN_SPEECH
        if expects_reply and (self._user_quiet >= self.NO_REPLY or self._waiting >= self.NO_REPLY_WHILE_TALKING):
            return STUCK_NOTICE
        if self._age >= self.HARD_LIMIT:
            return LIMIT_NOTICE
        if self._age >= self.SOFT_LIMIT and self._both_quiet >= self.QUIET_MOMENT and not expects_reply:
            return LIMIT_NOTICE
        return None

    def _repeats(self) -> bool:
        words = re.findall(r"[\w']+", self._said.lower())[:-1]  # the last word may not be complete yet
        runs = [words[i : i + self.LOOP_WORDS] for i in range(len(words) - self.LOOP_WORDS + 1)]
        return bool(runs) and runs.count(runs[-1]) >= self.LOOP_TIMES


class VoiceChatSession:
    """``fresh`` returns a new conversation that is ready to go, quickly enough to do between two frames."""

    TURN_GAP = 5  # frames without text, after which new text starts a new sentence

    def __init__(self, fresh):
        self._fresh = fresh
        self._begin()

    def _begin(self) -> None:
        self._stream = self._fresh()
        self._watch = Watch()
        self._to_model = StreamResampler(SAMPLE_RATE, 16_000)
        self._from_model = StreamResampler(22_050, SAMPLE_RATE)
        self._since_text: int | None = None  # None before the first text

    def start(self) -> FrameOut:
        # The reply to a frame comes with that frame, so the model has nothing to say before the first one.
        return FrameOut(np.zeros(VoiceChatBackend.frame_samples, np.float32), "", 0.0)

    def step(self, user_audio: np.ndarray) -> FrameOut:
        started = time.perf_counter()
        audio, text = self._stream(self._to_model(user_audio))
        reply = self._from_model(audio)
        notice = self._watch.update(user_audio, reply, text)
        text = self._spaced(text)
        if notice:
            reply, text = np.zeros_like(reply), text + " "
            self._begin()
        return FrameOut(reply, text, 1000 * (time.perf_counter() - started), notice or "")

    def _spaced(self, text: str) -> str:
        """Text of a new turn comes without a space in front."""
        if not text:
            if self._since_text is not None:
                self._since_text += 1
            return text
        new_turn = self._since_text is not None and self._since_text >= self.TURN_GAP
        self._since_text = 0
        return f" {text}" if new_turn and not text.startswith(" ") else text


class VoiceChatBackend:
    sample_rate = SAMPLE_RATE
    frame_samples = round(SAMPLE_RATE * FRAME_SECONDS)
    budget_ms = 1000 * FRAME_SECONDS

    def __init__(self, model):
        self._model = model

    @classmethod
    def load(cls, model: str | None = None, bits: int = 8) -> VoiceChatBackend:
        """Load from a local directory, or the pinned revision on Hugging Face."""
        if bits not in VOICECHAT.bits:
            raise ValueError(f"bits must be one of {VOICECHAT.bits}")
        from huggingface_hub import snapshot_download

        folder = Path(model or snapshot_download(VOICECHAT.repo, revision=VOICECHAT.revision, allow_patterns=list(VOICECHAT.files)))
        from mlx_audio.sts import load

        with _nothing_from_other_repos(folder):
            loaded = load(folder)
        _skip_unused_work(loaded)
        return cls(loaded)

    def session(self, voice: np.ndarray | None, card: str, seed: int | None) -> VoiceChatSession:
        """``voice`` is ignored: the model has one voice of its own."""
        import mlx.core as mx

        prepared = self._model.create_duplex_session(system_prompt=card, seed=0)
        _listen_in_16_bit(prepared)
        # The first frames compile the model's GPU code, which takes seconds. Do that now, on a copy.
        warm_up = _Stream(_copy(prepared))
        for _ in range(5):
            warm_up(np.zeros(prepared.frame_samples, np.float32))
        mx.random.seed(int.from_bytes(np.random.default_rng().bytes(4)) if seed is None else seed)
        return VoiceChatSession(lambda: _Stream(_copy(prepared)))


class _Stream:
    """One conversation: 80 ms of the user in, 80 ms of the reply and its text out."""

    def __init__(self, session):
        self._session = session

    def __call__(self, user: np.ndarray) -> tuple[np.ndarray, str]:
        events = self._session.push_audio(user, sample_rate=16_000)
        audio = next(np.array(event.samples) for event in events if event.kind == "audio")
        return audio, "".join(event.delta for event in events if event.kind == "assistant_text_delta")


def _copy(session):
    """A copy that shares the model but has its own memory of the conversation."""
    shared = (session.parent, session.model, session.tokenizer, session.config, session._conformer_stream.encoder)
    return copy.deepcopy(session, {id(part): part for part in shared})


def _skip_unused_work(model) -> None:
    """Leave out what does not change the reply. A frame takes about 66 instead of 71 ms on an M5 Pro.

    The same seed gives the same words, and sound that differs by less than -140 dB.
    """
    import mlx.core as mx
    from mlx_audio.sts.models.nemotron_voicechat.tts import MoGHead, apply_top_p

    class OneMeanMoGHead(MoGHead):
        """Picks one of 1,024 means, like the original, but computes only that one."""

        def infer(self, inputs, *, guidance_scale, top_p):
            for layer in self.mlp_stack:
                inputs = layer(inputs)
            if guidance_scale > 0:
                conditional, unconditional = mx.split(inputs, 2, axis=0)
                inputs = conditional + guidance_scale * (conditional - unconditional)
            log_probabilities = mx.log(mx.softmax(self.proj_logits(inputs), axis=-1))
            if 0 < top_p < 1:
                log_probabilities = apply_top_p(log_probabilities, top_p)
            chosen = mx.random.categorical(log_probabilities)
            weights = self.proj_mus.weight.reshape(self.num_predictions, self.low_rank, -1)[chosen]
            mean = mx.einsum("btol,btl->bto", self.low_mat[chosen], (weights @ inputs[..., None]).squeeze(-1))
            log_stds = mx.maximum(self.proj_logs(inputs), self.min_log_std)
            return mean * mx.exp(log_stds) + self.proj_else(inputs), log_stds

    model.tts_model.tts_model.mog_head.__class__ = OneMeanMoGHead

    # This part calls tools. We offer none, and then it always says "nothing".
    nothing = mx.zeros((1, 1, model.config.llm.vocab_size), mx.bfloat16)
    nothing[..., model.config.pad_token_id] = 1
    model.stt_model.pop("function_head")
    object.__setattr__(model.stt_model, "function_head", lambda hidden: nothing)
    mx.clear_cache()


def _listen_in_16_bit(session) -> None:
    """mlx-audio 0.6.13 feeds 32-bit sound to the 16-bit listening part, which converts its weights on every
    frame. Converting the sound instead takes a frame about 14 ms less on an M5 Pro."""
    session._mel_stream = _SixteenBit(session._mel_stream)


class _SixteenBit:
    def __init__(self, mel_stream):
        self._mel_stream = mel_stream

    def push(self, samples):
        import mlx.core as mx

        return self._mel_stream.push(samples).astype(mx.bfloat16)


@contextmanager
def _nothing_from_other_repos(folder: Path):
    """mlx-audio 0.6.13 looks up the language model's settings and tokenizer in NVIDIA's own repo, without a
    pinned revision and even when offline. The downloaded folder has the same ones."""
    from mlx_audio.sts.models.nemotron_voicechat import config, model
    from transformers import PreTrainedTokenizerFast

    def post_load_hook(loaded, model_path):
        tokenizer = PreTrainedTokenizerFast.from_pretrained(folder)
        tokenizer.bos_token, tokenizer.eos_token, tokenizer.pad_token = "<s>", "</s>", "<SPECIAL_12>"
        loaded.tokenizer = tokenizer
        loaded.tts_model.set_tokenizer(tokenizer)
        return loaded

    before = config._llm_config, model.Model.__dict__["post_load_hook"]
    config._llm_config = lambda settings, name: settings["text_config"]
    model.Model.post_load_hook = staticmethod(post_load_hook)
    try:
        yield
    finally:
        config._llm_config, model.Model.post_load_hook = before


def _db(audio: np.ndarray) -> float:
    return 20 * np.log10(np.sqrt(np.mean(np.square(audio, dtype=np.float64))) + 1e-9)
