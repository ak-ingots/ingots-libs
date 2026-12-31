# ingot-sql: the schema, the names of tables and columns in code

- Status: Accepted
- Packages: ingot-sql; the auth space sketched in ingot-auth against it
- Date: 2026-12-11; 2026-12-25, the names after the statements of
  [sql-layer](../sql-layer/README.md)
- ADRs: [0004](../../adr/0004-static-composition-with-typed-slots.md),
  [0007](../../adr/0007-code-layout-and-naming.md),
  [0014](../../adr/0014-name-a-class-by-its-kind-or-its-role.md),
  [0018](../../adr/0018-check-a-redeclared-slot-by-its-kind.md)

## Problem

A query names its tables and columns. Written as text at each place, they
cannot be renamed by an application, and a slip is found by the server. The
names are to be in one place, typed, and replaceable.

The schema is a mirror of the structure of the database in code, no more: no
types, defaults, indexes nor constraints. Those belong to the migrations, of
a later design or of a tool of the application.

## Actors

- The author of an addon on SQL: declares its tables, queries them.
- The author of an application: merges the addons, renames, extends.

## Stories

| # | Actor | Story | Now or later |
|---|---|---|---|
| 1 | author of an addon | I declare my tables once and take their names in my queries. | now |
| 2 | author of an application | I merge the schemas of my addons. | now |
| 3 | author of an application | I rename a table or a column of an addon, whose queries follow. | now |
| 4 | author of an application | I add a column of my own to a table of an addon, and use it typed. | now |
| 5 | author of an addon | A method of mine joining two tables takes only a reference to the other. | now |
| 6 | author of an application | A builder takes a table and its columns. | later, with [sql-layer](../sql-layer/README.md) |
| 7 | author of an application | I migrate the database. | later |
| 8 | author of an application | A space says which databases it lives in. | later, with 7 |
| 9 | author of an application | A row of a table has its type. | later |
| 10 | author of an addon | I declare once the tables of one shape, a month of a log each, and take one by its key. | now |

## Rules and examples

- Rule: a name of a statement is a `BaseSqlName`, `get_name() -> str`:
  `SqlTable`, a bound column. `db.queries.quote_name` quotes what `get_name`
  gives.
  - Example: `f"SELECT {quote(users.name)} FROM {quote(users)}"`.
- Rule: a column is declared and bound, as `Factory` and `BoundFactory` of
  ingots. `SqlColumn("uid")` is a class attribute of a table; on the table it is a `BoundSqlColumn`, its name and its table,
  `get_table()`. Only a bound one is a name of a statement. On a table a
  column is read only.
  - Example: `AuthProfilesTable.uid` given to `quote_name`: refused by mypy.
- Rule: a table is a class, `tbl_name` and its columns as class attributes;
  `list_columns()` iterates them bound, in the order of their declaration.
  - Example: a column may be called `name`, since the table's is `tbl_name`.
  - A column attribute starting with `tbl_` is refused, `TypeError`, so the
    table can have more of its own later.
- Rule: a table is extended or renamed by inheritance.
  - Example: `AppProfilesTable(AuthProfilesTable)` renames the table to
    `users` and `name` to `login`, and adds `locale`; a column of the parent
    is bound to the table of the application.
- Rule: a column is of one kind, the keys are methods of the table, written
  as the constraints of `CREATE TABLE` apart from the columns.
- Rule: the key is `get_pk()`, a tuple of its columns, one or several; empty
  by default.
  - Example: the members of a group, `(self.group, self.profile_uid)`.
- Rule: a reference is a method giving `SqlForeignKey[T]`, the class of the
  table referred to and the columns referring to its key, marked
  `@sql_foreign_key`; to its own table, written the same.
  - A method relating two tables takes `SqlForeignKey[T]` and `T`.
  - Example: the reference of the sessions to the profiles joined with the
    orders of a shop: refused by mypy.
  - A column renamed by an application is the one the keys give.
  - A one to one: the reference of the secrets to the profile is its key.
  - A table an application replaces by its subclass is still the one
    referred to.
  - `table.list_foreign_keys()` gives them all.
- Rule: many tables of one shape are one `SqlShardedTable`, declared as any
  table. `get_shard(key)` gives the table of a shard, of the same class,
  named `tbl_name`, `_`, the key. An empty key is no shard.
  - Example: `space.activities.get_shard("202612").who`, a table
    `auth_activities_202612`; renamed by an application, `log_202612`.
  - A shard of a shard is named by its own key alone.
  - The table of the space is of no shard: its `get_name` is
    `SqlStatementError`, made by `for_name`, at run time alone.
  - Which shards there are, and which one a key goes to, is of the storage,
    not of the schema. Each `get_shard` makes a table, so the columns of two
    are not equal: keep the shard through a query.
- Rule: a space is a logically indivisible block of tables, those of one
  addon: the future bindings give databases to a space, never to a table of
  it. It is an entity holding them as plain attributes, a closed set. An
  application replaces a table by a subclass of the space in the slot.
  - Example: a table of another class than the one replaced: refused by mypy.
  - A reference of its tables to a table that is not of it, or not by the
    whole of its key, is `TypeError` when the space class is made. To a table
    of another space, columns alone, no reference. A reference of no
    columns is refused too.
- Rule: the spaces are slots of `project.sql.schema`; an application merges
  the schema units of its addons by inheritance.
- Rule: the columns are plain classes, their name read by `get_name()` alone.
  A bound column is made at each access, equal by its table and name.

