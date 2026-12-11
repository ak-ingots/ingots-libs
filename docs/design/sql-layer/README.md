# ingot-sql: statements, the BaseSqlTemplate of a backend, builders

- Status: Accepted
- Packages: ingot-sql, ingot-mysql, ingot-postgresql; later a SQL storage of
  ingot-auth
- Date: 2026-12-10
- ADRs: [0004](../../adr/0004-static-composition-with-typed-slots.md),
  [0005](../../adr/0005-addons-ship-contract-tests.md),
  [0007](../../adr/0007-code-layout-and-naming.md),
  [0008](../../adr/0008-move-dependents-after-a-breaking-release.md),
  [0014](../../adr/0014-name-a-class-by-its-kind-or-its-role.md),
  [0017](../../adr/0017-change-an-api-by-its-consumers.md),
  [0018](../../adr/0018-check-a-redeclared-slot-by-its-kind.md)

Slice 5 of [sql-databases](../sql-databases/README.md), and a change of what
it built: `db.compile(BaseSqlTemplate)` gives way to builders.

## Problem

The runners take a template, `BaseSqlTemplate`, and the database turns it into the text
of its driver on the way. The template binds values and nothing else: a name
of a table cannot be given to it, and where the dialects differ, an upsert,
the types of a `CREATE TABLE`, the quotes, it has no place for the
difference. An addon on SQL would write its storage three times.

The first answer read the template as each server does, its literals, quoted
names and comments, to keep a value out of them. It was too much to get
right: injections were found on the servers alone. Instead, three narrow and
simple levels, even at the price of more code:

1. `Statement`: the text of one dialect and the values, what the runners take.
2. `BaseSqlTemplate`, a class a backend: a template whose `{}` it replaces by the rules
   of its driver, and which reads no SQL.
3. The builders: ready typical statements, `ddl_*`, `dml_*`, `dql_*`,
   `dcl_*`, `tcl_*`.

Not an ORM: no session, no change tracking, no lazy relation. One call of a
builder is one statement, and the statement is there to see.

## Actors

- The author of an application: runs statements, writes templates, changes a
  builder.
- The author of an addon on SQL: writes a storage once for any dialect.
- The author of a backend: declares the `BaseSqlTemplate` and the builders of its dialect.

## Stories

| # | Actor | Story | Now or later |
|---|---|---|---|
| 1 | author of an application | I run a statement built before, and see its text with no database. | now |
| 2 | author of an application | A statement of one dialect given to another database is refused by mypy. | now |
| 3 | author of an application | I write a query of my own once, as a template, and build statements by it, names of tables and columns included. | now |
| 4 | author of an addon | I write a storage once, for whatever database the application plugs. | now |
| 5 | author of an addon | I insert, upsert and create a table without knowing the dialect. | later, a slice a builder |
| 6 | author of an application | I change a builder once, for a master and its replicas. | later, with the builders |
| 7 | author of a backend | I write a builder for my dialect, and share what the dialects share. | later, with the builders |
| 8 | author of an application | Select, update, delete, the DDL of a migration. | later |
| 9 | author of an application | A table as a class with insert, select, update, delete. | far later, a fourth level maybe |

## Rules and examples

### Level 1: `Statement`

- Rule: the runners take a `Statement`, never a template nor a `str`. One
  written by hand is as good: the builders cover the typical queries, not
  every query.
  - Example: `tx.execute(MysqlTemplate("DELETE FROM users"))`: refused by mypy,
    `.build()` is missing.
- Rule: a statement carries its dialect, a marker of types alone:
  `Statement[Mysql, RowType]`, `MysqlStatement[RowType]` its alias.
  - Example: a statement built by a PostgreSQL database, executed on a MySQL
    one: refused by mypy. A statement of `Mariadb(Mysql)` goes to MySQL, not
    the other way.
  - Where the dialect is `Any`, as `SqlProject.sql.databases.default` is,
    nothing is checked: a project of a backend, or code generic over the
    dialect, is checked.

### Level 2: `BaseSqlTemplate`

- Rule: a class a backend, `MysqlTemplate[RowType](BaseSqlTemplate[Mysql, RowType])`,
  `SqliteTemplate`, `PostgresqlTemplate`. An object of it is a template alone, made
  anywhere, declared once, and checked when made: a bad one at the top of a
  module fails at its import.
