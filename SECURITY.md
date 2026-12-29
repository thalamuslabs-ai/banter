# Security

We take the security of banter seriously, all the more because it uses your microphone.

## Reporting a vulnerability

Please do not open a public issue. Instead, [report it privately on GitHub](https://github.com/thalamuslabs-ai/banter/security/advisories/new), and give us reasonable time to fix it before you make it public.

Please include:

- what the problem is
- the steps to reproduce it
- what an attacker could do with it
- any way you know to avoid it

banter is in early development, so only the latest version gets security fixes.

## How banter handles your audio

- The model runs on your Mac. banter does not send your audio anywhere.
- banter saves a conversation only if you ask for it with `--record`. A `--report` file contains what the model said.
- banter downloads the model weights from Hugging Face.

If you find a case where any of this is not true, please report it as a vulnerability.

## Staying safe

- Use the latest version of banter.
- Only load models from sources you trust.
- Recordings and reports are ordinary, unencrypted files. Delete the ones you no longer need.