## API sketch

The prototype, [schema/](schema/),
`make check-prototype P=docs/design/sql-schema/schema`: `sql_stub.py` the
core, `app.py` two addons and an application, `check_types.py` run on
`sqlite3`, `mistakes.py` what mypy refuses.

An addon:

```python
class AuthProfilesTable(SqlTable):
    tbl_name = "auth_profiles"
    uid = SqlColumn("uid")
    name = SqlColumn("name")

    @t.override
    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        return (self.uid,)


class AuthSessionsTable(SqlTable):
    tbl_name = "auth_sessions"
    uid = SqlColumn("uid")
    profile_uid = SqlColumn("profile_uid")

    @t.override
    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        return (self.uid,)

    @sql_foreign_key
    def fk_profile(self) -> SqlForeignKey[AuthProfilesTable]:
        return SqlForeignKey(AuthProfilesTable, self.profile_uid)


class AuthSpace(SqlSpace):
    profiles = AuthProfilesTable()
    sessions = AuthSessionsTable()


class AuthSqlSchemaUnit(SqlSchemaUnit):
    auth = Slot(AuthSpace)


class AuthSqlUnit(SqlUnit):
    schema = Slot(AuthSqlSchemaUnit)


profiles = project.sql.schema.auth.profiles
quote, marks = db.queries.quote_name, db.queries.generate_placeholders()
find_name = Statement(
    f"SELECT {quote(profiles.name)} FROM {quote(profiles)}"
    f" WHERE {quote(profiles.uid)} = {next(marks)}"
)
```

A method relating two tables:

```python
def build[TableType: SqlTable](
    self,
    column: BoundSqlColumn,
    fk: SqlForeignKey[TableType],
    joined: TableType,
) -> BoundStatement:
    (own,), (pk,) = fk.get_columns(), joined.get_pk()


JOIN.build(profiles.name, sessions.fk_profile(), profiles)
```

Tables of one shape:

```python
class AuthActivitiesTable(SqlShardedTable):
    tbl_name = "auth_activities"
    uid = SqlColumn("uid")
    who = SqlColumn("who")


activities = space.activities.get_shard(month)
f"SELECT {quote(activities.who)} FROM {quote(activities)}"
```

An application:

```python
class AppProfilesTable(AuthProfilesTable):
    tbl_name = "users"
    name = SqlColumn("login")
    locale = SqlColumn("locale")


class AppAuthSpace(AuthSpace):
    profiles = AppProfilesTable()


class AppSqlSchemaUnit(AuthSqlSchemaUnit, ShopSqlSchemaUnit):
    auth = Slot(AppAuthSpace)
```

Checked by mypy: the class of a replaced table, the columns read, that a
column is bound, that a reference is of the table it is related to, that a
subclass declaring a reference again keeps the table referred to. At the
creation of a table class: the `tbl_` prefix. At the creation of a space
class: that its references stay in it and give the whole key. Not checked:
that the database has what the schema says, that a column given to a method
or to a key is of its table, that a method of a reference is marked.

## What the builders will take

Not built here; the shapes the schema has to allow.

- `db.queries.dml_insert.build(table, (table.uid, table.name), rows)`: the
  columns are given, not read from the table, so a column of the application
  with a default of the server stays out of the statement of an addon.
- `dml_upsert.build(table, columns, key, row)`: the key columns the same way.
- `ddl_create_table` needs types and constraints, which the schema does not
  hold: it goes with the migrations, which take the names from the schema.
- A builder that needs all the columns: `table.list_columns()`.

## Threats

| Category | Threat | Answer |
|---|---|---|
| Tampering | data of outside made a name of a table or a column | the schema is code of its author; a name is quoted by `quote_name` |

## Alternatives

- Tables and columns as entities in slots: nothing of a column needs a
  project, and a table is replaced whole by its space.
- Tables as dataclasses, columns their fields: a column then does not know
  its table, and an override with no annotation keeps the default of the
  parent without a word.
- A field `name` of a table: no column could be called `name`.
- The space as a unit: it holds no slots.
- Keys as kinds of columns, `PkColumn`, `FkColumn` and one for both: a kind
  a combination, and no key of several columns.
- Keys as class attributes, `SqlForeignKey(profile_uid, ...)`: a column an
  application declares again would have to be found by its attribute.
- Finding the methods of references by a prefix of their name: a computed
  name.
- Types, constraints, defaults in the schema: a second source of truth beside
  the migrations.

- Shards behind a wrapper, `SqlShardedTable(AuthActivitiesTable)`: replaced
  by an application, mypy keeps the class of the parent and hides its columns.
- A `TablesSet` or a pool in the schema: it would promise to list or give
  out shards, which the storage knows.
- Not this: a partitioned table of a server is queried by its own name, a
  `SqlTable`; shards in several databases are the bindings of a space, later.

## Open questions

None.

## Slices

1. ingot-sql: `BaseSqlName`, `SqlColumn`, `BoundSqlColumn`,
   `SqlForeignKey`, `sql_foreign_key`, `SqlTable`, `SqlShardedTable`,
   `SqlSpace`,
   `SqlSchemaUnit` in the slot `sql.schema`; `quote_name` takes any
   `BaseSqlName`; the contract builds by a table and a column. Checked by a
   sketch of the auth space in ingot-auth, `contrib/storages/sql`, on a
   checkout of ingot-sql, then released.