- Rule: `build(*params)` gives a `Statement`. A `{}` takes one param, in
  order:
  - a value, bound by the placeholder of the driver;
  - an `SqlName`, put into the text, quoted by the class;
  - a `Statement` of the same dialect, a fragment: its text between two
    spaces, its values in their place. The placeholders of the three drivers
    are positional, so a fragment needs no renumbering.
  - Example: `NAMES.build(OLDER.build(18), "bee")`.
  - Params that do not match the placeholders in number:
    `SqlStatementError`.
- Rule: a template is refused, `SqlStatementError`, if its text holds what
  could change the place of a placeholder or add one of the driver. No config
  turns it off.

  | Backend | Refused |
  |---|---|
  | all | `'`, `"`, backtick, `$`, `--`, `/*`, NUL, a brace outside `{}` |
  | MySQL | `#`, `%` |
  | PostgreSQL | `%` |
  | SQLite | `[`, `?`, `:`, `@`, `#` |

  - Example: `SELECT '{}'`: refused, where the released `compile` lets a
    value out of the quotes on MySQL.
  - So is a digit right after `{}`: `?1` is a numbered placeholder of
    SQLite, `%s1` is `$11` to PostgreSQL.
  - A literal is a value: `LIKE {}` with `"b%"`; modulo is `MOD()`.
- Rule: the text of a template is code of its author alone, `t.LiteralString`;
  data of outside goes as params, names as `SqlName`. The check catches
  slips, not an f-string: mypy takes any `str` for `LiteralString`. Each new
  template is tested on a real database. The docstring of `BaseSqlTemplate` and the README
  of each package say so.
- Rule: a value is of `SqlValue`, the types every driver binds: `str`, `int`,
  `float`, `bytes`, `None`. A date, a `UUID`, a `Decimal` is given as one of
  them by the code that has it. So mypy refuses a fragment of another
  dialect. At run time the type of a value is not checked, it would cost on
  every call: another one goes to the driver, which refuses what it cannot
  bind.
- Rule: a NUL in a name is refused: libpq ends a statement at it. A value is
  bound whatever it holds; the server may refuse it, PostgreSQL a NUL in a
  `str`, not in `bytes`.
- Rule: what a driver reads in the text it reads in a name too: psycopg every
  `%`, so its class doubles it; mysql-connector `%s` alone, which a name of
  MySQL is refused for.
- Rule: a value is never escaped by ingots: SQLite and PostgreSQL bind it on
  the server, mysql-connector escapes it into the text on the client. A name
  is quoted by the `BaseSqlTemplate` of the backend, the one escaping of ours.
- Rule: code written for any dialect takes its template from the database,
  `db.queries.create_template(text)`, of the class of the backend. The row is
  named by the annotation:
  `names: BaseSqlTemplate[DialectType, tuple[str]]`. Code that knows its
  backend uses `MysqlTemplate` itself.
- Rule: nothing keeps the templates: each call makes one, and how many live,
  where and how long is for the code that makes them.
- Rule: the promise is of the `Statement` built: no value in its text.

### Level 3: builders

- Rule: a database holds the queries of its dialect, `db.queries`; no code of
  a backend and no router. Each database has its own entities of them: a
  master and four replicas make five sets, created on first use.
- Rule: the route is the attribute,
  `db.queries.dml_insert.build(Users, values)`; nothing is dispatched by a
  type at run time.
- Rule: `build` of a builder takes what its statement needs, plain
  arguments, no object of parameters, and gives a `Statement` of its backend.
  A builder keeps no state.
- Rule: what to do with that `Statement` is for the code around: execute it,
  or give it as a fragment to a query of its own.
- Rule: an attribute starts with the group of its statement, some thirty
  builders to come: `ddl_` (`ddl_create_table`), `dml_` (`dml_insert`,
  `dml_upsert`), `dql_` (select), `dcl_`, `tcl_`; their modules by the same
  groups, `queries/ddl/`, `queries/dml/`.
- Rule: the promise of a builder is its `Statement`: no value in its text,
  no injection. What it does inside and how, its `BaseSqlTemplate`, parts and hooks, is
  its own affair and may change.
