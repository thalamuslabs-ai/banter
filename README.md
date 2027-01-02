<p align="center">
  <a href="https://banter.thalamuslabs.ai"><img src="https://banter.thalamuslabs.ai/icon.svg" alt="Banter, a parrot in headphones" width="200"></a>
</p>

<h1 align="center">banter</h1>

<p align="center">Talk with open voice models, right on your Mac.</p>

banter runs full-duplex voice models: they listen while they speak, like a person on a phone call. The model runs on your Mac, and your audio stays there.

> [!NOTE]
> banter is in early development. Its first model, Haru-4B, is a research model, not an assistant. Please read the [known limits](#known-limits) first.

## Download

You need:

- a Mac with Apple Silicon and macOS 14 or later
- [Homebrew](https://brew.sh) or [uv](https://docs.astral.sh/uv/)
- about 15 GB of free disk space, so the 10.5 GB model and everything it needs fit comfortably

With Homebrew:

```bash
brew install thalamuslabs-ai/tap/banter
```

Or with uv:

```bash
uv tool install banter-voice
```

Use one of them, not both. The package is called `banter-voice` on PyPI, and the command is `banter`. See how to [update or uninstall](https://docs.banter.thalamuslabs.ai/quickstart#update).

## Get started

```bash
banter run
```

1. If macOS asks, allow your terminal app to use the microphone.
2. The first time, banter asks before it downloads the model, about 10.5 GB. Press Return to accept.
3. When you see `Listening`, start talking.
4. Press R to start fresh, if the model gets stuck or strange. It then forgets what you said.
5. Press Ctrl-C to stop.

The model speaks with a built-in voice. To use another one, pass a clip of it with `--voice`: see [voices and characters](https://docs.banter.thalamuslabs.ai/voices-and-characters).

See the [command line](#command-line) section for all options, and for playing a recording to the model instead.

## Command line

Run `banter --help`, or `--help` after a command, for a short version of this section.

### `banter run`: talk to the model

```bash
banter run             # the default model, Haru-4B
banter run voicechat   # or choose one by name
```

banter asks before it downloads a model for the first time.

| Option | What it does |
| --- | --- |
| `--voice voice.wav` | A clip of the voice the model speaks with: at least 3 seconds of speech from one person. The default is the built-in voice. VoiceChat always uses its own voice. |
| `--bits 8` or `--bits 16` | Precision of the language model. For Haru-4B, the default is 16 on Macs with 32 GB of memory or more, otherwise 8. VoiceChat is always 8-bit. |
| `--card card.txt` | A text file describing the [character](https://docs.banter.thalamuslabs.ai/voices-and-characters#character) the model plays. |
| `--seed 1234` | Repeat the random choices of an earlier conversation. The default is random. |
| `--minutes 10` | Stop after this long. The default is 60. |
| `--record talk.wav` | Save the conversation, with you on the left and the model on the right. |
| `--report talk.json` | Save timing and memory numbers, the settings, and the text of what the model said. See [reports](https://docs.banter.thalamuslabs.ai/reports). |
| `--yes` | Download the model without asking first. |

### `banter infer`: use a recording

This plays a recording to the model and saves what it answers. It does not use your microphone or speakers.

```bash
banter infer conversation.wav reply.wav --stereo --report report.json
```

`conversation.wav` is you talking, with pauses for the model to answer. If a recording cannot be read, the error shows the command that converts it.

`--voice`, `--card`, `--report` and `--yes` work as above. The others are:

| Option | What it does |
| --- | --- |
| `--bits 8` or `--bits 16` | Precision of the language model. For Haru-4B, the default is always 8 here, whatever your Mac's memory. |
| `--seed 1234` | Make the run repeatable. |
| `--stereo` | Save both sides: you on the left, the model on the right. |
| `--realtime` | Feed the recording at the speed it was spoken, for realistic timings. |
| `--model haru` | Which model to use: a name from `banter list`, or a folder with Haru-4B's weights. The default is `haru`. |

The recording and the reply are required. The reply must be a `.wav` file.

### `banter list`: see the models

Shows every model you can use, how large its download is, whether it is already on your Mac, and where to read about its limits.

### `banter --version`

Prints the version of banter. Include it when you report a bug.

### Files

banter replaces a recording, reply or report that already exists. It refuses to overwrite one of its own inputs, and it does not create folders.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Finished, including a conversation you stopped with Ctrl-C |
| 1 | Something went wrong. The message starts with `banter:` |
| 2 | The command or an option is not valid |
| 130 | You pressed Ctrl-C outside a conversation, such as while the model was loading |

## Supported Macs

| Memory | Default precision | Peak model memory | What to expect |
| --- | --- | --- | --- |
| 32 GB or more | 16-bit | 11.5 GB | Better conversations |
| Less than 32 GB | 8-bit | 7.6 GB | Answers more slowly and says less |

## Known limits

Haru-4B is an open research model, and natural conversation is still a hard problem. In our 10-minute test at 16-bit on various Apple Silicon chips, banter kept up throughout: 99% of frames took under 56 ms of the 133 ms available, with no gaps after the first seconds.

What you may notice while talking:

- **Interruptions:** it hears you while it talks, but often finishes its thought before it gives way we are seeing an error rate of around 15%. The fix for this issue is in active development.
- **Answers:** it can get things wrong, and may now and then say something rude or disturbing. It has no assistant-style training.
- **Sound:** some conversations have garbled words or a rough start. Starting again uses a new random seed, which can help.
- **8-bit:** answers are shorter and slower than at 16-bit, and it can go quiet late in a long conversation.

Noticed something else? Please [open an issue](https://github.com/thalamuslabs-ai/banter/issues) with your Mac's chip and memory, and the precision and seed that banter prints. Every report helps.

## Models

| Model | Size | License | Status |
| --- | --- | --- | --- |
| [Haru-4B](https://huggingface.co/higurashi-ai/Haru-4B) | 4B | Apache 2.0 | ✅ **Live**, early |
| [NemotronLabs VoiceChat](https://huggingface.co/nvidia/NVIDIA-NemotronLabs-VoiceChat-11B) | 11B | OpenMDW 1.1 | ✅ **Live**, early, for fast Macs with 32 GB or more |
| [PersonaPlex](https://huggingface.co/nvidia/personaplex-7b-v1) | 7B | NVIDIA Open Model License, Hugging Face login needed | 📋 Planned next |
| [MiniCPM-o 4.5](https://huggingface.co/openbmb/MiniCPM-o-4_5) | 9B | Apache 2.0 | 📋 Planned after PersonaPlex |
| [MiniCPM-o 5.5](https://huggingface.co/openbmb/MiniCPM-o-5_5) | 35B | Apache 2.0 | 📋 Planned with MiniCPM-o 4.5, for Macs with 32 GB or more |
| [Moshi](https://huggingface.co/kyutai/moshiko-pytorch-bf16) | 7B | CC BY 4.0 | 📋 Planned after MiniCPM-o |

"Live" means you can talk to it through your Mac's microphone and speakers.

> [!IMPORTANT]
> Every model has its own limits. Before you use one, read its page in our documentation, which quotes what its makers say and adds what we saw in our tests: [Haru-4B](https://docs.banter.thalamuslabs.ai/haru-4b#known-limits) and [VoiceChat](https://docs.banter.thalamuslabs.ai/voicechat#known-limits).

### Not live yet

Other full-duplex voice models with downloadable weights. None of them works in banter today, and being listed is not a promise. The most popular come first, by downloads and likes on Hugging Face on Jan 2, 2027, counting converted copies too. Requests from users can change the order.

| Model | Size | License |
| --- | --- | --- |
| [Sophon-Realtime v2](https://huggingface.co/adventists-ai/Sophon-Realtime-v2-29B) | 29B | Apache 2.0 |
| [Haru-122B Preview](https://huggingface.co/higurashi-ai/Haru-122B-A10B-Preview) | 122B | Apache 2.0 |
| [AmphionLive 1.0](https://huggingface.co/AmphionLive/AmphionLive-1.0-9B) | 0.6B to 9B | Apache 2.0 |
| [Realtime-Venus](https://huggingface.co/inclusionAI/Realtime-Venus) | – | Apache 2.0 |
| [RightNow Duplex v0](https://huggingface.co/RightNowAI/duplex-v0) | – | Apache 2.0 |
| [Raon-SpeechChat](https://huggingface.co/KRAFTON/Raon-SpeechChat-9B) | 9B | CC BY-NC 4.0 |
| [LLM-jp-Moshi (Japanese)](https://huggingface.co/llm-jp/llm-jp-moshi-v1) | 7B | Apache 2.0 |
| [J-Moshi (Japanese)](https://huggingface.co/nu-dialogue/j-moshi-ext) | 7B | CC BY-NC 4.0 |
| [caramel-1](https://huggingface.co/naklecha/caramel-1) | 0.4B | Apache 2.0 |
| [Human-1 (Hindi)](https://huggingface.co/VoiceArena/Human-1) | 7B | CC BY 4.0 |
| [Duopra](https://huggingface.co/Chechen123/Duopra) | 9B | MIT, access request needed |
| [Rush-Omni](https://huggingface.co/swmt/Rush-2B) | 2B | Apache 2.0 |
| [Lychee-FD](https://huggingface.co/HIT-TMG/Lychee-FD) | 13B | Apache 2.0 |
| [BayLing-Duplex](https://huggingface.co/BayLing-Models/BayLing-Duplex) | – | none given |
| [Freeze-Omni](https://huggingface.co/VITA-MLLM/Freeze-Omni) | – | Apache 2.0 |
| [DuplexOmni](https://huggingface.co/MuyeHuang/DuplexOmni) | 35B | Apache 2.0 |
| [Awaken](https://huggingface.co/openmartdev/awaken-full-duplex) | 9B | Apache 2.0 |
| [Dialogue-to-Duplex (D2)](https://huggingface.co/penguinfish1688/dialogue-to-duplex) | – | none given |
| [F-Actor](https://huggingface.co/maikezu/f-actor) | 1B | Llama 3.2 |
| [Context Spanning](https://huggingface.co/mindlogicinc/context-spanning-7b) | 7B | NVIDIA Open Model License |

Checked on Dec 26, 2026, against each model's Hugging Face page. Sizes are approximate (– means we have not confirmed it), and licenses are as the authors state them; some do not allow commercial use. We list models that take in and produce speech themselves, not pipelines that chain speech-to-text, an LLM and text-to-speech. New ones appear often: [this community list](https://github.com/Ruiqi-Yan/Awesome-Full-Duplex-SDM) tracks more. [Tell us](https://github.com/thalamuslabs-ai/banter/issues) if one is missing.

## Privacy and voices

- banter does not send your audio anywhere. It uses the internet to download the model from Hugging Face.
- banter saves nothing from a conversation unless you ask. `--record` saves the sound of both sides, and `--report` saves what the model said, as text.
- Only use a voice you have the right to use.

## Documentation

The full documentation is at [docs.banter.thalamuslabs.ai](https://docs.banter.thalamuslabs.ai):

- [Quickstart](https://docs.banter.thalamuslabs.ai/quickstart)
- [Voices and characters](https://docs.banter.thalamuslabs.ai/voices-and-characters)
- [Command line reference](https://docs.banter.thalamuslabs.ai/cli)
- [Troubleshooting](https://docs.banter.thalamuslabs.ai/troubleshooting)

## Community and support

Found a bug, or want to suggest a model? [Open an issue](https://github.com/thalamuslabs-ai/banter/issues). For a bug, include your Mac's chip and memory, the macOS version, and the precision and seed that banter prints.

To report a security problem, see [SECURITY.md](https://github.com/thalamuslabs-ai/banter/blob/main/SECURITY.md) instead.

## Help us test

Results from other Macs help a lot. Have a two-minute conversation and save a report:

```bash
banter run --minutes 2 --report report.json
```

The [tester guide](https://claude.ai/artifact/K9StaS4SGaUu8kXdgt5o3D) shows what to say, what is normal and what to send back. You have already installed banter, so start at "What to try". The report contains what the model said, so check it before you share it.

## Contributing

See [CONTRIBUTING.md](https://github.com/thalamuslabs-ai/banter/blob/main/CONTRIBUTING.md) for how to set up, test and propose changes.

## Built with

- [MLX](https://github.com/ml-explore/mlx), Apple's machine learning framework
- [Haru](https://github.com/higurashi-ai/Haru) and its MLX package `haru-speech-mlx`, by Higurashi AI
- The built-in voice, from the [Unmute Voice Donation Project](https://huggingface.co/kyutai/tts-voices) by Kyutai. It is a shortened clip (`bevi.wav`), published under [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Thank you to the person who donated it!

## License

banter is under the [Apache License 2.0](https://github.com/thalamuslabs-ai/banter/blob/main/LICENSE). The models have their own licenses, listed above.
