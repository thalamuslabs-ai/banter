"""Checks the parts of other packages that the models rely on.

Haru's package puts no upper bound on its dependencies, and VoiceChat's backend replaces internals of mlx-audio.
scripts/smoke_wheel.sh also runs these, against the newest versions a user would get."""


def test_haru_can_use_the_installed_tokenizers():
    from haru_mlx.prompt import system_prompt_ids
    from haru_mlx.sampling import StreamDetokenizer
    from tokenizers import Tokenizer, models

    vocab = {"[UNK]": 0, "hello": 1}
    tokenizer = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
    assert system_prompt_ids(tokenizer, "hello") == [0]
    assert StreamDetokenizer(tokenizer, {0}).push(1) == "hello"


def test_mlx_audio_still_has_the_parts_we_replace():
    from mlx_audio.sts import load  # noqa: F401
    from mlx_audio.sts.models.nemotron_voicechat import config, model, streaming, tts  # noqa: F401
    from transformers import PreTrainedTokenizerFast  # noqa: F401

    from banter.backends.voicechat import _nothing_from_other_repos

    assert callable(tts.apply_top_p) and callable(tts.MoGHead.infer)
    before = config._llm_config, model.Model.post_load_hook
    with _nothing_from_other_repos("folder"):
        assert config._llm_config({"text_config": {"a": 1}}, "nvidia/x") == {"a": 1}
        assert model.Model.post_load_hook is not before[1]
    assert (config._llm_config, model.Model.post_load_hook) == before
