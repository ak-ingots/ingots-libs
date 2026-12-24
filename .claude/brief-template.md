# Brief of a slice

The session fills it for each agent of the slice; an agent starts with none
of the conversation, so what is not here, it does not know. Keep it to
what the design document does not say already: refer to it by numbers.

- **Repository**: the one to work in, and the others the design names.
- **Area**: always `Area: .`, the ecosystem repositories have one area.
- **Flow**: full or light (CLAUDE.md, "Models and agents"), and why.
- **Design**: the document under `docs/design/` and its prototype.
- **Standards**: the keys of the slice (`Standards: python, yaml`; the keys
  are in `~/.claude/standards/README.md`); those of the project, in
  `.claude/standards/`, are loaded whatever the brief names. A brief without
  them is not started.
- **Build**: what, in a few lines.
- **Stories and rules**: by their numbers, each one a line with its
  observable result (what a caller sees, an error, a state), so that a test
  can fail on it. A story with no such result is a question for the user,
  not a brief.
- **Decisions**: those of the document by number, and those taken in the
  conversation that the document does not hold yet; each one a line. If a
  decision matters beyond the slice, it goes into the document first.
- **Out**: the stories left for later, and what must not be touched.
- **Names fixed by the design**: modules, classes, signatures; the rest
  the agent chooses and reports.
- **Round**: which of the two (tests, code) and the findings to fix, when
  it is a second round.
