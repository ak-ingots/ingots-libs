"""
Runs the consumers: the application and the addon on SQLite, the statements
of the other dialects with no server. mypy refuses the lines of
``mistakes.py``.
"""

import asyncio
import sqlite3
import typing as t

from app import (
    AGE_BY_NAME,
    CREATE_USERS,
    ShopProject,
    UsersStorage,
    count_users,
)
from backends_stub import Sqlite, SqliteProject
from sql_stub import (
    BaseSqlDatabase,
    BoundStatement,
    SchemaName,
    SqlStatementError,
    Statement,
)


def refuses_name(db: BaseSqlDatabase[t.Any, t.Any], name: str) -> bool:
    refused = SchemaName(name)
    try:
        db.queries.quote_name(refused)
    except SqlStatementError as error:
        assert error.sql is refused
        return True
    return False


async def main() -> None:
    project = SqliteProject()
    db = await project.sql.databases.default
    users = UsersStorage(db)
    async with db.transaction() as tx:
        await tx.execute(CREATE_USERS.bind())
        # one statement, the values of each call
        await users.create(tx, "bee", 30)
        await users.create(tx, "bob", 12)
        assert await users.get_age(tx, "bee") == 30
        assert await users.get_age(tx, "nobody") is None
        assert await tx.fetch_one(AGE_BY_NAME.bind("bob")) == (12,)
        assert await tx.fetch_one(count_users(db)) == (2,)
        adults = count_users(db, min_age=18, names=("bee", "bob"))
        assert await tx.fetch_one(adults) == (1,)
        # a value is no SQL, whatever it holds
        assert await users.get_age(tx, "' OR 1=1 --") is None
        # the text and its values apart: the driver tells, not ``bind``
        broken = Statement[Sqlite, str]("SELECT ?, ?")
        try:
            await tx.fetch_one(broken.bind("one"))
        except sqlite3.ProgrammingError:
            pass
        else:
            raise AssertionError("one value for two placeholders")
    await project.shut_down()

    shop = ShopProject()
    mysql = shop.sql.databases.default
    postgresql = shop.sql.databases.analytics
    adults_mysql = count_users(mysql, min_age=18)
    assert adults_mysql.text == "SELECT count(*) FROM `users` WHERE `age` >= %s"
    assert adults_mysql.values == (18,)
    assert count_users(postgresql, names=("a", "b")).text == (
        'SELECT count(*) FROM "users" WHERE "name" IN (%s, %s)'
    )

    # a driver that numbers: each text from its first, whatever was made before
    numbered = shop.sql.databases.numbered
    for _ in range(2):
        assert count_users(numbered, min_age=18, names=("a", "b")).text == (
            'SELECT count(*) FROM "users" WHERE "age" >= $1 AND "name" IN ($2, $3)'
        )

    # a name goes into the text, quoted as the driver reads it
    assert db.queries.quote_name(SchemaName('a"b')) == '"a""b"'
    assert mysql.queries.quote_name(SchemaName("a`10%")) == "`a``10%`"
    assert postgresql.queries.quote_name(SchemaName("10%")) == '"10%%"'
    assert refuses_name(mysql, "a%s") and not refuses_name(postgresql, "a%s")
    assert all(refuses_name(each, "a\0") for each in (db, mysql, postgresql))

    # no value in a log, no ``__dict__`` on an object of each call
    bound = AGE_BY_NAME.bind("bee")
    assert isinstance(bound, BoundStatement)
    assert "bee" not in repr(bound) and AGE_BY_NAME.text in repr(bound)
    assert not hasattr(bound, "__dict__") and not hasattr(AGE_BY_NAME, "__dict__")
    print("ok")


asyncio.run(main())
