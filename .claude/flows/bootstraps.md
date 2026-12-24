# Bootstraps

The templates of a bootstrap (`ingots/py_bootstrap/<name>/` of the framework,
the same place of an addon): a short chain, because the test of a template
is its build. Instead of step 4 of the work of the session, the review is
of the templates and comes before the live check.

1. **Brief**, by the session: the ref (`ingots/<name>`), its params, the
   section of `docs/design/bootstraps/` it builds, and the code it ports,
   a real file of the ecosystem named by its path; the edge cases, which
   always include a name short and a name long, with and without `parent`;
   the brief says the templates are plain, as step 2 does.
   `Standards: python`, `Area:` the package.
2. **`coder`** writes the templates and the `Params`, in the place of the
   bootstrap; it cannot touch `tests/`, so the test of the domain waits for
   the tester. The templates are plain: it adds no computed value to keep a
   line within 88 columns (the name decides the length, the author runs
   `black`), and no helper that a sibling bootstrap has no need of.
3. **`reviewer`** reads the templates against the brief and the ported code,
   and builds them in a scratch directory to try the cases; it edits
   nothing. The session checks each finding before it fixes it.
4. **`tester`** builds the bootstrap in a scratch directory, once per case of
   the brief, and runs on the result what a project runs: `unittest`,
   `mypy --strict`, `black --check`, `isort --check`, `flake8`; then
   writes the test of the domain (`tests/py_bootstrap/`): the files and the
   mirror of the tests, and that the generated files compile and, for a
   name of a usual length, equal what black makes of them.
5. **The session** adds the changelog fragment, runs `make check` and
   `make wheel-test`, and shows the commit: one bootstrap, one pull request.

What the checks of the tool do not see, found in use:

- `bootstrap test` only builds: it passes while the generated test fails
  `mypy` or a line is too long. The live check of step 4 is the check.
- A template is plain: the length of a line depends on the name given at
  the build, and the author runs `black` on the result. No computed value
  exists to wrap a line; the tester's checks use a name of a usual length.
- A param or a computed value no file uses is an error of the tool.
- A directory named by a placeholder holds `__init__.py.tmpl`, never
  `__init__.py` (mypy takes the placeholder for a package name).
- A part of a path renders to something: `.` stands for none.
