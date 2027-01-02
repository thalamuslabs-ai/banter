"""The models banter can run. Nothing here imports MLX."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    name: str  # what you type
    title: str
    repo: str  # on Hugging Face
    revision: str
    files: tuple[str, ...]  # all needed before it can start
    download_gb: float
    limits: str  # page about what to expect
    bits: tuple[int, ...]  # precisions of the language model, smallest first
    memory_gb: int  # smallest Mac we expect it to run on
    package: str  # the Python package that runs it
    card: str  # the default character, in assets
    takes_voice: bool = True  # can speak with the voice of a clip
    ascii_card: bool = False
    note: str = ""  # shown before every conversation


HARU = Model(
    name="haru",
    title="Haru-4B",
    repo="higurashi-ai/Haru-4B",
    revision="8d6e83bcd3701a76fc27a764965665da1df7da78",
    files=("config.json", "model.safetensors", "tokenizer.json"),
    download_gb=10.5,
    limits="https://docs.banter.thalamuslabs.ai/haru-4b#known-limits",
    bits=(8, 16),
    memory_gb=16,
    package="haru-speech-mlx",
    card="card_en.txt",
)
VOICECHAT = Model(
    name="voicechat",
    title="NemotronLabs VoiceChat",
    repo="mlx-community/NemotronLabs-VoiceChat-11B-8bit",  # NVIDIA's model, converted for Macs
    revision="446fc83f6cde720e7fd9ad7e29d7acb3adbb8967",
    files=(
        "config.json", "model-00001-of-00003.safetensors", "model-00002-of-00003.safetensors",
        "model-00003-of-00003.safetensors", "model.safetensors.index.json", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json",
    ),
    download_gb=13.9,
    limits="https://docs.banter.thalamuslabs.ai/voicechat#known-limits",
    bits=(8,),  # 4-bit forgets names, ignores instructions and breaks down sooner
    memory_gb=32,  # a guess: it needs about 16 GB, more than a 16 GB Mac has and about all a 24 GB Mac gives the GPU
    package="mlx-audio",
    card="voicechat_en.txt",  # mlx-audio's default. With the longer one in NVIDIA's README, it often never answers
    takes_voice=False,
    ascii_card=True,  # NVIDIA: "System prompts and API/tool responses must be ASCII-only"
    note="VoiceChat can break down after about 2 minutes. Starting fresh helps, but it then forgets what you said.",
)
MODELS = {model.name: model for model in (HARU, VOICECHAT)}
DEFAULT = HARU


def is_downloaded(model: Model) -> bool:
    from huggingface_hub import try_to_load_from_cache

    # A file that is missing gives None, and one known not to exist gives a marker object.
    return all(isinstance(try_to_load_from_cache(model.repo, file, revision=model.revision), str) for file in model.files)
