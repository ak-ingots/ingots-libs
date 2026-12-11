"""
The consumers: an addon writing its storage once for any dialect, an
application of a master and a replica with a builder of its own, and one of
two dialects.
"""

import typing as t

from backends_stub import (
    MysqlDatabase,
    MysqlInsertBuilder,
    MysqlQueriesUnit,
    MysqlStatement,
    MysqlTemplate,
    PostgresqlDatabase,
)
from ingots_stub import Slot
from sql_stub import (
    BaseSqlDatabase,
    BaseSqlTemplate,
    Column,
    SqlDatabasesUnit,
    SqlName,
    SqlProject,
    SqlUnit,
    Table,
)


# the addon: generic over the dialect, knows no backend
class Users(Table):
    NAME = "users"
    name = Column(str, is_key=True)
    age = Column(int)


async def save_user[DialectType](
    db: BaseSqlDatabase[t.Any, DialectType], name: str, age: int
) -> None:
    statement = db.queries.dml_upsert.build(Users, (name, age))
    async with db.transaction() as tx:
        await tx.execute(statement)


async def find_age[DialectType](
    db: BaseSqlDatabase[t.Any, DialectType], name: str
) -> int | None:
    # a query of its own: the unit gives a template of the backend;
    # the annotation names the row
    template: BaseSqlTemplate[DialectType, tuple[int]] = db.queries.create_template(
        "SELECT {} FROM {} WHERE {} = {}"
    )
    statement = template.build(
        SqlName(Users.age.name),
        SqlName(Users.NAME),
        SqlName(Users.name.name),
        name,
    )
    async with db.transaction() as tx:
        row = await tx.fetch_one(statement)
    return None if row is None else row[0]


# an application that knows its backend: the BaseSqlTemplate of it, declared once
OLDER = MysqlTemplate("age >= {}")
NAMES = MysqlTemplate[tuple[str]]("SELECT name FROM users WHERE {} AND name <> {}")


def find_names(min_age: int, but: str) -> MysqlStatement[tuple[str]]:
    # a statement is a fragment of another one
    return NAMES.build(OLDER.build(min_age), but)


# a builder of its own, once for the master and the replica
class ShopInsertBuilder(MysqlInsertBuilder):
    @t.override
    def _get_verb(self) -> str:
        return "INSERT IGNORE INTO"


class ShopQueriesUnit(MysqlQueriesUnit):
    dml_insert = Slot(ShopInsertBuilder)


class ShopDatabase(MysqlDatabase):
    queries = Slot(ShopQueriesUnit)


class ShopSqlDatabasesUnit(SqlDatabasesUnit):
    default = Slot(ShopDatabase)
    replica = Slot(ShopDatabase)
    analytics = Slot(PostgresqlDatabase)


class ShopSqlUnit(SqlUnit):
    databases = Slot(ShopSqlDatabasesUnit)


class ShopProject(SqlProject):
    sql = Slot(ShopSqlUnit)


def build_report(project: ShopProject) -> MysqlStatement:
    replica = project.sql.databases.replica
    return replica.queries.dml_insert.build(Users, [("bee", 30)])
