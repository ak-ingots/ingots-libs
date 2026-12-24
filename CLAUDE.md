# CLAUDE.md

Guidance for Claude Code in the Ingots meta repository and every ecosystem
repository cloned next to it. Keep it under 200 lines; link to the ADRs and
READMEs instead of repeating them. A session of the ecosystem starts here, so
a package `CLAUDE.md` repeats nothing of this one nor of the ADRs: it holds
what is of its package, sections What this is, Layout, Commands, Rules (of
this package), Design, and points here for the rest. A part too large for it
gets a `CLAUDE.md` of its own, and the map of a large package goes to
`docs/contributing/architecture.md`; the build keeps every `CLAUDE.md` out
of the wheel (`wheel-exclude`).

## Layout

This repository tracks only its own files (`.gitignore` starts with `/*` and
whitelists them). Sibling directories listed in `repos.txt` are independent
git repositories; `make clone`, `pull`, `status`, `check`, `prs`, `ci` run
over all of them. Directories not in `repos.txt` (e.g. `ingots-current/`, a
clone of the previous implementation, or `designs/`) are local scratch.
`make check-prototypes` is this repository's own check, the one its CI runs:
the design prototypes run, and mypy reports exactly the lines they mark
`# error:`. `.github/workflows/` also holds what the release workflows of the
packages call: `dependents` and `index-test`; `.github/actions/setup-buf` puts
the Buf CLI the ecosystem pins on the PATH of an addon's CI, and `make buf`
into `.cache/` here, `make check` passing it on as `BUF`.

## GitHub access

The organization is `ak-ingots`. gh and git authenticate with a dedicated
token exported as `GH_TOKEN` by this repository's `.envrc` (git-ignored). The
Bash tool does not load direnv, so run network commands as

```bash
direnv exec /home/bee/work/ingots-libs gh ...
direnv exec /home/bee/work/ingots-libs git push ...
```

git uses `gh auth git-credential`, so pushes pick the token up too. Never read
`.envrc` files or the token file.

## Commits

Never commit, amend, push, open a pull request, tag or rewrite history on
your own initiative. Prepare the change, show a summary and the proposed
message, and wait for an explicit approval of that commit; one approval does
not extend to the next. Never merge a pull request: the user does
(`gh pr merge` is denied). This holds in every repository of the ecosystem.

## History

- `main` and `release/X.Y` are protected in every repository by the ruleset
  "Protect main and release branches": no direct push, force push or
  deletion; changes land through pull requests only, squash-merged, keeping
  the history linear. Where a repository has CI, its checks must pass on a
  branch up to date with `main`.
- Every change goes on its own branch and pull request, one reviewable change
  each. The squash commit takes the PR title and description, so write them
  as the commit message, lines within 72 columns; keep the branch to one
  commit so the PR shows what will land. The `Co-Authored-By` trailer goes
  in the branch commit only: GitHub carries it to the end of the squash
  commit, after the description.
- A design and its code are proven before they land: nothing of them is
  committed or released until the code works on checkouts in every package
  the design names; then their pull requests are opened together.
- Before pushing a branch, rebase it onto the current `main` and run
  `make check`; pushing what CI will reject only wastes a run.
- After the user merges, switch to `main`, pull and delete the local branch.
- `scripts/` takes each step of this routine in one call, its header
  telling how: `pr` checks, commits, pushes and opens the pull request,
  `-p` naming what it is part of, the design or the pull request of a
  change spanning repositories, so that GitHub links them back,
  `ci` waits for the checks or a release and prints a line (run it in the
  background), `merged` pulls `main` and deletes the branch, `release` and
  `tag` make a release; `.claude/settings.json` allows all but `tag`,
  which publishes, to TestPyPI unchecked. `make hooks`
  (run by `make clone`) points git at `hooks/` in every repository:
  pre-commit runs `make lint test` (`check-prototypes` here), commit-msg
  keeps the message within 72 columns; `git commit -n` skips them for a
  draft.
- A new repository gets the same ruleset and merge settings: squash merging
  only, PR title and description as the commit, head branches deleted after
  merge, the update of a PR branch always suggested. The ruleset requires
  every job of its CI by name: GitHub adds none on its own.

## Models and agents

The model of a session is `opusplan` (`.claude/settings.json`): Opus in plan
mode, Sonnet out of it. Each step goes to the model it needs, the agents in
`.claude/agents/` taking theirs; `tester`, `coder`, `reviewer` and the skill
`debugging` are generic and live in `~/.claude/` of the host, their rules
for this ecosystem in `.claude/agents-local/<agent>.md`:

1. A design, an ADR, a decision on an API: in plan mode, with the user,
   until the user accepts it; then out of plan mode the design is written.
