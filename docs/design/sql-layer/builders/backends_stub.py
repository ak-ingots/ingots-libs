"""
The backends as they plug into the core: SQLite, run here on ``sqlite3``,
MySQL and PostgreSQL, building their statements with no server.
"""

import sqlite3
import typing as t

from ingots_stub import Slot
from sql_stub import (
    BaseSqlDatabase,
    BaseSqlQueriesUnit,
    BaseSqlTemplate,
    Column,
    SqlCreateTableBuilder,
    SqlDatabasesUnit,
    SqlInsertBuilder,
    SqlName,
    SqlProject,
    SqlStatementError,
    SqlUnit,
    SqlUpsertBuilder,
    Statement,
    Table,
)


# the markers of the dialects, for mypy alone
class Sqlite:
    pass


class Mysql:
    pass


class Mariadb(Mysql):
    """Reads what MySQL does: its statements go to MariaDB, not back."""


class Postgresql:
    pass


type SqliteStatement[RowType = tuple[t.Any, ...]] = Statement[Sqlite, RowType]
type MysqlStatement[RowType = tuple[t.Any, ...]] = Statement[Mysql, RowType]
type PostgresqlStatement[RowType = tuple[t.Any, ...]] = Statement[Postgresql, RowType]


# SQLite. A slot takes a class, ``SqlInsertBuilder[Sqlite]`` is none, though
# mypy lets it by: a class a builder, empty where the default does
class SqliteTemplate[RowType = tuple[t.Any, ...]](BaseSqlTemplate[Sqlite, RowType]):
    # SQLite reads ``?``, ``:a``, ``@a``, ``#a`` as placeholders of its own
    FORBIDDEN = (*BaseSqlTemplate.FORBIDDEN, "[", "?", ":", "@", "#")

    @t.override
    def _get_placeholder(self) -> str:
        return "?"

    @t.override
    def _quote_name(self, name: str) -> str:
        return '"' + name.replace('"', '""') + '"'


class SqliteInsertBuilder(SqlInsertBuilder[Sqlite]):
    pass


class SqliteUpsertBuilder(SqlUpsertBuilder[Sqlite]):
    @t.override
    def build(self, table: type[Table], value: tuple[t.Any, ...]) -> Statement[Sqlite]:
        keys, others = self._split(table, value)
        columns = ", ".join(["{}"] * len(value))
        conflict = ", ".join(["{}"] * len(keys))
        updates = ", ".join(["{} = excluded.{}"] * len(others))
        template = self._template(
            f"INSERT INTO {{}} ({columns}) VALUES ({columns})"
            f" ON CONFLICT ({conflict}) DO UPDATE SET {updates}"
        )
        return template.build(
            SqlName(table.NAME),
            *(SqlName(c.name) for c in table.columns),
            *value,
            *(SqlName(c.name) for c in keys),
            *(SqlName(c.name) for c in others for _ in range(2)),
        )


class SqliteCreateTableBuilder(SqlCreateTableBuilder[Sqlite]):
    pass


class SqliteQueriesUnit(BaseSqlQueriesUnit[Sqlite]):
    dml_insert = Slot(SqliteInsertBuilder)
    dml_upsert = Slot(SqliteUpsertBuilder)
    ddl_create_table = Slot(SqliteCreateTableBuilder)

    @t.override
    def create_template(self, text: t.LiteralString) -> SqliteTemplate[t.Any]:
        return SqliteTemplate(text)


class SqliteDatabase(BaseSqlDatabase[sqlite3.Connection, Sqlite]):
    queries = Slot(SqliteQueriesUnit)

    _connection: sqlite3.Connection

    @t.override
    async def _configure(self) -> None:
        self._connection = sqlite3.connect(":memory:", isolation_level=None)

    @t.override
    async def _shut_down(self) -> None:
        self._connection.close()

    @t.override
    async def _begin(self) -> sqlite3.Connection:
        self._connection.execute("BEGIN")
        return self._connection

    @t.override
    async def _end(self, connection: sqlite3.Connection, *, commit: bool) -> None:
        connection.execute("COMMIT" if commit else "ROLLBACK")

    @t.override
    async def _execute(
        self, connection: sqlite3.Connection, statement: Statement[Sqlite, t.Any]
    ) -> int:
        return connection.execute(statement.text, statement.values).rowcount

    @t.override
    async def _fetch_one(
        self, connection: sqlite3.Connection, statement: Statement[Sqlite, t.Any]
    ) -> tuple[t.Any, ...] | None:
        row = connection.execute(statement.text, statement.values).fetchone()
        return None if row is None else tuple(row)


class SqliteSqlDatabasesUnit(SqlDatabasesUnit):
    default = Slot(SqliteDatabase)


