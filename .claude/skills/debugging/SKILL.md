---
name: debugging
description: Use for any bug, failing test or unexpected behaviour, before proposing a fix; no fix before the cause is known.
---

No fix before the cause. A fix of a symptom is a failure, under time
pressure too.

1. Cause first. Read the whole error (trace, lines, codes). Reproduce it,
   always the same way; if it does not, gather data, do not guess. Look at
   what changed (`git diff`, commits, dependencies, config, environment).
   Where the flow crosses a boundary (a service, a transport, a storage, CI),
   log what enters and leaves each side once, to see where it breaks. Trace
   the bad value up to its source and fix it there.
2. Pattern. Find a working case in the same code; read it whole; list every
   difference, however small.
3. Hypothesis. Write one: "X is the cause, because Y". Test it with the
   smallest change, one variable at a time. Wrong: a new hypothesis, not a
   second fix on top. Not understood: say so, read or ask.
4. Fix. A failing test that reproduces the bug comes first (a tester's in the
   flows of `CLAUDE.md`, the coder never edits it); then one fix of the cause,
   no "while I am here"; then `make check` and the original symptom.

Three fixes failed: stop. It is the design or the structure, not the bug;
take it to the user before a fourth, as the two rounds of review do.

Stop and go back to step 1 at: "a quick fix now, find out later", "just try
X", several changes at once, "it is probably X", "one more try" after two.

"No cause found" holds only for an environment, a timing or an outside
service, after the steps above; then keep a handling (retry, timeout,
message) and a log line.
