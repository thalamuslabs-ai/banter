<img src=".github/logo.svg" alt="Banter, a parrot in headphones" width="160">

# banter

A local runtime for full-duplex voice models on Apple Silicon Macs. Early development.

## What works today

- `banter run` lets you talk with Haru-4B through your Mac's microphone and speakers.
- `banter infer` plays a recording to Haru-4B and saves what the model answers.

You need a Mac with Apple Silicon, macOS 14 or later, and [uv](https://docs.astral.sh/uv/). The first run downloads about 10.5 GB of weights.

### Talk to it

This needs the Command Line Tools (`xcode-select --install`) to build the audio helper.

```bash
uv sync
native/build.sh
uv run banter run --voice voice.wav
```

- `--voice`: a clip with at least 3 seconds of speech from one person. Only use a voice you have the right to use. Its words can leak into the conversation, so pick a neutral topic.
- `--bits 8` or `--bits 16`: the default is 16 on Macs with 32 GB of memory or more, otherwise 8.
- `--record talk.wav`: save the conversation, with you on the left and the model on the right. Nothing is saved without it.
- `--report talk.json`: save timing and memory numbers.
- Some conversations sound noisy, depending on the random seed. The seed and precision are shown at the start and end: please include them if you report one.

### Use a recording

```bash
uv run banter infer conversation.wav reply.wav --voice voice.wav --stereo --report report.json
```

- `conversation.wav`: you talking, with pauses for the model to answer.
- `--voice`: as above.
- `--bits 16`: use the published bfloat16 weights instead of 8-bit.
- `--realtime`: feed the recording at the speed it was spoken, for realistic timings.

If a recording cannot be read, the error shows the command that converts it.

## Models

**Haru-4B is the first live model.** "Live" means you can talk to it through your Mac's microphone and speakers.

| Model | Size | License | Status |
| --- | --- | --- | --- |
| [Haru-4B](https://huggingface.co/higurashi-ai/Haru-4B) | 4B | Apache 2.0 | ✅ **Live**, early: see the known limits below |
| [PersonaPlex](https://huggingface.co/nvidia/personaplex-7b-v1) | 7B | NVIDIA Open Model License, Hugging Face login needed | 📋 Planned next |

### Known limits of Haru-4B

- It often keeps talking when you interrupt it, and it can say things that are wrong or rude. It is a research model, not an assistant.
- It answers more slowly and says less at 8-bit. In one 10-minute test it almost stopped answering near the end.
- Tested on one Mac (M5 Pro), with the built-in microphone and speakers. Headphones have not been tested in a real conversation yet.

### Not live yet

Other full-duplex voice models with downloadable weights. None of them works in banter today, and being listed is not a promise. After PersonaPlex, we choose what comes next from what users ask for.

| Model | Size | License |
| --- | --- | --- |
| [AmphionLive 1.0](https://huggingface.co/AmphionLive/AmphionLive-1.0-9B) | 0.6B to 9B | Apache 2.0 |
| [Awaken](https://huggingface.co/openmartdev/awaken-full-duplex) | 9B | Apache 2.0 |
| [BayLing-Duplex](https://huggingface.co/BayLing-Models/BayLing-Duplex) | – | none given |
| [caramel-1](https://huggingface.co/naklecha/caramel-1) | 0.4B | Apache 2.0 |
| [Context Spanning](https://huggingface.co/mindlogicinc/context-spanning-7b) | 7B | NVIDIA Open Model License |
| [Dialogue-to-Duplex (D2)](https://huggingface.co/penguinfish1688/dialogue-to-duplex) | – | none given |
| [DuplexOmni](https://huggingface.co/MuyeHuang/DuplexOmni) | 35B | Apache 2.0 |
| [Duopra](https://huggingface.co/Chechen123/Duopra) | 9B | MIT, access request needed |
| [F-Actor](https://huggingface.co/maikezu/f-actor) | 1B | Llama 3.2 |
| [Freeze-Omni](https://huggingface.co/VITA-MLLM/Freeze-Omni) | – | Apache 2.0 |
| [Haru-122B Preview](https://huggingface.co/higurashi-ai/Haru-122B-A10B-Preview) | 122B | Apache 2.0 |
| [Human-1 (Hindi)](https://huggingface.co/VoiceArena/Human-1) | 7B | CC BY 4.0 |
| [J-Moshi (Japanese)](https://huggingface.co/nu-dialogue/j-moshi-ext) | 7B | CC BY-NC 4.0 |
| [LLM-jp-Moshi (Japanese)](https://huggingface.co/llm-jp/llm-jp-moshi-v1) | 7B | Apache 2.0 |
| [Lychee-FD](https://huggingface.co/HIT-TMG/Lychee-FD) | 13B | Apache 2.0 |
| [MiniCPM-o 4.5](https://huggingface.co/openbmb/MiniCPM-o-4_5) | 9B | Apache 2.0 |
| [Moshi](https://huggingface.co/kyutai/moshiko-pytorch-bf16) | 7B | CC BY 4.0 |
| [NemotronLabs VoiceChat](https://huggingface.co/nvidia/NVIDIA-NemotronLabs-VoiceChat-11B) | 11B | OpenMDW 1.1 |
| [Raon-SpeechChat](https://huggingface.co/KRAFTON/Raon-SpeechChat-9B) | 9B | CC BY-NC 4.0 |
| [Realtime-Venus](https://huggingface.co/inclusionAI/Realtime-Venus) | – | Apache 2.0 |
| [RightNow Duplex v0](https://huggingface.co/RightNowAI/duplex-v0) | – | Apache 2.0 |
| [Rush-Omni](https://huggingface.co/swmt/Rush-2B) | 2B | Apache 2.0 |
| [Sophon-Realtime v2](https://huggingface.co/adventists-ai/Sophon-Realtime-v2-29B) | 29B | Apache 2.0 |

Checked on Dec 26, 2026, against each model's Hugging Face page. Sizes are approximate (– means we have not confirmed it), and licenses are as the authors state them; some do not allow commercial use. We list models that take in and produce speech themselves, not pipelines that chain speech-to-text, an LLM and text-to-speech. New ones appear often: [this community list](https://github.com/Ruiqi-Yan/Awesome-Full-Duplex-SDM) tracks more. Tell us if one is missing.

## Tests

```bash
uv run pytest              # seconds, no weights needed
uv run pytest -m weights   # needs the weights and a GPU
native/build.sh && uv run pytest -m native   # the audio helper; needs the Command Line Tools
uv run pytest -m devices   # the audio helper with your microphone and speakers; silent
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see [SECURITY.md](SECURITY.md).

## License

banter is under the [Apache License 2.0](LICENSE). The models have their own licenses, listed above.
