# ingot-sql: the databases, their transactions and backends

- Status: Built, slices 1-4, released as ingot-sql 0.11.0, ingot-mysql 0.6.0
  and ingot-postgresql 0.2.0 (2026-12-05); slice 5, the tables, is the
  design of [sql-layer](../sql-layer/README.md), which in ingot-sql 0.12.0
  replaced `db.compile` and the placeholder hooks of a database, here in
  story 6, the rules and the flows, by the builders of a dialect
- Packages: ingot-sql (the core and the backend of SQLite), ingot-mysql and
  ingot-postgresql, each an addon of its own
- Date: 2026-12-05
- ADRs: [0004](../../adr/0004-static-composition-with-typed-slots.md),
  [0005](../../adr/0005-addons-ship-contract-tests.md),
  [0007](../../adr/0007-code-layout-and-naming.md),
  [0010](../../adr/0010-keep-contracts-under-testing.md),
  [0012](../../adr/0012-design-a-feature-before-building-it.md),
  [0014](../../adr/0014-name-a-class-by-its-kind-or-its-role.md),
  [0017](../../adr/0017-change-an-api-by-its-consumers.md),
  [0021](../../adr/0021-keep-the-data-of-an-owner-apart.md)

## Problem

An application on a SQL database writes, today, the plumbing of its driver
itself: the pool opened and closed with the project, the configs, the
transaction around a unit of work, the errors. The skeleton of ingot-sql
holds no code. Before the typed tables and the typical queries of
[sql-layer](../sql-layer/README.md), the addon needs the databases they run
on: a backend picked once, as `sql.databases.default`, and the code of the
application, and of other addons, written once against any of them, as far
as SQL itself allows. A portable SQL is not promised: the dialects differ,
and moving the data is a migration. What is common is the life of the
pool, the transaction, the binding of the values, the errors of the
constraints, and the contract that every backend passes.

The previous attempt (`old-ingots-libs/ingot-sql`, 2025-10) taught what to
avoid: a second package, `ingot_sqlite`, repeating the project, the settings
and the logging; the connections in a registry keyed by a string of the
backend; a wrapper hiding the driver behind the least common part of all;
sqlite3 called in the loop.

## Actors

- The author of an application: picks a backend for each database,
  configures it by the environment, runs statements in a transaction.
- The author of an addon on SQL (a storage of ingot-auth one day): writes
  against `BaseSqlDatabase`, knowing no backend.
- The author of a backend: implements the hooks of a driver, passes the
  contract.
- An operator: sets the path or the server and the credentials, the size of
  the pool.

## Domain

- Events: `DatabaseOpened`, the pool open at the start; `TransactionCommitted`,
  `TransactionRolledBack`, by an error or a cancellation; `DatabaseClosed`,
  at the shutdown.
- Commands: `transaction()` of a database, by the code of the application;
  `execute`, `fetch_all`, `fetch_one` of a transaction.

## Stories

