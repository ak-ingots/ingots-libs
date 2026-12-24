# Code of the Ingots ecosystem

Loaded by the coder and the reviewer for every slice, besides the standards
the brief names. The decisions are the ADRs of `docs/adr/README.md`: read
those of the area, 0007 always (layout, naming, imports, code habits).

- Hooks start with an underscore and are overridden, not called; a
  protected member is touched only by its class, its subclasses and its own
  package (the PUER rules of `ingots`).
- A type is narrowed by an annotation in the class (`project: "AuthProject"`),
  not by `t.cast` at each use; `t.cast` stays where no class can carry the
  type.
- What a class collects or checks in `__init_subclass__` is a function of
  its module taking the class, below it: not a method, nor the body of the
  hook (ADR 0007).
