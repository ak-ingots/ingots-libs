"""The lines mypy refuses: what a consumer cannot get wrong."""

import contextlib
import sqlite3
import typing as t
from collections.abc import AsyncIterator

from app import AppProject
from contrib_stub import SqliteDatabase
from sql_stub import Sql, SqlProject, SqlTransaction


async def use(project: SqlProject, app: AppProject) -> None:
    db = await project.sql.databases.default
    async with db.transaction() as tx:
        await tx.execute("DELETE FROM users")  # error: a statement is Sql
        tx.execute(Sql("DELETE FROM users"))  # error: not awaited
        query = Sql("SELECT name FROM users")
        async for row in tx.fetch_all(query):  # error: a block first
            pass
    await db.transaction()  # error: a context, not awaited
    async with db.transaction() as tx4:
        first = await tx4.fetch_one(Sql[tuple[str, int]]("SELECT name, age FROM users"))
        if first is not None:
            first[1].upper()  # error: the age an int
    sqlite = await app.sql.databases.default
    async with sqlite.transaction() as tx3:
        tx3.connection.copy_records_to_table()  # error: not of sqlite3


class Database(SqliteDatabase):
    @contextlib.asynccontextmanager  # error: transaction is final
    async def transaction(
        self,
    ) -> AsyncIterator[SqlTransaction[sqlite3.Connection]]:
        yield SqlTransaction(self, sqlite3.connect(":memory:"))

    @t.override
    def _get_pool_size(self) -> str:  # error: a size an int
        return "4"
