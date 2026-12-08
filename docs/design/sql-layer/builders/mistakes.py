"""The lines mypy refuses: a statement of one dialect run by another."""

import typing as t

from app import ShopProject
from backends_stub import (
    Mariadb,
    MysqlStatement,
    PostgresqlStatement,
    SqliteStatement,
)
from sql_stub import BaseSqlDatabase, Sql, Statement


async def use(
    shop: ShopProject,
    mariadb: Statement[Mariadb],
    named: MysqlStatement,
    sqlite: SqliteStatement,
    postgresql: PostgresqlStatement[tuple[str, int]],
) -> None:
    default = shop.sql.databases.default
    analytics = shop.sql.databases.analytics
    async with default.transaction() as tx:
        await tx.execute(named)
        await tx.execute(mariadb)  # a dialect of MySQL
        await tx.execute(sqlite)  # error: of SQLite
        await tx.execute(postgresql)  # error: of PostgreSQL
        await tx.execute(Sql("DELETE FROM users"))  # error: not built
        await tx.execute("DELETE FROM users")  # error: not built
        report = analytics.queries.sql.build(Sql("SELECT 1"))
        await tx.execute(report)  # error: built for the other database
    async with analytics.transaction() as tx2:
        row = await tx2.fetch_one(postgresql)
        if row is not None:
            row[1].upper()  # error: the age an int


async def crossed[A, B](
    a: BaseSqlDatabase[t.Any, A], b: BaseSqlDatabase[t.Any, B]
) -> None:
    statement = a.queries.sql.build(Sql("SELECT 1"))
    async with b.transaction() as tx:
        await tx.execute(statement)  # error: of the dialect of a