| # | Actor | Story | Now or later |
|---|---|---|---|
| 1 | author of an application | **I pick the backend of my database once and configure it by the environment.**<br>• `pip install "ingot-sql[aiosqlite]"`; `class AppProject(SqliteProject)`, its `sql.databases.default` a `DefaultSqliteDatabase`; the slot of the core is abstract, as the mailer of ingot-mail.<br>• A backend gives the same set, of its own: its configs, its settings unit, its databases unit, its `sql` unit, its project. SQLite in the contrib of the core: `SqliteConfigs` with `SQLITE_DEFAULT_PATH`, `_TIMEOUT` (the wait for a lock), `_POOL_SIZE`, `:memory:` by default, one connection; `SqliteSettingsUnit`, `SqliteSqlDatabasesUnit`, `SqliteSqlUnit`, `SqliteProject`. `ingot-mysql` the same: `MysqlConfigs` with `MYSQL_DEFAULT_*`, ..., `MysqlProject`.<br>• The core keeps `SqlConfigs` with its own alone, `SQL_LOGGING_LEVEL`: an operator lists the configs of the backend in use, none of another. | now |
| 2 | author of an application | **I run statements in a transaction, written once for any backend.**<br>• `db = await self.project.sql.databases.default`; `async with db.transaction() as tx:` committed at the end, rolled back on an error or a cancellation; `await tx.execute(Sql("INSERT INTO users VALUES ({}, {})", name, age))`, the rows changed; `fetch_one`, the row or none, a tuple.<br>• `Sql[tuple[str, int]](...)` tells the type of a row, `tuple[Any, ...]` if not told: `fetch_one` and `fetch_all` give rows of it, and mypy checks their use.<br>• `{}` a value, bound, in the style of the driver (`?`, `%s`, `$1`); a value that is a `Sql` is a fragment put in its place, its values numbered with the rest. | now |
| 3 | author of an application | **I read the rows of a query as they come, not all held at once.**<br>• `async with tx.fetch_all(sql) as rows: async for row in rows: ...`, a batch held at a time; the cursor closed when the block ends, read to the end or left by `break`.<br>• A list where the caller wants one: `[row async for row in rows]`; an aggregate is the caller's. | now |
| 4 | author of an application | **I tell a constraint refused, a failure to retry, and a bug apart, on any backend.**<br>• `SqlIntegrityError`, a constraint refused the change: unique, foreign key, not null, check; an answer for the logic of the domain.<br>• `SqlTransientError`, the transaction may succeed run again: a deadlock, a serialization failure, a lock not taken in time, the connection lost; the retry is the caller's, of the whole transaction.<br>• `SqlDatabaseError` the rest of the driver, a bug: a syntax, a table missing; `SqlStatementError` a statement unfit before the driver. All `SqlError`.<br>• The error of the driver the cause, its code kept, `error.code`: `SQLITE_BUSY`, `1062`, `23505`. A caller imports nothing of the driver. | now |
| 5 | author of an application | **I reach the driver where the core is not enough.**<br>• `tx.connection`, the connection of the driver as it is, typed by the backend: `aiosqlite.Connection`, `asyncpg.Connection`; in the same transaction. | now |
| 6 | author of an application | **I see what goes to the database without one.**<br>• `db.compile(sql)`, a `Statement(text, values)`, pure: the tests compare it, the logs show the text; `repr(Sql)` shows no values. | now |
| 7 | author of a backend | **I prove my backend by the contract.**<br>• `SqlDatabaseContract` of `ingot_sql.testing.contracts`: commit, rollback on an error and on a cancellation, a connection to a transaction alone, the placeholders numbered across fragments, a unique key as `SqlIntegrityError`, a lock held elsewhere as `SqlTransientError`, a table missing as `SqlDatabaseError`, an error of the block not translated, rows read as they come and the cursor closed on a `break`, no statement while rows are read, `fetch_one` the first row, everything closed at the shutdown. aiosqlite runs it in the unit tests, a backend of a server against its server in `make integration`. | now |
| 8 | author of an application | **I keep several databases, of several backends.**<br>• `analytics = Slot(AnalyticsPostgresqlDatabase)` in a subclass of the databases unit, its configs of its own. | now, by the slots |
| 9 | author of an application | Typed tables and typical queries, `Select(Users, where=Users.name.eq(...))`, compiled by the same database. | later, [sql-layer](../sql-layer/README.md) |
| 10 | operator | `sql databases list` and `ping` on the command line. | later |
| 11 | author of an application | A transaction of a level of isolation, read only; a savepoint. | later: arguments of `transaction()` with defaults |
| 12 | author of an application | Migrations of the schema. | later, a design of its own |
| 13 | author of an application | A unique key told from a foreign key, the name of the constraint: subclasses of `SqlIntegrityError`, a property `constraint`. Every backend can (SQLite by the text of its message alone). | later, when a consumer asks |
| 14 | author of an application | A retry of a transaction on `SqlTransientError`, a helper with a limit and a backoff. | later, as in ingot-mail the caller's |
| 15 | author of an application | **I run a statement out of any transaction.**<br>• `async with db.connection() as conn:`, each statement committed by itself; `conn` has the `execute`, `fetch_all`, `fetch_one` and `.connection` of a transaction, of a base they share, and its rules: the connection of the pool to the block alone, the errors translated, no statement while rows are read.<br>• For what a transaction refuses, `VACUUM`, `PRAGMA journal_mode` of SQLite, `CREATE INDEX CONCURRENTLY` of PostgreSQL; a hot read without the round trips of `BEGIN` and `COMMIT`; a long read holding no snapshot.<br>• `fetch_all` of PostgreSQL in a short read-only transaction of its backend, as asyncpg reads a cursor in one alone. Writes in a row are not atomic: the name tells it. | later, with its first consumer: a command of maintenance or a hot read under load |

