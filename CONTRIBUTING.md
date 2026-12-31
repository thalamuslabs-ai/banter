# Contributing to banter

Thank you for your interest in banter! Here is how to get started.

## Set up

You need a Mac with Apple Silicon, macOS 14 or later, [uv](https://docs.astral.sh/uv/) and the Command Line Tools (`xcode-select --install`).

```bash
uv sync
native/build.sh   # builds the audio helper; run it again after changing anything in native/
uv run pytest
```

The [README](README.md#get-started) shows how to talk to a model.

## What helps most

- **Bugs:** banter stops working, gives an unclear error, or sounds wrong. Include your Mac's chip and memory, the macOS version, `uv run banter --version`, and the precision and seed that banter prints.
- **Performance:** faster frames, less delay or less memory. Include numbers from `--report`, before and after.
- **Results from other Macs:** they show us where banter runs well and what to improve. See [Help us test](README.md#help-us-test).
- **Security problems:** do not open a public issue. See [SECURITY.md](SECURITY.md).

A `--record` file contains your voice, and a `--report` file contains what the model said. Check both before you share them.

### Harder to accept

- **New features and options:** each one has to be maintained, and is hard to remove once people rely on it.
- **New models:** please open an issue first, so we can check the license, the speed and the work needed.
- **Large refactors:** they take long to review.
- **Voice cloning features.**

## Proposing a larger change

For anything beyond a bug fix or a small documentation change, please open an issue before you write the code. It saves you from working on something we cannot accept. Explain:

- the problem, rather than your solution
- why it matters, and who would use the change
- how you would test it

## Pull requests

- All changes go through a pull request to `main`. Keep each one small and about one thing.
- We squash each pull request into one commit, so its title becomes the commit message.
- Start the title with `feat:`, `fix:`, `docs:`, `test:` or `build:`, and say what changes for the user. For example: `fix: carry on after the audio devices change`.

### Tests

Please include tests, and test behavior rather than implementation. Run the groups your change touches, and say in the pull request which ones you ran:

| Command | Needs | Run it when you change |
| --- | --- | --- |
| `uv run pytest` | nothing extra | anything |
| `uv run pytest -m native` | the audio helper | `native/`, `helper.py` or packaging |
| `uv run pytest -m devices` | the audio helper, a microphone and speakers | how audio devices are used |
| `uv run pytest -m weights` | the Haru-4B weights (10.5 GB) | `backends/` |

GitHub runs the first two groups on every pull request and every commit on `main`, then builds the wheel, installs it and starts it. It cannot run the other two, so please run those yourself.

### Documentation

The documentation is in `docs/`. Update it in the same pull request when you change what users see. The tests fail if an option or a report field is missing there.

### New dependencies

Please add them sparingly. Explain why one is needed, and what you tried without it.

### License

banter uses the [Apache License 2.0](LICENSE). Unless you say otherwise, what you contribute is under the same license. Only submit work that you have the right to share.

## Need help?

Open an issue and ask.
