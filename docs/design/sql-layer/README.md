# ingot-sql: statements of a dialect and their builders

- Status: Accepted
- Packages: ingot-sql, ingot-mysql, ingot-postgresql; later a SQL storage of
  ingot-auth
- Date: 2026-12-07
- ADRs: [0004](../../adr/0004-static-composition-with-typed-slots.md),
  [0005](../../adr/0005-addons-ship-contract-tests.md),
  [0007](../../adr/0007-code-layout-and-naming.md),
  [0008](../../adr/0008-move-dependents-after-a-breaking-release.md),
  [0014](../../adr/0014-name-a-class-by-its-kind-or-its-role.md),
  [0017](../../adr/0017-change-an-api-by-its-consumers.md),
  [0018](../../adr/0018-check-a-redeclared-slot-by-its-kind.md)

Slice 5 of [sql-databases](../sql-databases/README.md), and a change of what
it built: `db.compile(Sql)` gives way to builders.

## Problem

The runners take a template, `Sql`, and the database turns it into the text
of its driver on the way. The template binds values and nothing else: a name
of a table cannot be given to it, and where the dialects differ, an upsert,
the types of a `CREATE TABLE`, the quotes, it has no place for the
difference. An addon on SQL would write its storage three times. The
statement of a backend has to be built apart and before it is run, by
something of that backend.

Not an ORM: no session, no change tracking, no lazy relation. One call of a
builder is one statement, and the statement is there to see.

## Actors

- The author of an application: runs statements, changes a builder.
- The author of an addon on SQL: writes a storage once for any dialect.
- The author of a backend: declares the builders of its dialect.

## Stories

| # | Actor | Story | Now or later |
|---|---|---|---|
| 1 | author of an application | I run a statement built before, and see its text with no database. | now |
| 2 | author of an application | A statement of one dialect given to another database is refused by mypy. | now |
| 3 | author of an application | I build a query of my own from a template, names of tables and columns included. | now |
| 4 | author of an addon | I write a storage once, for whatever database the application plugs. | now |
| 5 | author of an addon | I insert, upsert and create a table without knowing the dialect. | now |
| 6 | author of an application | I change a builder once, for a master and its replicas. | now |
| 7 | author of a backend | I declare only what my dialect does differently. | now |
| 8 | author of an application | Select, update, delete, the DDL of a migration. | later |
| 9 | author of an application | Typed tables, a row as a record. | later |

## Rules and examples

- Rule: the runners take a `Statement`, never a template nor a `str`. One
  written by hand is as good: the builders cover the typical queries, CRUD,
  not every query.
  - Example: `tx.execute(Sql("DELETE FROM users"))`: refused by mypy.
- Rule: a statement carries its dialect, a marker of types alone:
  `Statement[Mysql, RowType]`, `MysqlStatement[RowType]` its alias.
  - Example: a statement built by a PostgreSQL database, executed on a MySQL
    one: refused by mypy. A statement of `Mariadb(Mysql)` goes to MySQL, not
    the other way.
  - Where the dialect is `Any`, as `SqlProject.sql.databases.default` is,
    nothing is checked: a project of a backend, or code generic over the
    dialect, is checked.
- Rule: a database holds the builders of its dialect, `db.queries`; no code
  of a backend and no router. Each database has its own entities of them: a
  master and four replicas make five sets, stateless, created on first use.
- Rule: the route is the attribute,
  `db.queries.dml_insert.build(Users, values)`; nothing is dispatched by a
  type at run time.
- Rule: `build` of a builder takes what its statement needs, plain arguments,
  no object of parameters. A builder keeps no state: what a build carries
  goes through its private methods, its own affair.
- Rule: an attribute of a builder starts with the group of its statement,
  some thirty builders to come: `ddl_` (`ddl_create_table`), `dml_`
  (`dml_insert`, `dml_upsert`), `dql_` (select), `dcl_`, `tcl_`; their
  modules by the same groups, `queries/ddl/`, `queries/dml/`. `sql`, the
  template, is of none.
- Rule: the other builders render through `queries.sql`, so the placeholder,
  the quotes and the escaping of a dialect are written once.
- Rule: the promise is of the `Statement` a builder gives: no value in its
  text, no injection. What it is put together from, templates, parts, state,
  is the builder's own and may change.
- Rule: values are bound; names are quoted by the dialect, given as
  `SqlName`; the text of a template is code.
  - Example: PostgreSQL on psycopg doubles every `%`, one of a name too.
- Rule: a string literal and a quoted name of a template pass as written; `{}` is a placeholder outside them alone, `{{` and `}}` the braces
  there. What they are is of the dialect: its quotes and what escapes in them,
  what starts its comments, whether they nest.
  - Example: `'{}'` given a value: refused. Rendered as a placeholder, as the
    released `compile` does, it lets a value out of the quotes on MySQL.