## Rules and examples

- Rule: a transaction holds its connection alone, from the pool, until it
  ends; a second waits for a free one.
  - Example: a pool of one, two tasks: the second begins after the first
    commits.
- Rule: a transaction ends by a commit when its block ends, by a rollback
  when an exception, a cancellation too, leaves it.
  - Example: a timeout cancels an operation in the middle of an `UPDATE`:
    nothing of it stays.
  - Question: the statement already running in the driver. aiosqlite runs
    it on in its thread after the cancellation; the backend interrupts it
    (`interrupt()`) before the rollback.
- Rule: a commit that would be a rollback raises: the rows of a block are
  never lost in silence.
  - Example: an error caught within the block, any on PostgreSQL, a deadlock
    on MySQL: its commit is a `SqlDatabaseError`.
- Rule: values are bound, never put into the text; the text of `Sql` is
  code, a `LiteralString`.
  - Example: `Sql("... WHERE name = {}", name)`, never
    `Sql(f"... WHERE name = '{name}'")`. mypy takes a `LiteralString` for a
    `str` and does not refuse the second; pyright does.
- Rule: the placeholders match the values, `{}` alone; `{{` and `}}` are
  the braces themselves. Else `SqlStatementError` at `compile`, before the
  driver.
- Rule: the text between the placeholders goes to the driver as it reads
  it, by the hook `_escape_literal` of the backend; what it cannot carry is
  refused at `compile`.
  - Example: `Sql("... WHERE name LIKE 'a%' AND age >= {}", 18)` finds `al`
    on every backend; `Sql("SELECT '%s', {}", 1)` is refused on MySQL.
- Rule: the errors of the driver are translated by the base, around each
  call of a hook (`_acquire`, `_begin`, `_execute`, `_fetch_all`,
  `_fetch_one`, `_commit`,
  `_rollback`), by the hook `_translate_error(error)` of the backend; an
  exception of the block of the transaction is the caller's and leaves as
  it is. A backend translates by the code of the error, never by its text.
  - Example: `RuntimeError` raised in the block rolls back and leaves as
    `RuntimeError`; a unique key refused by `INSERT` leaves as
    `SqlIntegrityError`, code `SQLITE_CONSTRAINT_PRIMARYKEY`.
  - Example: PostgreSQL refuses a serialization at `COMMIT`:
    `SqlTransientError`, from `_commit`.
  - Example: another process holds the lock of SQLite beyond
    `SQLITE_DEFAULT_TIMEOUT`: `SqlTransientError`, code `SQLITE_BUSY`.

  | | integrity | transient |
  |---|---|---|
  | SQLite | `IntegrityError`, `SQLITE_CONSTRAINT_*` | `SQLITE_BUSY`, `SQLITE_LOCKED` |
  | MySQL | 1062, 1451, 1452, 1048 | 1213, 1205, 2006, 2013 |
  | PostgreSQL | SQLSTATE class `23` | `40001`, `40P01`, class `08` |
- Rule: an error carries its message and its context as whole objects,
  `args = (message, code)` or `(message, sql)`, no custom `__init__`: it
  pickles, and holds no value of a statement; the text of the driver, which
  may hold one (MySQL 1062 tells the duplicate entry), stays in the cause.
