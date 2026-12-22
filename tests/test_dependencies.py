"""Haru's package puts no upper bound on its dependencies, so we check the ones that have broken it."""


def test_haru_can_use_the_installed_tokenizers():
    from haru_mlx.prompt import system_prompt_ids
    from haru_mlx.sampling import StreamDetokenizer
    from tokenizers import Tokenizer, models

    vocab = {"[UNK]": 0, "hello": 1}
    tokenizer = Tokenizer(models.WordLevel(vocab, unk_token="[UNK]"))
    assert system_prompt_ids(tokenizer, "hello") == [0]
    assert StreamDetokenizer(tokenizer, {0}).push(1) == "hello"