- Rule: a fragment never changes what the text around it means. A state
  machine reads each text for its placeholders, then the whole statement
  once more: its literals, quoted names and comments must be those of the
  texts, at their places. The prototype, reading each fragment by a pattern,
  is short of this.
- A dialect tells what to read in `SYNTAX`, an `SqlSyntax`: its quotes
  (`SqlQuote`), comments and the placeholders of its driver. Data of reading
  alone; what a statement is written as stays in the hooks and the builders.
- Rule: the driver reads in the text of a statement the placeholders the
  builder put there and no other, else refused: none inside a literal or a
  comment, no `?` nor `?1` of the author, none glued out of two texts.
- Rule: a comment of a template does not reach the driver: a space takes its
  place, braces in it neither placeholders nor doubled. What is not read by
  the server cannot be read there otherwise than here. An optimizer hint,
  `/*+`, is refused then: dropped silently, it would change what the query
  does.
  - `SQL_KEEP_COMMENTS = True`, of the configs of ingot-sql, false by
    default, keeps them as written, for the tags of a log or the hints. The
    hook of a builder reading it is overridden to keep them for one database.
  - The code of MySQL and MariaDB in a comment, `/*!` and `/*M!`, is left out
    always: the server ends it elsewhere than the first `*/`, and a value got
    out of its quotes so. Such code is written without the comment.
- Rule: a builder refuses unfit arguments before the driver, `SqlStatementError`:
  an insert of no rows, a row that does not match the columns, an upsert with
  no key.

## Flows

```mermaid
sequenceDiagram
    participant Code
    participant Builder as db.queries.dml_upsert
    participant Template as db.queries.sql
    participant Tx as Transaction
    Code->>Builder: build(Users, value)
    Builder->>Template: build(Sql of the dialect)
    Template-->>Code: Statement[Mysql]
    Code->>Tx: execute(statement)
```

## API sketch

The prototype, [builders/](builders/),
`make check-prototype P=docs/design/sql-layer/builders`: `sql_stub.py` the
core, `backends_stub.py` SQLite (run on `sqlite3`), MySQL and PostgreSQL
(building alone), `app.py` the consumers, `mistakes.py` what mypy refuses.

An addon, once for any dialect:

```python
async def save_user[DialectType](
    db: BaseSqlDatabase[t.Any, DialectType], name: str, age: int
) -> None:
    statement = db.queries.dml_upsert.build(Users, (name, age))
    async with db.transaction() as tx:
        await tx.execute(statement)


# a query of its own, from a template
statement = db.queries.sql.build(
    Sql[tuple[int]](
        "SELECT {} FROM {} WHERE {} = {}",
        SqlName("age"), SqlName("users"), SqlName("name"), name,
    )
)
```

An application, a builder of its own for the master and the replica:

```python
class ShopSqlInsertBuilder(MysqlSqlInsertBuilder):
    @t.override
    def _compose(
        self, table: type[Table], values: Sequence[tuple[t.Any, ...]]
    ) -> Sql[t.Any]:
        return Sql("{} /* shop */", super()._compose(table, values))


class ShopSqlQueriesUnit(MysqlSqlQueriesUnit):
    dml_insert = Slot(ShopSqlInsertBuilder)


class ShopDatabase(MysqlDatabase):
    queries = Slot(ShopSqlQueriesUnit)


class ShopSqlDatabasesUnit(SqlDatabasesUnit):
    default = Slot(ShopDatabase)
    replica = Slot(ShopDatabase)
```

A backend:

```python
class Mysql:
    """The marker of the dialect."""


class MysqlSqlTemplateBuilder(SqlTemplateBuilder[Mysql]):
    # SYNTAX, _get_placeholder, _quote_name, _escape_literal
    ...


class MysqlSqlInsertBuilder(SqlInsertBuilder[Mysql]):
    pass  # as the default, and a class still


class MysqlSqlQueriesUnit(SqlQueriesUnit[Mysql]):
    sql = Slot(MysqlSqlTemplateBuilder)
    dml_insert = Slot(MysqlSqlInsertBuilder)
    ...


class MysqlDatabase(BaseSqlDatabase[Connection, Mysql]):
    queries = Slot(MysqlSqlQueriesUnit)
```

What changes in the core:

- `BaseSqlDatabase[ConnectionType, DialectType](Unit, Component)`: a
  component need not be a leaf. `Component` is its life, configured
  asynchronously and shut down; `Unit` its place, a node of the tree, here
  of its builders. Tried on ingots as released: the project opens and shuts
  it down, the builders are at `sql.databases.default.queries.sql`.