- Rule: a builder refuses unfit arguments before the driver,
  `SqlStatementError`: an insert of no rows, an upsert with no key, a row
  that does not match the columns.

## How a builder is made

Each builder is a slice of its own, in this order:

1. Fix the one statement wanted.
2. Fix the bounds of its variation, which are the parameters of `build`: a
   select without subqueries and joins, say.
3. Write it for each backend, and compare.
4. Decide the base: a skeleton with hooks where the statement is the same,
   `NotImplementedError` where it is not.
5. One to four pull requests: the base, and each of SQLite, MySQL and
   PostgreSQL that needs one.
6. Add its row to the table below.

The three of the prototype show the shapes; their slices fix the bounds.

| Builder | Statement | Parameters | Base |
|---|---|---|---|
| `dml_insert` | `INSERT INTO t (a, b) VALUES (…), (…)` | table, rows | skeleton, `_get_verb` |
| `dml_upsert` | `ON CONFLICT` of SQLite and PostgreSQL, `ON DUPLICATE KEY` of MySQL | table, row | `NotImplementedError` |
| `ddl_create_table` | `CREATE TABLE t (…, PRIMARY KEY (…))` | table | skeleton, `_get_type` |

## Flows

```mermaid
sequenceDiagram
    participant Code
    participant Builder as db.queries.dml_upsert
    participant BaseSqlTemplate as MysqlTemplate
    participant Tx as Transaction
    Code->>Builder: build(Users, value)
    Builder->>BaseSqlTemplate: build(*params)
    BaseSqlTemplate-->>Code: Statement[Mysql]
    Code->>Tx: execute(statement)
```

## API sketch

The prototype, [builders/](builders/),
`make check-prototype P=docs/design/sql-layer/builders`: `sql_stub.py` the
core, `backends_stub.py` SQLite (run on `sqlite3`), MySQL and PostgreSQL
(building alone), `app.py` the consumers, `mistakes.py` what mypy refuses.

An addon, once for any dialect:

```python
async def find_age[DialectType](
    db: BaseSqlDatabase[t.Any, DialectType], name: str
) -> int | None:
    template: BaseSqlTemplate[DialectType, tuple[int]] = db.queries.create_template(
        "SELECT {} FROM {} WHERE {} = {}"
    )
    statement = template.build(
        SqlName("age"), SqlName("users"), SqlName("name"), name
    )
    async with db.transaction() as tx:
        row = await tx.fetch_one(statement)
    return None if row is None else row[0]


statement = db.queries.dml_upsert.build(Users, (name, age))
```

An application that knows its backend:

```python
OLDER = MysqlTemplate("age >= {}")
NAMES = MysqlTemplate[tuple[str]]("SELECT name FROM users WHERE {} AND name <> {}")


def find_names(min_age: int, but: str) -> MysqlStatement[tuple[str]]:
    return NAMES.build(OLDER.build(min_age), but)
```

A builder of its own, for the master and the replica:

```python
class ShopInsertBuilder(MysqlInsertBuilder):
    @t.override
    def _get_verb(self) -> str:
        return "INSERT IGNORE INTO"


class ShopQueriesUnit(MysqlQueriesUnit):
    dml_insert = Slot(ShopInsertBuilder)


class ShopDatabase(MysqlDatabase):
    queries = Slot(ShopQueriesUnit)


class ShopSqlDatabasesUnit(SqlDatabasesUnit):
    default = Slot(ShopDatabase)
    replica = Slot(ShopDatabase)
```

A backend:

```python
class Mysql:
    """The marker of the dialect."""


class MysqlTemplate[RowType = tuple[t.Any, ...]](BaseSqlTemplate[Mysql, RowType]):
    FORBIDDEN = (*BaseSqlTemplate.FORBIDDEN, "#", "%")
    # _get_placeholder, _quote_name


class MysqlQueriesUnit(BaseSqlQueriesUnit[Mysql]):
    dml_insert = Slot(MysqlInsertBuilder)
    ...

    @t.override
    def create_template(self, text: t.LiteralString) -> MysqlTemplate[t.Any]:
        return MysqlTemplate(text)


class MysqlDatabase(BaseSqlDatabase[Connection, Mysql]):
    queries = Slot(MysqlQueriesUnit)
```

What changes in the core:

