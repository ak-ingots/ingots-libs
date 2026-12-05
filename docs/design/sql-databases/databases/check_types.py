"""
Runs the databases as their consumers meet them: code written once against
any database runs on SQLite; a transaction commits, rolls back on an error
and on a cancellation, holds its connection alone; the statements compile
to the placeholders of each backend. mypy refuses the lines of
``mistakes.py``.
"""

import asyncio
import io
import pickle
import sqlite3
import tempfile

from app import (
    AppConfigs,
    AppProject,
    ShopProject,
    add_user,
    create_users,
    export_users,
    find_adults,
)
from ingots_stub import Project
from sql_stub import (
    Sql,
    SqlDatabaseError,
    SqlIntegrityError,
    SqlStatementError,
    SqlTransientError,
)


async def main() -> None:
    project = AppProject()
    await create_users(project)
    assert await add_user(project, "bee", 30)
    assert await add_user(project, "bob", 12)
    assert not await add_user(project, "bee", 31)  # a unique key, the generic error
    assert await find_adults(project, "b") == ["bee"]
    out = io.StringIO()
    assert await export_users(project, out) == 2
    assert out.getvalue().splitlines() == ["bee,30", "bob,12"]

    db = await project.sql.databases.default

    # an error rolls back
    try:
        async with db.transaction() as tx:
            await tx.execute(Sql("UPDATE users SET age = {}", 0))
            raise RuntimeError("the operation failed")
    except RuntimeError:
        pass
    async with db.transaction() as tx:
        assert await tx.fetch_one(
            Sql("SELECT age FROM users WHERE name = {}", "bee")
        ) == (30,)

    # a cancellation rolls back too
    async def update_then_wait() -> None:
        async with db.transaction() as tx:
            await tx.execute(Sql("UPDATE users SET age = {}", 0))
            await asyncio.sleep(10)

    task = asyncio.create_task(update_then_wait())
    await asyncio.sleep(0.01)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    async with db.transaction() as tx:
        assert await tx.fetch_one(
            Sql("SELECT age FROM users WHERE name = {}", "bee")
        ) == (30,)

    # a transaction holds its connection alone: the second waits for the first
    order: list[str] = []

    async def hold(name: str) -> None:
        async with db.transaction():
            order.append(f"{name} in")
            await asyncio.sleep(0.01)
            order.append(f"{name} out")

    await asyncio.gather(hold("a"), hold("b"))
    assert order == ["a in", "a out", "b in", "b out"]

    # the first row, or none
    async with db.transaction() as tx:
        first = Sql("SELECT name FROM users ORDER BY name")
        assert await tx.fetch_one(first) == ("bee",)
        assert await tx.fetch_one(Sql("SELECT name FROM users WHERE age > 99")) is None

    # rows read as they come: a thousand, a batch held at a time; the block
    # left early closes the cursor, and the transaction goes on
    async with db.transaction() as tx:
        await tx.execute(Sql("CREATE TABLE numbers (n INT)"))
        for n in range(1000):
            await tx.execute(Sql("INSERT INTO numbers VALUES ({})", n))
        total = 0
        async with tx.fetch_all(Sql("SELECT n FROM numbers")) as numbers:
            async for (n,) in numbers:
                total += n
        assert total == sum(range(1000))
        async with tx.fetch_all(Sql("SELECT n FROM numbers ORDER BY n")) as numbers:
            async for (n,) in numbers:
                if n == 10:
                    break
        assert await tx.execute(Sql("DELETE FROM numbers WHERE n >= {}", 10)) == 990

    # no statement while rows are read, on any backend: MySQL reads one
    # result at a time; no rows read after their block
    async with db.transaction() as tx:
        async with tx.fetch_all(Sql("SELECT n FROM numbers")) as numbers:
            try:
                await tx.execute(Sql("DELETE FROM numbers"))
            except SqlStatementError as error:
                assert str(error) == "a statement while rows are read"
            else:
                raise AssertionError("a statement while rows are read")
            kept = numbers
        try:
            await anext(kept)
        except SqlStatementError as error:
            assert str(error) == "rows read after their block"
        else:
            raise AssertionError("rows read after their block")

    # the driver itself, typed by the backend
    async with db.transaction() as tx:
        assert tx.connection.total_changes >= 0

    # the same statement, the placeholders of each backend, no server
    adult = Sql("age >= {}", 18)
    query = Sql("SELECT name FROM users WHERE {} AND name LIKE {}", adult, "b%")
    shop = ShopProject()
    assert db.compile(query).text.endswith("age >= ? AND name LIKE ?")
    assert shop.sql.databases.default.compile(query).text.endswith(
        "age >= %s AND name LIKE %s"
    )
    pg = shop.sql.databases.analytics.compile(query)
    assert pg.text.endswith("age >= $1 AND name LIKE $2") and pg.values == (18, "b%")
    assert "b%" not in repr(query)  # values out of the logs

    # a statement whose values do not match its placeholders
    for wrong in (Sql("SELECT {}"), Sql("SELECT {}", 1, 2), Sql("SELECT {0}", 1)):
        try:
            db.compile(wrong)
        except SqlStatementError:
            pass
        else:
            raise AssertionError(f"compiled: {wrong!r}")
    assert db.compile(Sql("SELECT '{{}}', {}", 1)).text == "SELECT '{}', ?"

    # the errors of the driver, translated by their code; its text, which may
    # hold a value, in the cause alone
    try:
        async with db.transaction() as tx:
            await tx.execute(Sql("INSERT INTO users VALUES ({}, {})", "bee", 1))
    except SqlIntegrityError as error:
        assert error.code == "SQLITE_CONSTRAINT_PRIMARYKEY", error.code
        assert isinstance(error.__cause__, sqlite3.IntegrityError)
        copy = pickle.loads(pickle.dumps(error))
        assert (type(copy), copy.code, str(copy)) == (
            type(error),
            error.code,
            str(error),
        )
    try:
        async with db.transaction() as tx:
            await tx.execute(Sql("SELECT * FROM nothing"))
    except SqlDatabaseError as error:
        assert type(error) is SqlDatabaseError and error.code == "SQLITE_ERROR"

    await Project.shut_down(project)

    # a lock held by another process: transient, the transaction to run again
    with tempfile.TemporaryDirectory() as directory:
        path = f"{directory}/app.db"
        other = sqlite3.connect(path, isolation_level=None)
        other.execute("CREATE TABLE users (name TEXT PRIMARY KEY, age INT)")
        other.execute("BEGIN IMMEDIATE")

        class FileConfigs(AppConfigs):
            SQLITE_DEFAULT_PATH = path
            SQLITE_DEFAULT_TIMEOUT = 0.05

        locked = AppProject()
        locked.settings.__dict__["_slot_configs"] = FileConfigs()
        locked.settings.configs.project = locked
        try:
            await add_user(locked, "cy", 40)
        except SqlTransientError as error:
            assert error.code == "SQLITE_BUSY", error.code
        else:
            raise AssertionError("written under a lock")
        other.execute("ROLLBACK")
        assert await add_user(locked, "cy", 40)
        other.close()
        await Project.shut_down(locked)


asyncio.run(main())
