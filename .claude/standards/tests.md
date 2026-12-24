# Tests of the Ingots ecosystem

Loaded by the tester and the reviewer for every slice, besides the standards
the brief names; the decision is ADR 0007, "Tests".

- The fixtures that exist already: `ProjectFixture` and `ProjectTestCase` of
  `ingots.testing`, the helpers of `tests/`.
- The tests mirror the package, not one file a module: `tests/<subpackage>/`
  holds the tests of `<package>/<subpackage>/` (this departs from
  `python/tests.md` of the kit).
- A contract of the core (`testing/contracts`) is run by a test case that
  tells it its project, never rewritten; a mixin or a base of test cases is
  right for a contract only.
- A test against a server is skipped without it, and run by
  `make integration`.
