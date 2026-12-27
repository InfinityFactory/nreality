# Contributing

Thanks for your interest! Bug reports and ideas are welcome.

## Pull requests and patches

This project does not accept code contributions: pull requests are closed
without being merged, and patches or diffs pasted into an issue are not applied,
copied or used as a starting point. Every change is written from scratch by the
maintainer. This keeps the copyright of the port in one hand.

So the most useful report is a description, not a fix: what happened, what you
expected, and the steps to make it happen. A fix that comes from your report is
credited to you in the [changelog](CHANGELOG.md).

You are free to change the port in a copy of your own, under the GPL: see
[LICENSING.md](LICENSING.md) and [TRADEMARKS.md](TRADEMARKS.md).

## Reporting a bug

Open an [issue](https://github.com/InfinityFactory/nreality/issues/new/choose)
with:

- the version;
- the emulator and its version, or the console and cartridge;
- the part of the demo, what happened, what you expected, and a picture if you
  can.

Reports from real consoles are especially useful.

## Working on the code (maintainer notes)

- Run `make test` and `make test-mesen` before every change is committed.
- Nothing may be written to video memory outside the vblank while the picture is
  on: the Mesen test checks it.
- Update `README.md` and `docs/PLAN.md` when something changes, and add a line to
  `CHANGELOG.md`.

## Style

- English for code, comments, messages and docs.
- Keep user-facing messages short and say what to do next.

The code is released under the [GNU General Public License, version
3](LICENSE).