- Rule: the rows of `fetch_all` are read in batches as the caller iterates,
  the cursor of the driver closed when the block of `fetch_all` ends; no
  statement runs in the block, and its rows are not read after it.
  - Example: a report over a million rows sums them with a batch of a
    hundred held; `break` at the tenth closes the cursor, the transaction
    goes on.
  - Example: `UPDATE` for each row read: refused, `SqlStatementError`, on
    every backend: a connection of MySQL reads one result at a time, and a
    code that works on PostgreSQL alone would fail on a move. Read the rows,
    then change them, or one statement for all.
  - Why a block and not an iterator alone: an async generator left by a
    `break` closes when collected, not at once, and an open cursor of MySQL
    holds its connection until then.
- Rule: `fetch_one` gives the first row or none, by the hook
  `_fetch_one`, not by the stream of `fetch_all`: each backend reads one row
  its cheapest way, psycopg by a cursor of the client, one round trip,
  where its cursor of the server for a stream takes three. No check of a
  second row: it has no value for the domain (the user, 2026-12-05).
  - Example: `SELECT name FROM users ORDER BY name` by `fetch_one` gives
    the first name; the rows left unread hold the connection no longer.
  - Example: `SELECT name FROM users` meant `WHERE uid = {}`.
- Rule: the pool is the base's: its connections opened when the database
  is configured, each to one block at a time, one not reusable after its
  block (lost, or left in the middle of a reply by a cancellation) closed
  and its place opened again when next taken, so that a failure to open
  leaves the pool its size; all closed at the shutdown, one in a block
  when given back.
- Rule: a database in memory is one connection; a pool of more refused at
  the start.

## Flows

```mermaid
sequenceDiagram
    participant Code as Code of the application
    participant Db as BaseSqlDatabase
    participant Backend as Hooks of the backend
    participant Driver
    Code->>Db: async with transaction()
    Db->>Backend: _acquire()
    Backend->>Driver: a connection of the pool
    Db->>Backend: _begin(connection)
    Code->>Db: tx.execute(Sql)
    Db->>Db: compile(Sql), the text in the style of the driver
    Db->>Backend: _execute(connection, statement)
    Backend->>Driver: execute
    Driver-->>Db: an error of the driver
    Db->>Backend: _translate_error(error), raised from it
    alt the block ends
        Db->>Backend: _commit(connection)
    else an exception or a cancellation
        Db->>Backend: _rollback(connection)
    end
    Db->>Backend: the connection back to the pool
```

## API sketch

The prototype, [databases/](databases/),
`make check-prototype P=docs/design/sql-databases/databases`: an application
on SQLite, a shop on MySQL with a second database of PostgreSQL, the code of
both written once against `SqlProject`.
Its files follow the packages: `sql_stub.py` the core, which knows no
backend; `contrib_stub.py` SQLite as `ingot_sql.contrib.aiosqlite` plugs
into it; `backends_stub.py` MySQL and PostgreSQL as addons of their own
would; `app.py` the applications; `check_types.py` runs them,
`mistakes.py` what mypy refuses.

```python
class AppConfigs(SqliteConfigs):
    SQLITE_DEFAULT_PATH = ":memory:"  # the environment sets a file


class AppSettingsUnit(SqliteSettingsUnit):
    configs = Slot(AppConfigs)


class AppProject(SqliteProject):
    settings = Slot(AppSettingsUnit)


class ShopSqlDatabasesUnit(MysqlSqlDatabasesUnit):
    analytics = Slot(PostgresqlDatabase)


class ShopSqlUnit(MysqlSqlUnit):
    databases = Slot(ShopSqlDatabasesUnit)


class ShopProject(MysqlProject):
    sql = Slot(ShopSqlUnit)


async def add_user(project: SqlProject, name: str, age: int) -> bool:
    db = await project.sql.databases.default
    try:
        async with db.transaction() as tx:
            await tx.execute(Sql("INSERT INTO users VALUES ({}, {})", name, age))
    except SqlIntegrityError:
        return False
    return True


async def export_users(project: SqlProject, out: t.TextIO) -> int:
    """Writes the users as CSV as they come: no list of them in memory."""
    writer = csv.writer(out)
    count = 0
    db = await project.sql.databases.default
    query = Sql("SELECT name, age FROM users ORDER BY name")
    async with db.transaction() as tx, tx.fetch_all(query) as rows:
        async for name, age in rows:
            writer.writerow((name, age))
            count += 1
    return count
```

