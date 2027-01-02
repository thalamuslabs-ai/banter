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


HARU = Model(
    name="haru",
    title="Haru-4B",
    repo="higurashi-ai/Haru-4B",
    revision="8d6e83bcd3701a76fc27a764965665da1df7da78",
    files=("config.json", "model.safetensors", "tokenizer.json"),
    download_gb=10.5,
    limits="https://docs.banter.thalamuslabs.ai/haru-4b#known-limits",
)
MODELS = {model.name: model for model in (HARU,)}
DEFAULT = HARU


def is_downloaded(model: Model) -> bool:
    from huggingface_hub import try_to_load_from_cache

    # A file that is missing gives None, and one known not to exist gives a marker object.
    return all(isinstance(try_to_load_from_cache(model.repo, file, revision=model.revision), str) for file in model.files)
