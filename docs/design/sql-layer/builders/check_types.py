"""
Runs the consumers: the addon on SQLite, the statements of each dialect with
no server. mypy refuses the lines of ``mistakes.py``.
"""

import asyncio
import typing as t

from app import ShopProject, Users, build_report, find_age, find_names, save_user
from backends_stub import (
    MysqlTemplate,
    PostgresqlTemplate,
    SqliteProject,
    SqliteTemplate,
)
from sql_stub import BaseSqlTemplate, SqlName, SqlStatementError


async def main() -> None:
    project = SqliteProject()
    db = await project.sql.databases.default
    async with db.transaction() as tx:
        await tx.execute(db.queries.ddl_create_table.build(Users))
        await tx.execute(db.queries.dml_insert.build(Users, [("bee", 30), ("bob", 12)]))
    await save_user(db, "bee", 31)  # the key there: updated
    await save_user(db, "ann", 40)
    assert await find_age(db, "bee") == 31
    assert await find_age(db, "ann") == 40
    assert await find_age(db, "nobody") is None
    for unfit in ([], [("short",)]):
        try:
            db.queries.dml_insert.build(Users, unfit)
        except SqlStatementError:
            pass
        else:
            raise AssertionError(unfit)
    queries = db.queries
    for name in ("a\0",):
        try:
            queries.create_template("SELECT {}").build(SqlName(name))
        except SqlStatementError:
            pass
        else:
            raise AssertionError(name)
    for params in ((), (1, 2)):
        try:
            queries.create_template("SELECT {}").build(*params)
        except SqlStatementError:
            pass
        else:
            raise AssertionError(params)
    await project.shut_down()

    shop = ShopProject()
    mysql = shop.sql.databases.default
    postgresql = shop.sql.databases.analytics
    assert build_report(shop).text == (
        "INSERT IGNORE INTO `users` (`name`, `age`) VALUES (%s, %s)"
    )
    upsert = (Users, ("bee", 30))
    assert mysql.queries.dml_upsert.build(*upsert).text == (
        "INSERT INTO `users` (`name`, `age`) VALUES (%s, %s) AS new"
        " ON DUPLICATE KEY UPDATE `age` = new.`age`"
    )
    assert postgresql.queries.dml_upsert.build(*upsert).text == (
        'INSERT INTO "users" ("name", "age") VALUES (%s, %s)'
        ' ON CONFLICT ("name") DO UPDATE SET "age" = excluded."age"'
    )
    assert mysql.queries.ddl_create_table.build(Users).text == (
        "CREATE TABLE `users` (`name` VARCHAR(255), `age` INTEGER,"
        " PRIMARY KEY (`name`))"
    )
    assert "bee" not in repr(mysql.queries.dml_upsert.build(*upsert))

    # a fragment: spliced between spaces, its values in their order
    names = find_names(18, "bee")
    assert names.text == ("SELECT name FROM users WHERE  age >= %s  AND name <> %s")
    assert names.values == (18, "bee")
    # psycopg reads every % of the text, of a name too; mysql-connector only %s
    assert MysqlTemplate("SELECT {}").build(SqlName("10%")).text == "SELECT `10%`"
    try:
        MysqlTemplate("SELECT {}").build(SqlName("a%s"))
    except SqlStatementError:
        pass
    else:
        raise AssertionError("a placeholder in a name")
    assert PostgresqlTemplate("SELECT {}").build(SqlName("10%")).text == 'SELECT "10%%"'

    common = ["'", '"', "`", "$", "--", "/*", "\0", "{", "}", "{0}", "{{}}", "{}1"]
    refused: list[tuple[type[BaseSqlTemplate[t.Any, t.Any]], list[str]]] = [
        (SqliteTemplate, ["[", "?", ":a", "@a", "#a"]),
        (MysqlTemplate, ["#", "%"]),
        (PostgresqlTemplate, ["%"]),
    ]
    for cls, own in refused:
        for mark in common + own:
            try:  # a bad template fails where it is declared
                cls(f"SELECT {mark}")
            except SqlStatementError:
                pass
            else:
                raise AssertionError((cls, mark))
    print("ok")


asyncio.run(main())
