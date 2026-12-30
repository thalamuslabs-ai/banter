<p align="center">
  <a href="https://banter.thalamuslabs.ai"><img src=".github/logo.svg" alt="Banter, a parrot in headphones" width="200"></a>
</p>

<h1 align="center">banter</h1>

<p align="center">Talk with open voice models, right on your Mac.</p>

banter runs full-duplex voice models: they listen while they speak, like a person on a phone call. The model runs on your Mac, and your audio stays there.

> [!NOTE]
> banter is in early development. Its first model, Haru-4B, is a research model, not an assistant. Please read the [known limits](#known-limits) first.

## Download

You need:

- a Mac with Apple Silicon and macOS 14 or later
- [uv](https://docs.astral.sh/uv/): `curl -LsSf https://astral.sh/uv/install.sh | sh`, then open a new Terminal window
- the Command Line Tools (`xcode-select --install`), to build the audio helper
- about 15 GB of free disk space: the model alone takes 10.5 GB

```bash
git clone https://github.com/thalamuslabs-ai/banter.git
cd banter
uv sync
native/build.sh
```

## Get started

banter does not come with a voice yet, so you need a short clip of one. [Record a clip](https://docs.banter.thalamuslabs.ai/voices-and-characters#record-a-clip) and save it as `voice.wav` in the `banter` folder. Then run:

```bash
uv run banter run --voice voice.wav
```

`voice.wav` is a clip of the voice the model will speak with: at least 3 seconds of speech from one person. Its words can leak into the conversation, so pick a neutral topic. See [privacy and voices](#privacy-and-voices) for which voices you may use.

1. The first run downloads about 10.5 GB of weights.
2. If macOS asks, allow your terminal app to use the microphone.
3. When you see `Listening`, start talking.
4. Press Ctrl-C to stop. Do not use Ctrl-Z: it leaves the microphone on.

See the [command line reference](https://docs.banter.thalamuslabs.ai/cli) for all options, and for playing a recording to the model instead.

## Supported Macs

| Memory | Default precision | Peak model memory | What to expect |
| --- | --- | --- | --- |
| 32 GB or more | 16-bit | 11.5 GB | Better conversations |
| Less than 32 GB | 8-bit | 7.6 GB | Answers more slowly and says less |

We test on M1 Pro and M5 Pro chips with at least 32 GB of memory. Macs with less memory, and headphones, still need testing.

## Known limits

Haru-4B is an open research model, and natural conversation is still a hard problem. In our 10-minute test at 16-bit on an M5 Pro, banter kept up throughout: 99% of frames took under 56 ms of the 133 ms available, with no gaps after the first seconds.

What you may notice while talking:

- **Interruptions:** it hears you while it talks, but often finishes its thought before it gives way.
- **Answers:** it can get things wrong, and may now and then say something rude or disturbing. It has no assistant-style training.
- **Sound:** some conversations have garbled words or a rough start. Starting again uses a new random seed, which can help.
- **8-bit:** answers are shorter and slower than at 16-bit, and it can go quiet late in a long conversation.

Noticed something else? Please [open an issue](https://github.com/thalamuslabs-ai/banter/issues) with your Mac's chip and memory, and the precision and seed that banter prints. Every report helps.

## Models

| Model | Size | License | Status |
| --- | --- | --- | --- |
| [Haru-4B](https://huggingface.co/higurashi-ai/Haru-4B) | 4B | Apache 2.0 | ✅ **Live**, early |
| [PersonaPlex](https://huggingface.co/nvidia/personaplex-7b-v1) | 7B | NVIDIA Open Model License, Hugging Face login needed | 📋 Planned next |

"Live" means you can talk to it through your Mac's microphone and speakers. We also keep a [list of other full-duplex models](https://docs.banter.thalamuslabs.ai/models) that do not work in banter yet.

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

To report a security problem, see [SECURITY.md](SECURITY.md) instead.

## Help us test

Results from other Macs help a lot. Have a two-minute conversation and save a report:

```bash
uv run banter run --voice voice.wav --minutes 2 --report report.json
```

The [tester guide](https://claude.ai/artifact/K9StaS4SGaUu8kXdgt5o3D) shows what to say, what is normal and what to send back. You have already installed banter, so start at "What to try". The report contains what the model said, so check it before you share it.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to set up, test and propose changes.

## Built with

- [MLX](https://github.com/ml-explore/mlx), Apple's machine learning framework
- [Haru](https://github.com/higurashi-ai/Haru) and its MLX package `haru-speech-mlx`, by Higurashi AI

## License

banter is under the [Apache License 2.0](LICENSE). The models have their own licenses, listed above.
