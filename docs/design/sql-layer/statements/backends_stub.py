"""
The backends as they plug into the core: SQLite, run here on ``sqlite3``,
MySQL and PostgreSQL, preparing their statements with no server.
"""

import itertools
import sqlite3
import typing as t
from collections.abc import Iterator

from ingots_stub import Slot
from sql_stub import (
    BaseSqlDatabase,
    BaseSqlQueriesUnit,
    BoundStatement,
    SqlDatabasesUnit,
    SqlProject,
    SqlUnit,
    Statement,
)


# the markers of the dialects, for mypy alone
class Sqlite:
    pass


class Mysql:
    pass


class Mariadb(Mysql):
    """A dialect of MySQL: a database of MySQL takes its statements, not back."""


class Postgresql:
    pass


type SqliteStatement[*ValuesType] = Statement[Sqlite, *ValuesType]
type MysqlStatement[*ValuesType] = Statement[Mysql, *ValuesType]
type PostgresqlStatement[*ValuesType] = Statement[Postgresql, *ValuesType]


class SqliteQueriesUnit(BaseSqlQueriesUnit[Sqlite]):
    @t.override
    def _generate_placeholders(self) -> Iterator[str]:
        return itertools.repeat("?")

    @t.override
    def _quote_name(self, name: str) -> str:
        return '"' + name.replace('"', '""') + '"'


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
        self, connection: sqlite3.Connection, statement: BoundStatement[Sqlite]
    ) -> int:
        return connection.execute(statement.text, statement.values).rowcount

    @t.override
    async def _fetch_one(
        self, connection: sqlite3.Connection, statement: BoundStatement[Sqlite]
    ) -> tuple[t.Any, ...] | None:
        row = connection.execute(statement.text, statement.values).fetchone()
        return None if row is None else tuple(row)


class SqliteSqlDatabasesUnit(SqlDatabasesUnit):
    default = Slot(SqliteDatabase)


class SqliteSqlUnit(SqlUnit):
    databases = Slot(SqliteSqlDatabasesUnit)


class SqliteProject(SqlProject):
    sql = Slot(SqliteSqlUnit)


class MysqlQueriesUnit(BaseSqlQueriesUnit[Mysql]):
    # mysql-connector replaces every %s by a value and unescapes no %%
    FORBIDDEN_IN_NAMES = (*BaseSqlQueriesUnit.FORBIDDEN_IN_NAMES, "%s")

    @t.override
    def _generate_placeholders(self) -> Iterator[str]:
        return itertools.repeat("%s")

    @t.override
    def _quote_name(self, name: str) -> str:
        return "`" + name.replace("`", "``") + "`"


class MysqlDatabase(BaseSqlDatabase[object, Mysql]):
    queries = Slot(MysqlQueriesUnit)


class PostgresqlQueriesUnit(BaseSqlQueriesUnit[Postgresql]):
    @t.override
    def _generate_placeholders(self) -> Iterator[str]:
        return itertools.repeat("%s")

    @t.override
    def _quote_name(self, name: str) -> str:
        # psycopg reads every % of the text
        return '"' + name.replace('"', '""').replace("%", "%%") + '"'


class PostgresqlDatabase(BaseSqlDatabase[object, Postgresql]):
    queries = Slot(PostgresqlQueriesUnit)


# a driver that numbers its placeholders, as asyncpg
class Numbered(Postgresql):
    pass


class NumberedQueriesUnit(BaseSqlQueriesUnit[Numbered]):
    @t.override
    def _generate_placeholders(self) -> Iterator[str]:
        return (f"${number}" for number in itertools.count(1))

    @t.override
    def _quote_name(self, name: str) -> str:
        return '"' + name.replace('"', '""') + '"'


class NumberedDatabase(BaseSqlDatabase[object, Numbered]):
    queries = Slot(NumberedQueriesUnit)
