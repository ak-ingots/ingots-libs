"""
The consumers: an application on SQLite, another on MySQL with a second
database of PostgreSQL, and code of theirs written once against any
database.
"""

import csv
import typing as t

from backends_stub import (
    MysqlProject,
    MysqlSqlDatabasesUnit,
    MysqlSqlUnit,
    PostgresqlDatabase,
)
from contrib_stub import SqliteConfigs, SqliteProject, SqliteSettingsUnit
from ingots_stub import Slot
from sql_stub import Sql, SqlIntegrityError, SqlProject


class AppConfigs(SqliteConfigs):
    SQLITE_DEFAULT_PATH = ":memory:"  # the environment sets a file


class AppSettingsUnit(SqliteSettingsUnit):
    configs = Slot(AppConfigs)


class AppProject(SqliteProject):
    settings = Slot(AppSettingsUnit)


class ShopSqlDatabasesUnit(MysqlSqlDatabasesUnit):
    analytics = Slot(PostgresqlDatabase)


class ShopSqlUnit(MysqlSqlUnit):
    databases = Slot(ShopSqlDatabasesUnit)


class ShopProject(MysqlProject):
    sql = Slot(ShopSqlUnit)


# written against any database: the core alone


async def create_users(project: SqlProject) -> None:
    db = await project.sql.databases.default
    async with db.transaction() as tx:
        await tx.execute(Sql("CREATE TABLE users (name TEXT PRIMARY KEY, age INT)"))


async def add_user(project: SqlProject, name: str, age: int) -> bool:
    db = await project.sql.databases.default
    try:
        async with db.transaction() as tx:
            await tx.execute(Sql("INSERT INTO users VALUES ({}, {})", name, age))
    except SqlIntegrityError:
        return False
    return True


async def find_adults(project: SqlProject, prefix: str) -> list[str]:
    adult = Sql("age >= {}", 18)
    db = await project.sql.databases.default
    query = Sql("SELECT name FROM users WHERE {} AND name LIKE {}", adult, prefix + "%")
    async with db.transaction() as tx, tx.fetch_all(query) as rows:
        return [name async for (name,) in rows]  # a list, where the caller wants one


async def export_users(project: SqlProject, out: t.TextIO) -> int:
    """Writes the users as CSV as they come: no list of them in memory."""
    writer = csv.writer(out)
    count = 0
    db = await project.sql.databases.default
    query = Sql("SELECT name, age FROM users ORDER BY name")
    async with db.transaction() as tx, tx.fetch_all(query) as rows:
        async for name, age in rows:
            writer.writerow((name, age))
            count += 1
    return count
