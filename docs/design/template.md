# Short name of the feature

- Status: Draft | Proposed | Accepted | Built | Abandoned
- Packages: the repositories it touches
- Date: YYYY-MM-DD
- ADRs: the records it follows or calls for, each a link:
  [0012](../../adr/0012-design-a-feature-before-building-it.md)

A design comes before the code of a feature, as [ADR 0012](../adr/0012-design-a-feature-before-building-it.md)
says. Fill the sections that apply and drop the rest; keep it short, a long
analysis goes to a file of its own next to this one. The design is done when
every story taken has the code of its consumer, and the prototype checks it.

## Problem

What is missing or wrong, for whom, and why now. One paragraph.

## Actors

Who uses what this builds: the author of an application, the author of an
addon or a contrib, the developer of a client, an operator, the end user
whose story drives a flow.

## Domain

What happens in the domain, as events in the past tense, and what states a
thing goes through. Find them first: the units, the flows and the names come
out of them.

- Events: `SignedUp`, `SessionOpened`, ...
- Commands and who gives them: ...

```mermaid
stateDiagram-v2
    [*] --> Open
    Open --> Closed: why
    Closed --> [*]
```

## Stories

As an actor, I want something, so that some outcome. Each story taken is
accepted by the code its actor writes, in the API sketch below; one not
taken says what the API must not shut out. Which comes when is not told here
but in the slices, at the end.

| # | Actor | Story |
|---|---|---|
| 1 | author of an application | ... |

## Rules and examples

A rule of the domain, its examples, and the questions they raise.

- Rule: ...
  - Example: given ..., when ..., then ...
  - Question: ...

## Flows

A flow of more than one step, or across the client, the operations, the
cache and the storage, as a sequence.

```mermaid
sequenceDiagram
    participant Client
    participant Operation
    Client->>Operation: request
    Operation-->>Client: result
```

## API sketch

The code each actor writes for each story taken, as short as it can be: if
it is long, the API is wrong. The same code goes into the prototype, under
`<topic>/<concept>/`, with a `check_types.py` that runs what can be run and
lines marked `# error:` where mypy must refuse;
`make check-prototype P=docs/design/<topic>/<concept>` runs it, and
`make check-prototypes` all of them, in CI. A concept per directory when there
are options to compare.

```python
class AppSomething(AuthSomething):
    ...
```

What is checked where: by mypy, at the creation of a class, at run time.

## Threats

What an attacker or a mistake could do, by the categories of STRIDE, and
what the design does against it.

| Category | Threat | Answer |
|---|---|---|
| Spoofing | ... | ... |
| Tampering | ... | ... |
| Repudiation | ... | ... |
| Information disclosure | ... | ... |
| Denial of service | ... | ... |
| Elevation of privilege | ... | ... |

## Pre-mortem

Six months on, the design has failed: why? The likely reasons, and what in
the design answers each.

## Alternatives

What else was considered, and why not. Kept so that it is not proposed again
blindly.

## Open questions

## Slices

The sections above are the epic; this is the order it is built in, without
contradictions: a slice waits only for those above it. A slice is a pull
request in each repository it touches, with its first consumer: a thin path
through every layer first, then the rest. A story in no slice is not taken,
said below the table. The status is `Planned`, `In progress` or `Built`, with
the pull requests or the release.

| Slice | What | Stories | After | Status |
|---|---|---|---|---|
| 1 | ... | 1, 2 | | Planned |
| 2 | ... | 3 | 1 | Planned |
