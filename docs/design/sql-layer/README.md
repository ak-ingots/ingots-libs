# ingot-sql: the statements and their runners

- Status: Accepted
- Packages: ingot-sql, ingot-mysql, ingot-postgresql; later a SQL storage of
  ingot-auth
- Date: 2026-12-25
- ADRs: [0004](../../adr/0004-static-composition-with-typed-slots.md),
  [0005](../../adr/0005-addons-ship-contract-tests.md),
  [0007](../../adr/0007-code-layout-and-naming.md),
  [0008](../../adr/0008-move-dependents-along-the-tree.md),
  [0014](../../adr/0014-name-a-class-by-its-kind-or-its-role.md),
  [0017](../../adr/0017-change-an-api-by-its-consumers.md),
  [0023](../../adr/0023-create-the-dataclasses-of-a-call-cheap.md)

It replaces the design of 2026-12-10 under this name, built in ingot-sql
0.13.0: `Statement`, `BaseSqlTemplate` and the builders to come.

## Problem

A template, `BaseSqlTemplate`, is made once, but its `build` puts the whole
text together on every call: the names, the same each time, along with the
values. A hundred users created is the same `INSERT` made a hundred times.
What is built, `Statement`, holds the values of one call, so that nothing
ready is there to be kept.

Its second type, `RowType`, is a promise nobody can check: the code knows
nothing of the tables of the server, `SELECT * FROM {}` has no row to name,
and the runners do no more than cast to it.

Instead, two objects: a text ready for its driver, made once and kept, and the
same with the values of one call, which the runners take. The code that
prepares a text may be written for any dialect; the text itself is of one.

Not an ORM: no session, no change tracking, no lazy relation.

## Actors

- The author of an application: runs statements on a backend they know.
- The author of an addon on SQL: writes a storage once for any dialect.
- The author of a backend: tells how its dialect quotes a name and marks a
  value.

## Stories

| # | Actor | Story | Now or later |
|---|---|---|---|
| 1 | author of an application | I write the text of a statement once, and run it with other values on each call. | now |
| 2 | author of an application | mypy refuses a statement given to a database of another dialect. | now |
| 3 | author of an application | mypy refuses values that are not those the statement declares. | now |
| 4 | author of an addon | I write a storage once, for whatever database the application plugs. | now |
| 5 | author of an application | I put a query together on a call, its conditions known only then. | now |
| 6 | author of a backend | I tell the marks of my dialect in one place. | now |
| 7 | author of an addon | I upsert, then insert, without knowing the dialect. | next, the builders |
| 8 | author of an application | A table as a class that creates, gets and saves its rows. | far later |

## Rules and examples

### The statement

- Rule: `Statement[DialectType, *ValuesType]` holds a text ready for its
  driver, names quoted, placeholders in place. It is made once and kept, by a
  module or by the object that uses it.
- Rule: it reads nothing of its text. That the text suits the dialect, and
  that its placeholders are those of `ValuesType`, in number and in order, is
  the promise of its author, whether a programmer or, later, a builder.
  - Example: `Statement[Mysql, str]("SELECT ?, ?")`: made, and refused by the
    driver when run, `SqlDatabaseError`. For `fetch_all` that is at the first
    row read.
  - `bind()` of a text with placeholders is refused by the server alone on
    MySQL, its connector sends the text as it is.
  - So each statement is run by a test on a real database, of each backend it
    is written for, a `str` among its values holding a quote: a number hides
    a placeholder in quotes. A builder is tested once, in the contract of the
    backends, and so are the statements it gives.
- Rule: `bind(*values)` gives a `BoundStatement` and does no other work. mypy
  checks the values against `ValuesType`; at run time nothing does, the driver
  refuses what it cannot bind.
  - Example: `named.bind("bee")` of a `Statement[Mysql, str, int]`: refused by
    mypy.
- Rule: a placeholder is never put in quotes. SQLite and PostgreSQL refuse
  such a text; mysql-connector puts the values into the text on the client,
  each `%s`, a quoted one too, and the value gets out of the quotes.
  - Example: `WHERE name = '%s'` with `" OR 1=1 -- "`, on MySQL: every row.
- Rule: a text for any dialect holds no `%`: psycopg reads each one and wants
  it doubled, the others do not. A pattern is a value, `LIKE` and a mark.
  - On MySQL alone a literal `%` is written once, but no literal `%s` stands
    beside values: the connector takes it for a mark. A format is a value.
- Rule: a value is what the driver binds. For any dialect that is `str`, `int`,
  `float`, `bytes` and `None`; a `UUID` or a list is of PostgreSQL alone.
- Rule: it is a class with `__slots__`, no dataclass: it has a behaviour. Both
  it and `BoundStatement` are in `sql/statements.py`.