class SqliteSqlUnit(SqlUnit):
    databases = Slot(SqliteSqlDatabasesUnit)


class SqliteProject(SqlProject):
    sql = Slot(SqliteSqlUnit)


# MySQL: its placeholder, quotes, upsert and the type of a key
class MysqlTemplate[RowType = tuple[t.Any, ...]](BaseSqlTemplate[Mysql, RowType]):
    # ``#`` starts a comment; ``%s`` is the placeholder of the driver
    FORBIDDEN = (*BaseSqlTemplate.FORBIDDEN, "#", "%")

    @t.override
    def _get_placeholder(self) -> str:
        return "%s"

    @t.override
    def _quote_name(self, name: str) -> str:
        # mysql-connector replaces every %s by a value and unescapes no %%
        if "%s" in name:
            raise SqlStatementError("a placeholder of the driver in a name")
        return "`" + name.replace("`", "``") + "`"


class MysqlInsertBuilder(SqlInsertBuilder[Mysql]):
    pass


class MysqlUpsertBuilder(SqlUpsertBuilder[Mysql]):
    @t.override
    def build(self, table: type[Table], value: tuple[t.Any, ...]) -> Statement[Mysql]:
        _, others = self._split(table, value)
        columns = ", ".join(["{}"] * len(value))
        updates = ", ".join(["{} = new.{}"] * len(others))
        template = self._template(
            f"INSERT INTO {{}} ({columns}) VALUES ({columns}) AS new"
            f" ON DUPLICATE KEY UPDATE {updates}"
        )
        return template.build(
            SqlName(table.NAME),
            *(SqlName(c.name) for c in table.columns),
            *value,
            *(SqlName(c.name) for c in others for _ in range(2)),
        )


class MysqlCreateTableBuilder(SqlCreateTableBuilder[Mysql]):
    @t.override
    def _get_type(self, column: Column) -> str:
        # a key of TEXT is refused: a length is needed
        if column.is_key and column.type is str:
            return "VARCHAR(255)"
        return super()._get_type(column)


class MysqlQueriesUnit(BaseSqlQueriesUnit[Mysql]):
    dml_insert = Slot(MysqlInsertBuilder)
    dml_upsert = Slot(MysqlUpsertBuilder)
    ddl_create_table = Slot(MysqlCreateTableBuilder)

    @t.override
    def create_template(self, text: t.LiteralString) -> MysqlTemplate[t.Any]:
        return MysqlTemplate(text)


class MysqlDatabase(BaseSqlDatabase[object, Mysql]):
    queries = Slot(MysqlQueriesUnit)


# PostgreSQL on psycopg
class PostgresqlTemplate[RowType = tuple[t.Any, ...]](
    BaseSqlTemplate[Postgresql, RowType]
):
    # psycopg reads every ``%``
    FORBIDDEN = (*BaseSqlTemplate.FORBIDDEN, "%")

    @t.override
    def _get_placeholder(self) -> str:
        return "%s"

    @t.override
    def _quote_name(self, name: str) -> str:
        return '"' + name.replace('"', '""').replace("%", "%%") + '"'


class PostgresqlInsertBuilder(SqlInsertBuilder[Postgresql]):
    pass


class PostgresqlUpsertBuilder(SqlUpsertBuilder[Postgresql]):
    # as SQLite today, written apart: each dialect moves on its own
    @t.override
    def build(
        self, table: type[Table], value: tuple[t.Any, ...]
    ) -> Statement[Postgresql]:
        keys, others = self._split(table, value)
        columns = ", ".join(["{}"] * len(value))
        conflict = ", ".join(["{}"] * len(keys))
        updates = ", ".join(["{} = excluded.{}"] * len(others))
        template = self._template(
            f"INSERT INTO {{}} ({columns}) VALUES ({columns})"
            f" ON CONFLICT ({conflict}) DO UPDATE SET {updates}"
        )
        return template.build(
            SqlName(table.NAME),
            *(SqlName(c.name) for c in table.columns),
            *value,
            *(SqlName(c.name) for c in keys),
            *(SqlName(c.name) for c in others for _ in range(2)),
        )


class PostgresqlCreateTableBuilder(SqlCreateTableBuilder[Postgresql]):
    pass


class PostgresqlQueriesUnit(BaseSqlQueriesUnit[Postgresql]):
    dml_insert = Slot(PostgresqlInsertBuilder)
    dml_upsert = Slot(PostgresqlUpsertBuilder)
    ddl_create_table = Slot(PostgresqlCreateTableBuilder)

    @t.override
    def create_template(self, text: t.LiteralString) -> PostgresqlTemplate[t.Any]:
        return PostgresqlTemplate(text)


class PostgresqlDatabase(BaseSqlDatabase[object, Postgresql]):
    queries = Slot(PostgresqlQueriesUnit)