- `BaseSqlTemplate` is the base of level 2; `SqlTemplateBuilder`, the reading of literals
  and comments, its data of a dialect and `SQL_KEEP_COMMENTS`, none of them
  released, go.
- `BaseSqlQueriesUnit` has `create_template(text)`.
- `BaseSqlDatabase[ConnectionType, DialectType]`, a unit and a component,
  and the runners taking a `Statement` stay as released in 0.12.0.

Checked by mypy: the dialect and the type of a row, the dialect of a
fragment, the arguments of a builder. When a template is made: its text. At
the creation of the project: the slots. At run time: the number of params,
what a builder is given. Not checked: a backend that forgets a slot of the
queries unit fails at its first use, so the contract builds by each.

## Threats

| Category | Threat | Answer |
|---|---|---|
| Tampering | a value put into the text | a value is a param, bound; a name is an `SqlName`, quoted |
| Tampering | a quote or a comment of a template moving a placeholder into a literal | refused when the template is made |
| Tampering | an f-string given to `BaseSqlTemplate`, or a `Statement` made by hand from one | on its author: no check can tell it; the docstring and the README say so |
| Information disclosure | values in a log | `repr(Statement)` shows the text alone |
| Denial of service | an insert of rows past the limit of parameters of a driver | the caller batches; the builder does not split: one call, one statement |

## Pre-mortem

- No literal in a template is in the way: `''`, `INTERVAL '1 day'`. A value
  takes most places; the rest is a `Statement` by hand, and a mark is lifted
  only by a design.
- The builders grow into a query language: a builder is one statement with
  fixed parts.
- Too much to write for a backend: accepted, simple code over a clever core.
- The type of the dialect is in the way of an addon: it is one type
  parameter, and `Any` turns it off.

## Alternatives

- `db.queries.sql(text)`, one object a text, kept in the unit: the process
  would keep every text given to it.
- Read the template as the server does: built first; the rules of each
  server are many, and two injections were found on a server alone.
- A function with `lru_cache`, `mysql(text, *params)`: the template is read at
  its first call, and has no place of its declaration; an object has.
- Check the template at the first `build`: lazy state, and a bad template
  found late.
- The builders in the core, routed by a code of the backend: a registry keyed
  by a string, and a place to add an implementation in from outside.
- `project.sql.queries`, one a project: a project has databases of two
  dialects.
- A subclass `MysqlStatement(Statement)`: the database cannot then say "my
  statement of any row", a type parameter takes no parameter of its own.
- `Slot(SqlInsertBuilder[Mysql])`, no classes of a backend: mypy lets it by,
  and it is no class at run time.
- An object of parameters a builder, `build(parameters)`: it was to tell the
  queries apart, which the slot does.
- Units of the groups, `queries.dml.insert`: the subtree of a database three
  levels deep instead of two, a class more in every backend and every
  replacement. A prefix groups as well.

## Open questions

1. A query of an addon that differs by dialect, none of the builders of the
   core: how its builder gets into the units of the backends. Until one is
   met, an addon writes templates.
2. The tables: `Table` and `Column` here are the least the builders need.
   They are to be the entities of `sql.schema.<space>.<table>.<column>`: the
   builders and a query of one's own take their names there, as `SqlName`.
   The draft of `sql/schema` has `Space`, `PkColumn`, `FkColumn`; an earlier
   idea, a typed `Column[V]` whose table is its record too (story 9). Also
   the type of a row of `values`, any tuple here. To be designed with the
   builders.
3. A type of one driver, an array or JSON of psycopg, is not in `SqlValue`: a
   wider union of that backend, when one is needed.

## Slices

1. ingot-sql: `BaseSqlTemplate` of level 2, `SqliteTemplate`, `db.queries.create_template`;
   the
   reading of templates goes. A breaking one, not released before 3.
2. ingot-mysql and ingot-postgresql on a checkout of that ingot-sql: their
   `BaseSqlTemplate` and queries unit, tested on their servers.
3. The releases: ingot-sql, then ingot-mysql, ingot-postgresql.

Then, each a slice by "How a builder is made": `dml_insert`, `dml_upsert`,
`ddl_create_table` and the tables they need; select, update, delete; a SQL
storage of ingot-auth, one for the three backends.
