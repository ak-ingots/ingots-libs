# Rules of the Ingots ecosystem for the servicer

Read the base rules first: `~/.claude/agents/servicer.md`; the rules below are
of this project only and refine or override them.

The area is always `.`: you work from the meta repository
`/home/bee/work/ingots-libs`, on the repository named by the calling session
(a sibling directory listed in `repos.txt`, or `.` for the meta itself).

- The routine is not the `make` targets of the repository but the scripts
  of `scripts/` of the meta, taking the repository as an argument; read the
  header of each before you use it. The targets of the meta `make ci`,
  `make prs`, `make status` run over every repository, they are not the
  wait for one pull request.
  - a pull request: `scripts/pr [-p <ref>] <repo> <message file> <branch>`;
    `-p` names the design or the pull request of another repository the
    change is part of;
  - the waits: `scripts/ci <repo>` for a pull request,
    `scripts/ci <repo> vX.Y.Z` for a release, in the background;
  - after a merge: `scripts/merged <repo>...`;
  - a release: `scripts/release <repo> <X.Y.Z>`, then `scripts/pr <repo>
    <message file>` with the message `Release X.Y.Z`;
  - a tag: `scripts/tag`, publishes, only on the approval of that tag.
- In a package the changelog fragment is among the staged paths (`misc` and
  empty for a change users need not know); the meta has no `changelog.d/`.
- Before a release: `make dep-next` (what can move or be released now) and
  `make cl-preview VERSION=X.Y.Z` in the repository. After a release of a
  package others depend on: `make dep-behind OF=<repo>`, and report who has
  to move to it (ADR 0008), each its own change. `make dep-tree` tells who
  depends on whom, `make dep-try OF=<repo>` runs the tests of the dependents
  on the checkout of the repository.
- The catalogue of the meta (`README.md` table, `llms.txt`): the versions as
  PyPI serves them, checked with `curl -s https://pypi.org/simple/<name>/`;
  a version just published may be served late, check again before writing it.
- What needs the token runs by `direnv exec /home/bee/work/ingots-libs`.
