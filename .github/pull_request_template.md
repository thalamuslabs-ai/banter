<!--
Title: start with feat:, fix:, docs:, test: or build:, and say what changes for the user.
It becomes the commit message. For example: "fix: carry on after the audio devices change"
For anything beyond a bug fix or a small documentation change, please open an issue first.
-->

## What

<!-- What is different for the user now. -->

## Why

<!-- The problem this solves. Link the issue if there is one: "Fixes #123". -->

## How

<!-- How the change works, and anything reviewers should look at closely. -->

## Tests

<!--
Tick the groups you ran. GitHub runs the first two, but cannot run the others.
Below the list, add any checks by hand, and what you did not test.
For performance changes, include numbers from --report, before and after.
-->

- [ ] `uv run pytest`
- [ ] `uv run pytest -m native` (changes to `native/`, `helper.py` or packaging)
- [ ] `uv run pytest -m devices` (changes to how audio devices are used)
- [ ] `uv run pytest -m weights` (changes to `backends/`)

## Checklist

- [ ] The change is small and about one thing
- [ ] New behavior has tests
- [ ] The documentation in `docs/` matches what users now see
- [ ] Any new dependency is explained above
- [ ] Attached recordings and reports contain nothing private

<!-- See CONTRIBUTING.md for details. -->