- `SqlTransaction.execute`, `fetch_one`, `fetch_all` take a
  `Statement[DialectType, RowType]`.
- `db.compile`, `_get_placeholder` and `_escape_literal` of the database go,
  the two hooks to `SqlTemplateBuilder`.
- `sql/queries/`: `SqlQueriesUnit`, `BaseSqlBuilder`, the builders.
  `BaseSqlBuilder` gives the rendering and no `build`: each builder has a
  signature of its own.
- Names: `SqlInsertBuilder`, `MysqlSqlInsertBuilder` of a backend; the group
  is in the slot and the module, not in the class.

Checked by mypy: the dialect and the type of a row, the arguments of a
builder. At the creation of the project: the slots. At run time: what a
builder is given. Not checked: a backend that forgets a slot of the queries unit fails
at its first use, so the contract builds by each.

## Threats

| Category | Threat | Answer |
|---|---|---|
| Tampering | a value put into the text | values are bound; `Sql` takes code, `SqlName` quotes |
| Tampering | a `Statement` made by hand from an f-string | a legitimate way, the builders covering the typical queries alone; its text is on its author |
| Information disclosure | values in a log | `repr(Statement)` shows the text alone |
| Denial of service | an insert of rows past the limit of parameters of a driver | the caller batches; the builder does not split: one call, one statement |

## Pre-mortem

- The builders grow into a query language: a builder is one statement with
  fixed parts; the rest is a template.
- Too much to write for a backend, a class a builder a dialect: the classes
  are one line, and the contract tells one missing.
- The type of the dialect is in the way of an addon: it is one type
  parameter, and `Any` turns it off.

## Alternatives

- The builders in the core, routed by a code of the backend: a registry keyed
  by a string, and a place to add an implementation in from outside.
- `project.sql.queries`, one a project: a project has databases of two
  dialects.
- A subclass `MysqlStatement(Statement)`: the database cannot then say "my
  statement of any row", a type parameter takes no parameter of its own.
- `Slot(SqlInsertBuilder[Mysql])`, no classes of a backend: mypy lets it by,
  and it is no class at run time.
- The database a `SlotsOwner`, no unit: a node that is not named one, a gap
  in the chain of units, and the two hooks of `Unit` written again.
- An object of parameters a builder, `build(parameters)`: it was to tell the
  queries apart, which the slot does; made to be taken apart at once, thirty
  classes and names more.
- Units of the groups, `queries.dml.insert`: the subtree of a database three
  levels deep instead of two, a class more in every backend and every
  replacement. A prefix groups as well.
- `DIALECT: ClassVar` of data, one compiler reading it: a difference of
  structure, an upsert, does not fit in data.

## Open questions

1. A query of an addon that differs by dialect, none of the builders of the
   core: how its builder gets into the units of the backends. Until one is
   met, an addon writes templates and uses the core builders.
2. The tables: `Table` and `Column` here are the least the builders need.
   The draft of `sql/schema` has `Space`, `PkColumn`, `FkColumn`; an earlier
   idea, a typed `Column[V]` whose table is its record too (story 9), its
   `where` by `Column.eq(value)`. Also the columns of an insert, all of the
   table here, and the type of a row of `values`, any tuple here. To be
   designed with select, story 8, the columns of an insert with slice 3.

3. A placeholder against a quote on a driver that substitutes on the client:
   `'a'{}` becomes `'a''v'`, one literal of MySQL. The value stays inside,
   the meaning changes: ingot-mysql is to refuse it, slice 1, pull request 3.

## Slices

Slice 1 is four linked pull requests, each green on its own:

1. ingot-sql, the core: `sql/queries/` with `SqlQueriesUnit`,
   `SqlTemplateBuilder`, `SqlName`, the literals and comments, `Statement` of
   a dialect. It adds alone: the runners and `db.compile` stay, so that SQLite
   runs as before.
2. ingot-sql, `contrib/aiosqlite`: the queries of SQLite, and the switch: the
   runners take a `Statement`, `db.compile` and the hooks of the database go,
   the contract moves. Then the release, a breaking one.
3. ingot-mysql, on that release: its `sql/queries/` and the tests of its
   dialect. A release.
4. ingot-postgresql, the same.

Between 2 and 3, found on the way: ingot-sql again, the comments dropped and
`SQL_KEEP_COMMENTS`, a release; ingot-mysql and ingot-postgresql take that
one.

Then, each a slice:

2. `dml_insert`, `dml_upsert`, `ddl_create_table` and the tables they need.
3. Select, update, delete, once their design is added here.
4. A SQL storage of ingot-auth, one for the three backends.