2. A slice of an accepted design: the session reads it and the code it
   touches, then proposes a flow with its reason in a line, and the user
   may change it. The brief (`.claude/brief-template.md`) is written by the
   session for each agent: it starts with none of the conversation, and
   it names the keys of the standards (`Standards: python`) the agents load
   from `~/.claude/standards/`, those of the ecosystem being in
   `.claude/standards/`. Each reads the brief and the prototype whole, of
   the document the sections named; the change stays uncommitted.
   - Bugfix: the skill `debugging`, then `tester` (one test that
     reproduces it), `coder`, `make check`; `reviewer` only for a security,
     a storage or a public API.
   - Improvement of code in place, behaviour kept: `make check` before,
     the change by the session, `make check` after, then step 3; where no
     test covers the place, Light.
   - Bootstraps (the templates of a `py_bootstrap/` package): the flow of
     `.claude/flows/bootstraps.md` here, not of `~/.claude/flows/`; read it.
   - Micro: a few lines, behaviour clear, no new public API: the session
     itself, then `make check`.
   - Light: one repository, a rule of an existing design or ADR, no new
     public API: `tester`, `coder`, then step 3 with the breaking of
     a few rules; no review of the tests.
   - Full: a new public API, a design just accepted, several repositories,
     a security or a storage rule: `reviewer` in its mode of the design
     (the session takes its questions to the user), `tester` (Sonnet:
     tests from the stories, before any code, as a table story, tests, why
     they fail), `reviewer` in its mode of the tests, `tester` fixing what
     it finds, `coder` (Sonnet: story by story until they pass,
     changing no test), then step 3.
   A hook blocks the tester's write outside `tests/`, the coder's
   inside it; `scripts/fingerprint <repo> code|tests` before and after an
   agent shows what a Bash call changed.
   Work and review go round twice at most, the tests and the code each:
   what the second review still finds that matters, the brief or the
   design is at fault, and the session takes it back to the user. A gap
   of the brief a review finds goes into the template or the design.
3. Before the commit: the agent `reviewer` (Opus) on the change, given the
   brief, the whole document and the prototype: it is the check against
   the whole design, a rule the brief missed among its findings, and it
   breaks the rules in a copy to see that a test fails. The session checks
   each finding against the code before it fixes it (a wrong one gets a
   reasoned answer, not a change), or asks the user, then shows the commit.
   "Done", "green", "fixed" are said only after the check ran in that turn
   and its output was read; an agent's report is no evidence (`git status`,
   `scripts/fingerprint`).
4. The routine, by the agent `servicer` (Haiku): the pull request of an
   approved commit and its checks, after the merge `merged`, the release,
   the catalogue; the session writes the messages and tells it what the
   user approved.

An agent starts with none of the conversation: its prompt carries what was
decided. An agent cannot call another one; the session chains them.

## Context

At a boundary, a slice done, a release out, the topic changed, remind the
user to `/clear`; before that, write to memory what a new session needs.

## Compact instructions

Keep: the pull requests open and which wait for a merge; the commits and
tags that wait for an approval; the changes left uncommitted, by
repository; the agents at work and their step; the decisions of the user
not yet written into a design or a rule.

## Ecosystem rules

Decided in [docs/adr](docs/adr/README.md), the index naming each by its
topic: read those of the area you touch, before the code. A decision that
spans repositories gets an ADR here (process in 0001): English, `Proposed`
until the user accepts it. The rules with no ADR:

- Tooling: uv with `uv_build`, `make` as the entrypoint (`make check` runs
  every check, `make all` builds), stdlib `unittest`, black, isort
  (`profile = "black"`, the modules of a stand in `known_local_folder`),
  flake8, `mypy --strict`. `make coverage` (coverage.py, `branch = true`,
  `fail_under = 99`, `if t.TYPE_CHECKING:` and `raise NotImplementedError`
  excluded) runs in `make check` and in CI; copy the setup from `ingots`.
- Documentation: the meta repository lives on GitHub only. Packages publish
  Sphinx docs on Read the Docs: `ingots` is the parent project
  (`https://ingots.readthedocs.io/`), every addon a subproject under it
  (`https://ingots.readthedocs.io/projects/<addon>/`), linking to the
  framework's API through `intersphinx_mapping`.
- Versioning: a static `version` in `pyproject.toml`, bumped with
  `uv version --bump`; tags are `vX.Y.Z`.
- Changelog: every change users should know about adds a fragment to
  `changelog.d/` (`<issue>.<type>.md` or `+<slug>.<type>.md`, see the
  `README.md` there); `cl-check` fails CI without one. `ingots` is pinned to
  a minor version: moving an addon to the next one is a change of its own,
  with a fragment (ADR 0008).
- CI runs exactly the `make` targets; a new check goes into `make check` and
  `ci.yml` together.
- Every override takes `@t.override` (`mypy --strict` with
  `explicit-override`). The PUER rules of `ingots` apply to an addon too:
  hooks start with an underscore and are overridden, not called; a protected
  member is touched only by its class, its subclasses and its own package.
- A comment tells what the code cannot: why it is so, a constraint from
  outside, a trap for the next change; never what the code, a name or a
  config key says already, nor the history of a change.
  Reading it, one thinks "ah, so that's it"; else it goes.
- A TODO names its issue of GitHub, `# TODO(#42): ...`: one without an
  issue is never done. No issue, no TODO.
- A type is narrowed by an annotation in the class, not by `t.cast` at
  each use (`project: "AuthProject"`, `parent: AuthProofsOwner`, an error
  its `args`); `t.cast` stays where no class can carry the type.
