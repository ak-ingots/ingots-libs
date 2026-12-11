# CLAUDE.md

Guidance for Claude Code in the Ingots meta repository and every ecosystem
repository cloned next to it. Keep it under 200 lines; link to the ADRs and
READMEs instead of repeating them. Each package repository has its own
`CLAUDE.md` that works without this one; rules stated here for the whole
ecosystem are repeated there only when a package needs them in isolation.
Its sections are the same in every package: What this is, Layout,
Commands, Commits and GitHub (one text), Rules (the shared ones first, then
"Of this package"), Design. A part too large for it gets a `CLAUDE.md` of
its own, and the map of a large package goes to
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
`.claude/agents/` taking theirs:

1. A design, an ADR, a decision on an API: in plan mode, with the user,
   until the user accepts it; then out of plan mode the design is written.
2. A slice of an accepted design: the agents `tester` and `implementer`,
   given the repository and the brief of the slice the session writes:
   what to build, the design document and its prototype, the stories, rules and
   decisions of the document that bear on it by their numbers, what stays
   out, what was decided in the conversation. Tests first: the agent
   `tester` (Sonnet) writes them from the stories and rules and the API of
   the design, before any code; then the implementer writes the code until
   they pass, never changing a test, one it thinks wrong reported. Each
   reads the brief and the prototype whole, of the document the sections
   named; the change is left uncommitted. A change of a few lines the
   session makes itself.
3. Before the commit: the agent `reviewer` (Opus) on the change, given the
   brief, the whole document and the prototype: it is the check against
   the whole design, a rule the brief missed among its findings. The
   session fixes what it finds, or asks the user, then shows the commit.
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

Decided in [docs/adr](docs/adr/README.md); the essentials:

- Linux is the target, macOS a by-product, Windows unsupported (0002).
- Flat layout; a library is built and tested as a wheel outside the
  repository (0003).
- Composition by inheritance and typed slots (0004), a slot
  declared again checked by its kind (0018); addons ship contract
  tests run by every consumer (0005), under `testing/contracts` (0010); design
  principles and their priority (0006); code layout and naming: member and module order, verbs for
  methods, `Base` for incomplete classes, prefixed mixin members, a service
  working on a class a module function, not a method, the
  parameters of an operation next to it, the data of a package in `data.py` (0007); a
  class of ingots suffixed by its role, or by its kind where it has none
  (`*Unit`, `*Operation`), a dataclass bare (0014).
- An addon changing the state of its entities keeps an activity log of its
  own, in its own storage, of one shape, written in the transaction of the
  change; its entities keep no who nor when (0015).
- A storage is of an owner, keyed by its uid, or global; a transaction of
  one owner, `transaction(owner=...)`; across owners in idempotent steps;
  random uids; the region in the token and the gateway alone (0021).
- A feature that adds or changes an API, a flow or a domain gets a design
  first, `docs/design/<topic>/README.md` from `docs/design/template.md`: its
  stories by actor, accepted by the code of their consumers in a prototype
  checked by `make check-prototypes`; the code comes after the user accepts
  it, in slices, each with its first consumer (0012).
- Tooling: uv with `uv_build`, `make` as the entrypoint (`make check` runs
  every check, `make all` builds), stdlib `unittest`, black, isort
  (`profile = "black"`, the modules of a stand in `known_local_folder`),
  flake8, `mypy --strict`. Test coverage is a check too: `make coverage` (coverage.py,
  `branch = true`, `fail_under = 99`, `if t.TYPE_CHECKING:` and
  `raise NotImplementedError` excluded) runs in `make check` and in CI; copy
  the setup from `ingots`.
- A breaking release moves what depends on the package, along the tree, each in
  a pull request and release of its own (0008): `make dep-tree` shows the tree,
  `make dep-behind` who is behind, `make dep-next` what can move now,
  `make dep-try OF=<package>` runs the dependents.
- An addon shipping a gRPC contract puts a service of a subdomain into the package
  `ingot_<name>.api.<path>.v<N>` and the file
  `ingot_<name>/api/<path>/v<N>/<service>.proto`,
  at that path in its own package, its code generated next to it and imported
  as `protoc` writes it, its contrib following the subdomains of the core
  (0009, 0011); an RPC is named as Google AIP names
  methods, a verb then its subject, `ListTags(ListTagsRequest)`, within what
  Buf `STANDARD` passes (0013); an API changed by one breaking release while no
  consumer is out of the ecosystem, else in steps (0017).
- Documentation: the meta repository lives on GitHub only. Packages publish
  Sphinx docs on Read the Docs: `ingots` is the parent project
  (`https://ingots.readthedocs.io/`), every addon a subproject under it
  (`https://ingots.readthedocs.io/projects/<addon>/`), linking to the
  framework's API through `intersphinx_mapping`.
- Versioning: a static `version` in `pyproject.toml`, bumped with
  `uv version --bump`; tags are `vX.Y.Z`.
- A comment tells what the code cannot: why it is so, a constraint from
  outside, a trap for the next change; never what the code, a name or a
  config key says already, nor the history of a change.
  Reading it, one thinks "ah, so that's it"; else it goes.
- A TODO names its issue of GitHub, `# TODO(#42): ...`: one without an
  issue is never done. No issue, no TODO.
- A type is narrowed by an annotation in the class, not by `t.cast` at
  each use: an entity its project or parent, `project: "AuthProject"`,
  `parent: AuthProofsOwner`, a mixin too, a mixin of two projects naming a
  type of both; an error its `args`, `args: tuple[str, int]`. `t.cast`
  stays where no class can carry the type: a function whose parameter
  cannot be narrowed, a value from a library or from outside.
- A decision that spans repositories gets an ADR here (process in 0001):
  written in English, `Proposed` until the user accepts it.
