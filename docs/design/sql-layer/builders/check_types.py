"""
Runs the consumers: the addon on SQLite, the statements of each dialect with
no server. mypy refuses the lines of ``mistakes.py``.
"""

import asyncio

from app import ShopProject, Users, build_report, find_age, save_user
from backends_stub import SqliteProject
from sql_stub import Sql, SqlName, SqlStatementError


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
    await project.shut_down()

    shop = ShopProject()
    mysql = shop.sql.databases.default
    postgresql = shop.sql.databases.analytics
    assert build_report(shop).text == (
        "INSERT INTO `users` (`name`, `age`) VALUES (%s, %s) /* shop */"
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
    # psycopg reads every % of the text, of a name too
    like = Sql("SELECT {} WHERE a LIKE 'b%'", SqlName("10%"))
    assert postgresql.queries.sql.build(like).text == (
        """SELECT "10%%" WHERE a LIKE 'b%%'"""
    )
    # a literal passes as written, a comment gives way to a space
    braces = Sql("""SELECT '{}', '{{1,2}}', "{x}", {{}}, {} -- {}""", 1)
    assert db.queries.sql.build(braces).text == (
        """SELECT '{}', '{{1,2}}', "{x}", {}, ?  """
    )
    try:  # no placeholder inside quotes: the value has no place
        db.queries.sql.build(Sql("SELECT '{}'", " OR 1=1 -- "))
    except SqlStatementError:
        pass
    else:
        raise AssertionError("a value into quotes")
    for text in ("{name}", "{", "}", "{:}", "{!r}", "{0}", "'a", "a'''", "/* x"):
        try:
            db.queries.sql.build(Sql(text))
        except SqlStatementError:
            pass
        else:
            raise AssertionError(text)
    assert "bee" not in repr(mysql.queries.dml_upsert.build(*upsert))
    assert db.queries.sql.build(Sql("SELECT/* c */1")).text == "SELECT 1"
    assert db.queries.sql.build(Sql("SELECT /*! x */ 1")).text == "SELECT   1"
    for hint in ("SELECT /*+ x */ 1",):
        try:
            db.queries.sql.build(Sql(hint))
        except SqlStatementError:
            pass
        else:
            raise AssertionError(hint)
    # one entity a database
    replica = shop.sql.databases.replica
    assert (
        replica.queries.dml_insert is not shop.sql.databases.default.queries.dml_insert
    )
    print("ok")


asyncio.run(main())
