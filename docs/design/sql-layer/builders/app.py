"""
The consumers: an addon writing its storage once for any dialect, an
application of a master and a replica with a builder of its own, and one of
two dialects.
"""

import typing as t
from collections.abc import Sequence

from backends_stub import (
    MysqlDatabase,
    MysqlSqlInsertBuilder,
    MysqlSqlQueriesUnit,
    MysqlSqlTemplateBuilder,
    MysqlStatement,
    PostgresqlDatabase,
)
from ingots_stub import Slot
from sql_stub import (
    BaseSqlDatabase,
    Column,
    Sql,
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
    # a query of its own: a template, its names quoted by the dialect
    statement = db.queries.sql.build(
        Sql[tuple[int]](
            "SELECT {} FROM {} WHERE {} = {}",
            SqlName(Users.age.name),
            SqlName(Users.NAME),
            SqlName(Users.name.name),
            name,
        )
    )
    async with db.transaction() as tx:
        row = await tx.fetch_one(statement)
    return None if row is None else row[0]


# an application: a builder of its own, once for the master and the replica
class ShopSqlInsertBuilder(MysqlSqlInsertBuilder):
    @t.override
    def _compose(
        self, table: type[Table], values: Sequence[tuple[t.Any, ...]]
    ) -> Sql[t.Any]:
        return Sql("{} /* shop */", super()._compose(table, values))


class ShopSqlTemplateBuilder(MysqlSqlTemplateBuilder):
    """Keeps the comments: the tags of the shop reach the log of the server."""

    @t.override
    def _is_keeping_comments(self) -> bool:
        return True


class ShopSqlQueriesUnit(MysqlSqlQueriesUnit):
    sql = Slot(ShopSqlTemplateBuilder)
    dml_insert = Slot(ShopSqlInsertBuilder)


class ShopDatabase(MysqlDatabase):
    queries = Slot(ShopSqlQueriesUnit)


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
