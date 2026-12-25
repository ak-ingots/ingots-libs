"""
The lines mypy refuses: a statement of one dialect run by another, one not
bound, values that are not those of the statement.
"""

import typing as t

from app import AGE_BY_NAME, ShopProject
from backends_stub import (
    Mariadb,
    Mysql,
    MysqlStatement,
    Postgresql,
    SqliteStatement,
)
from sql_stub import BaseSqlDatabase, BoundStatement, Statement


async def use(
    shop: ShopProject,
    named: MysqlStatement[str, int],
    mariadb: BoundStatement[Mariadb],
    postgresql: BoundStatement[Postgresql],
) -> None:
    async with shop.sql.databases.default.transaction() as tx:
        await tx.execute(named.bind("bee", 30))
        await tx.execute(mariadb)  # a dialect of MySQL
        await tx.execute(postgresql)  # error: of PostgreSQL
        await tx.execute(AGE_BY_NAME.bind("bee"))  # error: of SQLite
        await tx.execute(named)  # error: not bound
        await tx.execute("DELETE FROM users")  # error: no statement
        row = await tx.fetch_one(named.bind("bee", 30))
        t.assert_type(row, tuple[t.Any, ...] | None)


def bind(named: MysqlStatement[str, int]) -> None:
    named.bind(30, 30)  # error: a number for a str
    named.bind("bee", None)  # error: none for an int
    named.bind("bee")  # error: a value missing
    named.bind("bee", 30, 1)  # error: one too many


def declare() -> None:
    of_mysql: MysqlStatement[str] = Statement[Mysql, str]("SELECT %s")
    crossed: SqliteStatement[str] = of_mysql  # error: of MySQL
    other: MysqlStatement[int] = of_mysql  # error: other values
    # not told: two placeholders for one value, the text of another dialect
    Statement[Mysql, str]("SELECT ?, ?")


async def crossed[A, B](
    a: BaseSqlDatabase[t.Any, A], b: BaseSqlDatabase[t.Any, B]
) -> None:
    marks = a.queries.generate_placeholders()
    statement: Statement[A, str] = Statement(f"SELECT {next(marks)}")
    async with b.transaction() as tx:
        await tx.execute(statement.bind("a"))  # error: of the dialect of a
