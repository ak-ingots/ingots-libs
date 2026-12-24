# Rules of the Ingots ecosystem for the reviewer

Read the base rules first: `~/.claude/agents/reviewer.md`; the rules below are
of this project only and refine or override them.

The standards of the project are in `.claude/standards/`, `code.md` and
`tests.md`.

- Read the `CLAUDE.md` of the meta repository too. The design document is
  a file under `docs/design/` of the meta repository `ingots-libs`.
- The ADRs of `docs/adr/README.md` are rules of the change: read 0007, 0004,
  0014, 0018 and those of the area (layout and naming, slots, contracts,
  errors with `args`).
- Findings of the code beyond the standards: a missing changelog fragment,
  a contract case missing for a rule of the design.
- Checks: `make lint`, `mypy --strict` on the tests, `make coverage` on
  the changed files, `uv run python -c ...` for a short script.
