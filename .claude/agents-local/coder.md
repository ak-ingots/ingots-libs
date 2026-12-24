# Rules of the Ingots ecosystem for the coder

Read the base rules first: `~/.claude/agents/coder.md`; the rules below are of
this project only and refine or override them.

Its standards are in `.claude/standards/code.md`.

- Read the `CLAUDE.md` of the meta repository too. The design document is a
  file under `docs/design/` of the meta repository `ingots-libs`.
- Docs of a change: the README for consumers, the `CLAUDE.md` layout, a
  fragment in `changelog.d/`.
- Targets: `make format`, then `make check` (and the ones it names, such as
  `integration`). Coverage stays at or above 99%. A change of the core runs
  on its dependents too: `make dep-try OF=<repo>` in the meta repository.
- Never touch GitHub: no `gh`, no `scripts/pr`.