A backend, in its addon or in the contrib of the core:

```python
class MysqlDatabase(BaseSqlDatabase[aiomysql.Connection]):
    # the pool is the base's: _get_pool_size, _connect, _close,
    # _is_reusable; the statements: _escape_literal, _get_placeholder,
    # _begin, _commit, _rollback, _execute, _translate_error; _fetch_all,
    # an async generator of all the rows, a batch at a time, closed by
    # aclose(); _fetch_one, the first row read the cheapest way
    ...


class MysqlConfigs(SqlConfigs): ...    # MYSQL_DEFAULT_*
class MysqlSettingsUnit(SqlSettingsUnit): ...
class MysqlSqlDatabasesUnit(SqlDatabasesUnit):
    default = Slot(DefaultMysqlDatabase)   # reads MYSQL_DEFAULT_*
class MysqlSqlUnit(SqlUnit): ...
class MysqlProject(SqlProject): ...    # settings and sql bound
```

The layout:

- `ingot_sql/settings.py` and `ingot_sql/logging.py`, modules, not
  packages: `SqlConfigs` and `SqlSettingsUnit`, `SqlLoggingUnit`.
- `ingot_sql/sql/__init__.py`, `SqlUnit`; `sql/data.py`, `Sql`, `Statement`;
  `sql/errors.py`, `SqlError`, `SqlStatementError`, `SqlDatabaseError`,
  `SqlIntegrityError`, `SqlTransientError`, created by `for_statement()`
  and `for_code()`; `sql/databases/`, `SqlDatabasesUnit`, `base.py`
  `BaseSqlDatabase`, its hooks abstract, `runners.py` `BaseSqlRunner`, the
  base the connection of story 15 will share, and `SqlTransaction`.
- `ingot_sql/contrib/aiosqlite/`, `SqliteDatabase`, `DefaultSqliteDatabase`,
  `SqliteConfigs`, `SqliteSettingsUnit`, `SqliteSqlDatabasesUnit`,
  `SqliteSqlUnit`, `SqliteProject`; aiosqlite imported at the top, the
  extra `aiosqlite`: whoever imports its configs runs it anyway. Each
  connection set up by the hook `_prepare_connection()`, the foreign keys
  on.
- `ingot_sql/testing/contracts/`, `SqlDatabaseContract`: its hooks
  `create_project()` and `hold_lock()`, a lock of its table held from
  outside; a test case gives the project by a `ProjectFixture` of
  `ingots.testing`, which shuts it down.
- A backend addon mirrors the place it fills: `ingot_mysql/sql/databases/`.

Checked by mypy: a statement is a `Sql`, `transaction()` final and an async
context, the connection typed by the backend, the types of the hooks. At
the creation of the project: the slots. At run time: the placeholders, the
size of a pool in memory, a statement while rows are read,
the translation of the errors.

## Threats

| Category | Threat | Answer |
|---|---|---|
| Spoofing | — | The credentials of a server are the backend's configs; the core holds none. |
| Tampering | SQL injected by a value of a request. | Values bound by the driver, never put into the text; the text a `LiteralString`; table and column names from code (from the classes, with the tables of sql-layer). |
| Repudiation | — | The activity log of an addon is its own, in its transaction (ADR 0015); the database gives the transaction. |
| Information disclosure | A value, a password or a code, in a log or an error. | `repr(Sql)` and the errors tell the text, not the values; the text of the driver, which may hold a value, only in the cause, shown by a traceback: a policy logging an error without it (as the error policies of ingot-grpcio) hides it; the logger tells the statements at DEBUG without values; the passwords of a server `SecureStrConfig`. |
| Denial of service | A transaction never ending holds a connection; a pool exhausted; a lock of SQLite held. | A connection given back by the block; the timeout of a lock (`SQLITE_DEFAULT_TIMEOUT`); a timeout of the acquisition, later, story 11. |
| Elevation of privilege | — | The database runs no operation and grants nothing; the user of the server is the operator's. |

## Pre-mortem

- The generic part is too thin to matter, everyone takes `tx.connection`:
  the tables and the typical queries (sql-layer) come next on the same
  `compile` and transaction; the generic part grows by what the
  consumers ask, not by guess.
