"""
The backend of SQLite in the contrib of the core, ``ingot_sql.contrib.aiosqlite``
under the extra ``aiosqlite``: what it plugs into the core is all it adds.
Here on the stdlib sqlite3 run in the loop, where the addon runs aiosqlite.
"""

import asyncio
import contextlib
import sqlite3
import typing as t
from collections.abc import AsyncGenerator, AsyncIterator

from ingots_stub import Slot
from sql_stub import (
    BaseSqlDatabase,
    SqlConfigs,
    SqlDatabaseError,
    SqlDatabasesUnit,
    SqlError,
    SqlIntegrityError,
    SqlProject,
    SqlSettingsUnit,
    SqlTransientError,
    SqlUnit,
    Statement,
)


class SqliteDatabase(BaseSqlDatabase[sqlite3.Connection]):
    """SQLite: a pool of connections, each with its thread in the addon."""

    ROWS_A_BATCH: t.ClassVar[int] = 100

    _pool: asyncio.Queue[sqlite3.Connection]
    _all: list[sqlite3.Connection]

    async def _configure(self) -> None:
        path, size = self._get_path(), self._get_pool_size()
        if path == ":memory:" and size != 1:
            raise SqlError("a database in memory is one connection")
        self._pool, self._all = asyncio.Queue(), []
        for _ in range(size):
            connection = sqlite3.connect(
                path, timeout=self._get_timeout(), isolation_level=None
            )
            connection.execute("PRAGMA foreign_keys = ON")
            self._all.append(connection)
            self._pool.put_nowait(connection)

    async def _shut_down(self) -> None:
        for connection in self._all:
            connection.close()

    def _get_path(self) -> str:
        raise NotImplementedError

    def _get_timeout(self) -> float:
        raise NotImplementedError

    def _get_pool_size(self) -> int:
        raise NotImplementedError

    def _get_placeholder(self, number: int) -> str:
        return "?"

    def _translate_error(self, error: Exception) -> SqlDatabaseError:
        if not isinstance(error, sqlite3.Error):
            return SqlDatabaseError.build("an error of the driver", "")
        code = error.sqlite_errorname
        if isinstance(error, sqlite3.IntegrityError):
            return SqlIntegrityError.build("a constraint refused the change", code)
        if code.startswith(("SQLITE_BUSY", "SQLITE_LOCKED")):
            return SqlTransientError.build("the database is locked", code)
        return SqlDatabaseError.build("the database refused the statement", code)

    @contextlib.asynccontextmanager
    async def _acquire(self) -> AsyncIterator[sqlite3.Connection]:
        connection = await self._pool.get()
        try:
            yield connection
        finally:
            self._pool.put_nowait(connection)

    async def _begin(self, connection: sqlite3.Connection) -> None:
        connection.execute("BEGIN")

    async def _commit(self, connection: sqlite3.Connection) -> None:
        connection.execute("COMMIT")

    async def _rollback(self, connection: sqlite3.Connection) -> None:
        connection.execute("ROLLBACK")

    async def _execute(
        self, connection: sqlite3.Connection, statement: Statement
    ) -> int:
        return connection.execute(statement.text, statement.values).rowcount

    async def _fetch(
        self, connection: sqlite3.Connection, statement: Statement
    ) -> AsyncGenerator[tuple[t.Any, ...]]:
        cursor = connection.execute(statement.text, statement.values)
        try:
            while batch := cursor.fetchmany(self.ROWS_A_BATCH):
                for row in batch:
                    yield row
        finally:
            cursor.close()


class SqliteConfigs(SqlConfigs):
    SQLITE_DEFAULT_PATH: str = ":memory:"
    SQLITE_DEFAULT_TIMEOUT: float = 5.0  # seconds to wait for a lock
    SQLITE_DEFAULT_POOL_SIZE: int = 1


class SqliteSettingsUnit(SqlSettingsUnit):
    configs = Slot(SqliteConfigs)


class DefaultSqliteDatabase(SqliteDatabase):
    """The database of the configs ``SQLITE_DEFAULT_*``."""

    project: "SqliteProject"

    def _get_path(self) -> str:
        return self.project.settings.configs.SQLITE_DEFAULT_PATH

    def _get_timeout(self) -> float:
        return self.project.settings.configs.SQLITE_DEFAULT_TIMEOUT

    def _get_pool_size(self) -> int:
        return self.project.settings.configs.SQLITE_DEFAULT_POOL_SIZE


class SqliteSqlDatabasesUnit(SqlDatabasesUnit):
    default = Slot(DefaultSqliteDatabase)


class SqliteSqlUnit(SqlUnit):
    databases = Slot(SqliteSqlDatabasesUnit)


class SqliteProject(SqlProject):
    """What an application on SQLite inherits from: its configs and database bound."""

    settings = Slot(SqliteSettingsUnit)
    sql = Slot(SqliteSqlUnit)
