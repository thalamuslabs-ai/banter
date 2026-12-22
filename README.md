# banter

A local runtime for full-duplex voice models on Apple Silicon Macs. Early development.

## What works today

`banter infer` plays a recording to Haru-4B and saves what the model answers. Live conversation is not built yet.

You need a Mac with Apple Silicon and [uv](https://docs.astral.sh/uv/). The first run downloads about 10.5 GB of weights.

```bash
uv sync
uv run banter infer conversation.wav reply.wav --voice voice.wav --stereo --report report.json
```

- `conversation.wav`: you talking, with pauses for the model to answer.
- `--voice`: a clip with at least 3 seconds of speech from one person. Only use a voice you have the right to use.
- `--bits 16`: use the published bfloat16 weights instead of 8-bit.
- `--realtime`: feed the recording at the speed it was spoken, for realistic timings.

If a recording cannot be read, the error shows the command that converts it.

## Tests

```bash
uv run pytest              # seconds, no weights needed
uv run pytest -m weights   # needs the weights and a GPU
```