- A backend's driver has no transaction of its own (asyncpg's
  `transaction()`) or commits implicitly (a DDL in MySQL): the hooks
  `_begin`, `_commit`, `_rollback` are the backend's; the contract tells
  what must hold.
- Cancellation leaves a statement running in the thread of aiosqlite and a
  lock held: the backend interrupts before the rollback; the contract
  cancels in the middle.
- A backend translates by the text of a message, which changes with a
  version or a locale: the rule says by the code; the contract checks the
  codes on the version CI runs.
- Rows as tuples are too poor: they are until the tables of sql-layer map
  them to records; a dict would be a second shape to drop then.

## Alternatives

- A second package `ingot_sqlite` in the same distribution: tried in 2025,
  it repeated the project, the settings and the logging. A contrib of the
  core under an extra, as ingot-mail's.
- `sql.clients`, as `redis.clients` and `mongodb.clients`: there the
  component is the client of a library, to a server of many databases;
  here it is a database, the one a connection of SQL is made to, its pool
  and its transactions, as Django names it, `DATABASES` (the user,
  2026-12-05). The pattern `<domain>.<kind>.default` is kept.
- Each backend its own tree, `project.mysql.clients.default`, as redis and
  pymongo: an addon on SQL could not ask for "a database", and two of two
  backends would live in two branches. Redis and MongoDB have each its own
  abstraction; SQL has a common one.
- A registry of connections by name, filled from the configs: a slot is
  typed, checked at the creation of the project, overridden by a subclass.
- `SQLITE_DEFAULT_*` in the core `SqlConfigs`, as ingot-mail keeps
  `MAIL_SMTP_*`: ingot-mail has one backend of a server, ingot-sql
  several, the others in addons of their own with their configs; an
  application on MySQL would list the configs of SQLite, set to nothing.
- A DSN in one config, `SQL_DEFAULT_URL`: the ecosystem configures by
  fields, `REDIS_DEFAULT_HOST`; a field is typed and listed by `settings
  list`.
- SQLAlchemy Core for the plumbing: its own pool, its own dialects, its own
  API to look up; the layer stays thin on the drivers.
- The whole hierarchy of DB-API (`DataError`, `InternalError`,
  `NotSupportedError`, ...): no caller decides differently by them; three
  answers, a constraint, a retry, a bug, make three classes.
- Translating in each hook of a backend: one backend forgets one; the
  base translates around every call, once.
- asyncpg for PostgreSQL: tried (see the trial), it passed the contract,
  but it is not of DB-API, needs third-party stubs, and is not the
  standard; psycopg 3 is, decision 6.
- Our own async SQLite over `asyncio.to_thread`: the same thread a
  connection and queue as aiosqlite, without its years of use (looked at
  2026-12-05: 700 lines, no dependencies, its faults answered in the
  backend).

## Decisions

1. aiosqlite an extra, `aiosqlite`, not a dependency of the core: an
   application on MySQL installs nothing of SQLite, and is not tempted to
   test on it; the core, its contract and an addon on `BaseSqlDatabase`
   take the extra in their dev group (the user, 2026-12-05).
2. The driver of ingot-mysql is the official one, mysql-connector-python
   and its `mysql.connector.aio`, kept by the developers of MySQL; not
   aiomysql nor asyncmy (the user, 2026-12-05).
3. `fetch_all` streams the rows, a block around them, and no list of all:
   an application processes the rows as they come, holding none but a
   batch, and makes a list or an aggregate itself where it needs one (the
   user, 2026-12-05). Its name stays `fetch_all`, the pair of `fetch_one`:
   all the rows of the query, not a list of them; one who expects a list,
   `await tx.fetch_all(sql)`, is refused by the types.
4. A connection out of a transaction, `db.connection()`, comes later with
   its first consumer, story 15; slice 2 builds the transaction on a base
   the connection will share, so that the two never part (the user,
   2026-12-05).