### The bound statement

- Rule: `BoundStatement[DialectType]` is the text and the values of one call,
  pure data. It has no `ValuesType`: past `bind` nobody reads it.
- Rule: a dataclass made on every call, by ADR 0023: `slots`, `kw_only`, no
  `eq`, no `frozen`. Its `repr` stays, an error shows it, the values left out.
- Rule: a text of its own on each call, a search with optional conditions, an
  `IN` of as many values as given, is made as a `BoundStatement` at once: there
  is nothing to keep.

### The runners

- Rule: `execute`, `fetch_one` and `fetch_all` take a `BoundStatement` of the
  dialect of their database, never a `Statement` nor a `str`.
  - Example: `tx.execute(by_name)`: refused by mypy, `.bind()` is missing.
- Rule: a row is `tuple[Any, ...]`. Its shape is known to the code that wrote
  the text, which names the types where it reads them.
- Rule: the hooks of a backend, `_execute`, `_fetch_one`, `_fetch_all`, take
  the same `BoundStatement` and give its text and values to the driver as they
  are.
- Rule: where the dialect is `Any`, as `SqlProject.sql.databases.default` is,
  mypy checks nothing: a project of a backend, or code generic over the
  dialect, is checked.

### The queries of a dialect

- Rule: `db.queries` tells the author of a text what differs by dialect:
  `generate_placeholders()`, the marks of the values, and `quote_name(name)`, a
  `BaseSqlName` as it goes into the text, a table or a column of the
  [schema](../sql-schema/README.md). There is no name made by hand: the author
  of a text for one dialect writes it quoted.
- Rule: `generate_placeholders()` gives an iterator without end, the marks of
  one text in the order of its values: `?` or `%s` again and again, or `$1`,
  `$2` of a driver that numbers them, as asyncpg. `next(marks)` is the mark of
  the next value, `itertools.islice(marks, n)` those of an `IN`. Each text
  takes its own, so that its numbers start at 1; the queries of a database are
  shared and count nothing.
  - A text joined of pieces is one text: its pieces take their marks from one
    iterator, in the order of the values.
- Rule: both are final, over the hooks `_generate_placeholders()` and
  `_quote_name(name)`, which gets the text of the name.
- Rule: a name holding what its driver cannot carry, `FORBIDDEN_IN_NAMES`, is
  refused by `quote_name`, `SqlStatementError` with the name: a NUL by all,
  `%s` by MySQL, whose driver replaces it even when quoted. psycopg reads
  every `%`, so PostgreSQL doubles it.
- Rule: code for any dialect prepares its statements once for the database it
  is given, and keeps them.
  - A sharded table has its shard in its name: a statement a shard.

## Flows

```mermaid
sequenceDiagram
    participant Storage
    participant Queries as db.queries
    participant Statement
    participant Tx as Transaction
    participant Driver
    Note over Storage,Statement: once
    Storage->>Queries: quote_name, generate_placeholders
    Storage->>Statement: the text ready
    Note over Storage,Driver: each call
    Storage->>Statement: bind(values)
    Statement-->>Storage: BoundStatement
    Storage->>Tx: fetch_one(bound)
    Tx->>Driver: text, values
    Driver-->>Storage: tuple
```

## API sketch

The prototype, [statements/](statements/),
`make check-prototype P=docs/design/sql-layer/statements`: `sql_stub.py` the
core, `backends_stub.py` SQLite (run on `sqlite3`), MySQL and PostgreSQL
(preparing alone), `app.py` the consumers, `mistakes.py` what mypy refuses.

An application that knows its backend:

```python
AGE_BY_NAME = Statement[Sqlite, str]("SELECT age FROM users WHERE name = ?")

row = await tx.fetch_one(AGE_BY_NAME.bind("bee"))
```

An addon, once for any dialect:

```python
class UsersStorage[DialectType]:
    def __init__(self, db: BaseSqlDatabase[t.Any, DialectType]) -> None:
        quote, marks = db.queries.quote_name, db.queries.generate_placeholders()
        self._get_age: Statement[DialectType, str] = Statement(
            f"SELECT {quote(AGE)} FROM {quote(USERS)}"
            f" WHERE {quote(NAME)} = {next(marks)}"
        )

    async def get_age(
        self, tx: SqlTransaction[t.Any, DialectType], name: str
    ) -> int | None:
        row = await tx.fetch_one(self._get_age.bind(name))
        ...
```

A query put together on a call:

```python
listed = ", ".join(itertools.islice(marks, len(names)))
conditions.append(f"{quote(NAME)} IN ({listed})")
values.extend(names)
...
return BoundStatement(text=text, values=tuple(values))
```

A backend:

