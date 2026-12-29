# Command line

Run `uv run banter --help`, or `--help` after a command, for a short version of this page.

## `banter run`: talk to the model

```bash
uv run banter run --voice voice.wav
```

| Option | What it does |
| --- | --- |
| `--voice voice.wav` | Required. A clip of the voice the model speaks with: at least 3 seconds of speech from one person. |
| `--bits 8` or `--bits 16` | Precision of the language model. The default is 16 on Macs with 32 GB of memory or more, otherwise 8. |
| `--card card.txt` | A text file describing the character the model plays. |
| `--seed 1234` | Repeat the random choices of an earlier conversation. The default is random. |
| `--minutes 10` | Stop after this long. The default is 60. |
| `--record talk.wav` | Save the conversation, with you on the left and the model on the right. |
| `--report talk.json` | Save timing and memory numbers, the settings, and the text of what the model said. |

## `banter infer`: use a recording

This plays a recording to the model and saves what it answers. It does not use your microphone or speakers.

```bash
uv run banter infer conversation.wav reply.wav --voice voice.wav --stereo --report report.json
```

`conversation.wav` is you talking, with pauses for the model to answer. If a recording cannot be read, the error shows the command that converts it.

`--voice`, `--card` and `--report` work as above. The others are:

| Option | What it does |
| --- | --- |
| `--bits 8` or `--bits 16` | Precision of the language model. The default is always 8 here, whatever your Mac's memory. |
| `--seed 1234` | Make the run repeatable. |
| `--stereo` | Save both sides: you on the left, the model on the right. |
| `--realtime` | Feed the recording at the speed it was spoken, for realistic timings. |
| `--model folder` | Load the model from a folder instead of downloading Haru-4B. |