5. The addons of the backends are `ingot-mysql` and `ingot-postgresql`,
   named after the service; not `ingot-psql`, the name of a client of the
   command line (the user, 2026-12-05). The names hold releases of the
   previous implementation, and a version is published once: `ingot-mysql`
   starts at 0.5.0 (0.4.0 on TestPyPI, 0.1.0 on PyPI); `ingot-postgresql`
   is free, 0.1.0; `ingot-psql` and `ingot-sqlite` (0.3.0 on TestPyPI,
   0.1.0 on PyPI) are left as they are.
6. The driver of ingot-postgresql is psycopg 3, the standard one of
   PostgreSQL in Python, typed, of the shape of DB-API as the other two;
   asyncpg, faster, of its own API and untyped, may come one day as a
   contrib of ingot-postgresql under its extra (the user, 2026-12-05).
7. `Sql` is generic over the type of a row, `Sql[RowType = tuple[Any,
   ...]]`: `fetch_one` gives `RowType | None`, `fetch_all` rows of
   `RowType`, `execute` takes any. A promise of the author of the query,
   cast once where the rows of the driver come in, never checked at run
   time: the driver gives the types it gives, a `Decimal` for a `SUM` of
   MySQL, and the tests against the server tell a promise broken (the
   user, 2026-12-05: "I did this trick, it works").

## Trial of the backends

Before the release of slice 2, backends of MySQL (mysql-connector-python),
PostgreSQL on psycopg 3 and on asyncpg ran the contract against servers in
Docker, in the scratch `designs/sql-backends/` of the meta repository, on the
code of slice 2 (2026-12-05). The base held for all three, a driver of
DB-API and one that is not; what came out:

- A literal `%` of the text: psycopg reads every `%` of a statement, values
  or not; mysql-connector replaces every `%s` of it by a regular expression,
  a quoted one too, with no escape. The hook `_escape_literal(text)` of the
  base: psycopg doubles `%`, MySQL refuses a `%s` of the text as
  `SqlStatementError`; the contract checks a `%` of the text.
- A cancelled statement: SQLite interrupts it (`interrupt()`); asyncpg and
  psycopg cancel it on the server, the connection usable; mysql-connector
  leaves the connection in the middle of a reply, so the backend marks it
  broken, skips its rollback and replaces it in `_acquire`, the server
  rolling the transaction back on the disconnection. `_acquire` as a
  context that sees the end of its block was enough.
- The wait for a lock is a config of each backend, `<DB>_DEFAULT_LOCK_TIMEOUT`,
  its own unit: the busy timeout of SQLite, `innodb_lock_wait_timeout` and
  `lock_wait_timeout` of MySQL in whole seconds, `lock_timeout` of
  PostgreSQL; past it, `SqlTransientError` on all.
- The pool, a queue of connections opened at the start, given back,
  replaced when broken, closed at the shutdown, was written three times
  alike: lifted into the base before the release (the user, 2026-12-05),
  a backend left with `_get_pool_size`, `_connect`, `_close` and
  `_is_reusable`; each trial lost its own, about 40 lines.
- asyncpg is untyped, `asyncpg-stubs` from a third party types it; psycopg
  ships its types.
- On the servers of the addons (2026-12-05): mysql.connector.aio lets a
  refused connection out as `OSError`, not as its own error, and gives an
  error with no number `errno = -1`; both translated, the first transient.
  libpq fails a connection, refused, lost or its password wrong, with no
  SQLSTATE: told apart by the text alone, so all are `SqlTransientError` in
  ingot-postgresql; MySQL tells a password refused by 1045, a
  `SqlDatabaseError`.


## Slices

1. ingot-sql onto the current ingots, back in `repos.txt` and the catalogue.
2. The core and SQLite: `SqlUnit`, `BaseSqlDatabase`, `Sql`, the
   transaction, the errors, the contract, `contrib/aiosqlite`; its README the
   first consumer. A release.
3. ingot-mysql: a new repository, its backend on mysql-connector-python
   against a server of MySQL in CI, the contract its first consumer.
4. ingot-postgresql: a new repository, its backend on psycopg 3 against a
   server in CI, `fetch_all` by a named cursor of the server.
5. The tables and the typical queries of sql-layer, on `compile` and the
   transaction.
