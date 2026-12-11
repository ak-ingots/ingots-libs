# 0023. Create the dataclasses of a call cheap: slots, no frozen

- Status: Proposed
- Domains: design
- Date: 2026-12-11
- Deciders: Aliaksandr Karotki
- Supersedes / Superseded by: —

> In the context of **the dataclasses created on every call: the parameters
> and results of operations, the parameters of SQL builders, the metadata of
> a run**, facing **`frozen=True` making their creation about 1.7 times
> dearer**, we decided for **`slots=True, kw_only=True, eq=False,
> repr=False` and no `frozen` on a dataclass created per call**, and against
> **`frozen=True` everywhere, or a plain class by hand**, to achieve **the
> cheapest creation a dataclass gives, with no lost value in a log**,
> accepting **that nothing stops a change of a field after the creation**.

## Context

Operations create a `*Parameters` and a `*Result` on every run, and the SQL
builders ([sql-layer](../design/sql-layer/README.md)) a parameters object on
every `build`. The code of ingots makes them `frozen=True, slots=True,
kw_only=True`. A `frozen` dataclass sets each field in its `__init__` by
`object.__setattr__`, a call instead of a store.

[perf/dataclass-bench](../../perf/dataclass-bench) creates a dataclass by
keywords over every combination of `frozen`, `slots`, `kw_only`, `eq`
(`repr` and `order` take no part in a creation). CPython 3.14.4, one pinned
core, the best of 7 rounds of 200 000, nanoseconds of one creation:

| config | 3 fields | 6 fields |
|---|---:|---:|
| `slots` | 337 | 551 |
| `slots, kw_only` | 340 | 557 |
| `slots, kw_only, eq` | 347 | 555 |
| no flag | 341 | 574 |
| class by hand with `__slots__` | 352 | 562 |
| `frozen, slots, kw_only` | 549 | 929 |
| `frozen` | 590 | 1024 |

`frozen` costs +63..86% (about 0.2 µs with 3 fields, 0.4 µs with 6), in every
combination. `kw_only` and `eq` change nothing a run can see, `slots` saves up
to 8%, the dataclass of a by-hand class costs the same as the plain one.

## Decision drivers

- A creation per call is the hot path of every operation and every builder.
- A value in a parameters object (a row, a token) must not reach a log.
- A dataclass is pure data: no methods, no behaviour
  ([0007](0007-code-layout-and-naming.md)).

## Considered options

1. `frozen=True, slots=True, kw_only=True` as of today.
2. `slots=True, kw_only=True, eq=False, repr=False`.
3. A plain class with `__slots__` and an `__init__` by hand.
4. A `NamedTuple`.

## Decision

A dataclass created on every call of something (the parameters and the result
of an operation, the parameters of a builder, the metadata of a run) is

```python
@dataclass(slots=True, kw_only=True, eq=False, repr=False)
class SqlInsertParameters: ...
```

- no `frozen`: the cost above; the object is made for a call and left;
- `slots`: a cheaper creation and no `__dict__`;
- `kw_only`: a call reads by its names, a field added in the middle breaks
  none; costs nothing;
- `eq=False`: nothing compares or hashes them, and with `eq=True` and no
  `frozen` a dataclass is unhashable by a silent `__hash__ = None`;
- `repr=False`: its fields hold values a log must not get; the default
  `repr` prints them.

A dataclass created once (a config, a table of commands, a registry) may stay
`frozen`: the cost is paid once, the immutability is kept. A comparison or a
`repr` wanted for a test is a reason to turn that flag on for that class.

What is `frozen` today in ingots is moved by a change of its own, with its
measure; this record does not touch it.

## Consequences

### Positive

- A creation costs 0.2..0.4 µs less per object, on every call.
- One form for a parameters dataclass in operations and builders.

### Negative

- Nothing stops `parameters.rows = ...` after the creation: a rule of review,
  not of mypy.
- A result shared between callers (cached, put in a queue) may be changed by
  one of them: such a result is `frozen`, as a thing created once.

### Open questions

- Is 0.2..0.4 µs a call seen in the load of an operation? To check on the
  dev host by [load](../design/load/README.md), at the move of the existing
  dataclasses.
- Whether mypy may forbid the store without `frozen` (a read-only protocol of
  the fields).

## Links

- [perf/dataclass-bench](../../perf/dataclass-bench)
- [sql-layer design](../design/sql-layer/README.md)
- [0007](0007-code-layout-and-naming.md)