```python
class MysqlQueriesUnit(BaseSqlQueriesUnit[Mysql]):
    FORBIDDEN_IN_NAMES = (*BaseSqlQueriesUnit.FORBIDDEN_IN_NAMES, "%s")

    @t.override
    def _generate_placeholders(self) -> Iterator[str]:
        return itertools.repeat("%s")

    @t.override
    def _quote_name(self, name: str) -> str: ...
```

What changes, all of it breaking:

| Before | After |
|---|---|
| `Statement[DialectType, RowType]`, text and values | `BoundStatement[DialectType]` |
| no such thing | `Statement[DialectType, *ValuesType]` |
| `BaseSqlTemplate`, `SqliteTemplate`, `MysqlTemplate`, `PostgresqlTemplate` | gone |
| `db.queries.create_template(text)` | `db.queries.generate_placeholders()`, `quote_name(name)` |
| `SqlValue` | gone, `ValuesType` tells the values |
| `SqlName` | gone; `BaseSqlName` stays, `BoundSqlColumn` a direct subclass |
| `ingot_sql.sql.BaseSqlName` | `ingot_sql.sql.schema.BaseSqlName`, in `schema/names.py`; `sql/data.py` is gone |
| `fetch_one`, `fetch_all` give `RowType` | `tuple[Any, ...]` |
| `SqlStatementError.for_table` | `for_name`, of any `BaseSqlName` |

Checked by mypy: the dialect, that a statement is bound, its values. At run
time: a name when quoted, the rest by the driver. Not checked: a text against
its dialect and its `ValuesType`.

## Threats

| Category | Threat | Answer |
|---|---|---|
| Tampering | a value put into the text | the text is code of its author alone, values go to `bind`; the docstrings and the READMEs say so |
| Tampering | a placeholder in quotes, on MySQL | on its author: the rule above, in the docstring of `Statement` and the READMEs, that of ingot-mysql above all. The template refused every quote; an integer in `'%s'` works, so a test may not tell |
| Tampering | an f-string with data of outside in it | on its author: no check can tell it. No check of the template could either |
| Tampering | a name of outside | `quote_name` quotes whatever is in it |
| Information disclosure | values in a log | the `repr` of a `BoundStatement` shows the text alone |

## Pre-mortem

- A text and its `ValuesType` drift apart, and it is found in production: each
  statement is run by a test on a real database, and the first run tells.
- The f-strings of a storage are hard to read: accepted till the builders,
  which give the typical ones.
- A storage prepares on every call after all: `Statement` is worth keeping
  only by the object that lives long, and the README shows that one.

## Alternatives

- `ResultType` on the statement: a promise no code checks, no type for
  `SELECT *` nor for columns chosen at run time, and the one who reads the row
  knows it already.
- `ValuesType` on `BoundStatement`: nobody reads it after `bind`.
- A statement of any dialect, translated by the runner: right at the call, but
  the work is done on every call, and an upsert differs by more than its marks.
- Keep the template beside the statement, `prepare` and `build`: two ways to
  one text. What it gave is in `quote_name` and the placeholders.
- Compare the number of placeholders with `ValuesType` when a statement is
  made. Python tells an object its type arguments after `__init__` and
  swallows an error raised then; those of an annotation it never tells. The
  count would need the mark of the dialect, and a `?` in a literal is none.
- One `get_placeholder()` for every value: enough for the three drivers of
  today, and broken by the first that numbers. A `get_next_placeholder()` on
  `db.queries` itself: the texts of a database would share one count. An
  object of ours with that method: an iterator of Python is one already.
- `frozen` dataclasses: dearer to make (ADR 0023), and one of these is made on
  every call.

## Open questions

1. Two pieces of a query, each with its values, are joined by hand. A helper
   when a consumer repeats it.

## Slices

1. ingot-sql: the statements, the runners, `db.queries`, SQLite, the contract,
   the README. The contract adds: a statement bound twice, values that do not
   match the text told as an `SqlDatabaseError`.
2. ingot-mysql and ingot-postgresql on a checkout of that ingot-sql, run on
   their servers.
3. When the three are green: their pull requests, then the releases,
   ingot-sql 0.16.0 first. [sql-schema](../sql-schema/README.md) and its
   prototype are written after this design.

Next, a design of its own: the builders of the typical statements,
`db.queries.dml_upsert` the first. An upsert differs by dialect in its whole
text, so that no storage can write it once with `quote_name` alone: it is what
this change is made for. A builder gives a `Statement` ready to keep.

## Later

- A table as a class, `create`, `get`, `save`, over those builders. Its
  columns are descriptors: one not asked for raises `ColumnNotLoadedError`, a
  relation `RelationNotLoadedError`. The shape of a row stays inside its
  methods, which know the order of the columns and raise
  `InvalidTableSchemaError` when the database gives another. No type of a
  result is needed on a statement for that.
