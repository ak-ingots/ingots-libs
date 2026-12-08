"""
The backends as they plug into the core: SQLite, run here on ``sqlite3``,
MySQL and PostgreSQL, building their statements with no server.
"""

import sqlite3
import typing as t

from ingots_stub import Slot
from sql_stub import (
    BaseSqlDatabase,
    Column,
    Sql,
    SqlCreateTableBuilder,
    SqlDatabasesUnit,
    SqlInsertBuilder,
    SqlName,
    SqlProject,
    SqlQueriesUnit,
    SqlTemplateBuilder,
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


# SQLite: the defaults of the core are its dialect. A slot takes a class,
# ``SqlInsertBuilder[Sqlite]`` is none, though mypy lets it by: a class a
# builder, empty where the dialect is the default
class SqliteSqlTemplateBuilder(SqlTemplateBuilder[Sqlite]):
    pass


class SqliteSqlInsertBuilder(SqlInsertBuilder[Sqlite]):
    pass


class SqliteSqlUpsertBuilder(SqlUpsertBuilder[Sqlite]):
    pass


class SqliteSqlCreateTableBuilder(SqlCreateTableBuilder[Sqlite]):
    pass


class SqliteSqlQueriesUnit(SqlQueriesUnit[Sqlite]):
    sql = Slot(SqliteSqlTemplateBuilder)
    dml_insert = Slot(SqliteSqlInsertBuilder)
    dml_upsert = Slot(SqliteSqlUpsertBuilder)
    ddl_create_table = Slot(SqliteSqlCreateTableBuilder)


class SqliteDatabase(BaseSqlDatabase[sqlite3.Connection, Sqlite]):
    queries = Slot(SqliteSqlQueriesUnit)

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


# MySQL: its placeholder, quotes and upsert
class MysqlSqlTemplateBuilder(SqlTemplateBuilder[Mysql]):
    @t.override
    def _get_placeholder(self, number: int) -> str:
        return "%s"

    @t.override
    def _quote_name(self, name: str) -> str:
        return "`" + name.replace("`", "``") + "`"


class MysqlSqlUpsertBuilder(SqlUpsertBuilder[Mysql]):
    @t.override
    def _compose(
        self,
        table: type[Table],
        value: tuple[t.Any, ...],
        keys: list[Column],
        others: list[Column],
    ) -> Sql[t.Any]:
        return Sql(
            "INSERT INTO {} ({}) VALUES ({}) AS new ON DUPLICATE KEY UPDATE {}",
            SqlName(table.NAME),
            Sql.join(Sql("{}", SqlName(c.name)) for c in table.columns),
            Sql.join(Sql("{}", item) for item in value),
            Sql.join(
                Sql("{} = new.{}", SqlName(c.name), SqlName(c.name)) for c in others
            ),
        )


class MysqlSqlCreateTableBuilder(SqlCreateTableBuilder[Mysql]):
    @t.override
    def _get_type(self, column: Column) -> Sql[t.Any]:
        # a key of TEXT is refused: a length is needed
        if column.is_key and column.type is str:
            return Sql("VARCHAR(255)")
        return super()._get_type(column)


class MysqlSqlInsertBuilder(SqlInsertBuilder[Mysql]):
    pass


class MysqlSqlQueriesUnit(SqlQueriesUnit[Mysql]):
    sql = Slot(MysqlSqlTemplateBuilder)
    dml_insert = Slot(MysqlSqlInsertBuilder)
    dml_upsert = Slot(MysqlSqlUpsertBuilder)
    ddl_create_table = Slot(MysqlSqlCreateTableBuilder)


class MysqlDatabase(BaseSqlDatabase[object, Mysql]):
    queries = Slot(MysqlSqlQueriesUnit)


# PostgreSQL on psycopg: its placeholder, and every % of the text doubled
class PostgresqlSqlTemplateBuilder(SqlTemplateBuilder[Postgresql]):
    @t.override
    def _get_placeholder(self, number: int) -> str:
        return "%s"

    @t.override
    def _escape_literal(self, text: str) -> str:
        return text.replace("%", "%%")


class PostgresqlSqlInsertBuilder(SqlInsertBuilder[Postgresql]):
    pass


class PostgresqlSqlUpsertBuilder(SqlUpsertBuilder[Postgresql]):
    pass


class PostgresqlSqlCreateTableBuilder(SqlCreateTableBuilder[Postgresql]):
    pass


class PostgresqlSqlQueriesUnit(SqlQueriesUnit[Postgresql]):
    sql = Slot(PostgresqlSqlTemplateBuilder)
    dml_insert = Slot(PostgresqlSqlInsertBuilder)
    dml_upsert = Slot(PostgresqlSqlUpsertBuilder)
    ddl_create_table = Slot(PostgresqlSqlCreateTableBuilder)


class PostgresqlDatabase(BaseSqlDatabase[object, Postgresql]):
    queries = Slot(PostgresqlSqlQueriesUnit)
