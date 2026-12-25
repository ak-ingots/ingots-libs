"""
The consumers: an application that knows its backend, an addon writing its
storage once for any dialect, a query put together on each call, and an
application of two dialects.
"""

import itertools
import typing as t

from backends_stub import (
    MysqlDatabase,
    NumberedDatabase,
    PostgresqlDatabase,
    Sqlite,
    SqliteStatement,
)
from ingots_stub import Slot
from sql_stub import (
    BaseSqlDatabase,
    BoundStatement,
    SchemaName,
    SqlDatabasesUnit,
    SqlProject,
    SqlTransaction,
    SqlUnit,
    Statement,
)

# an application that knows its backend: the text of its driver, written once
CREATE_USERS: SqliteStatement[()] = Statement(
    "CREATE TABLE users (name TEXT PRIMARY KEY, age INTEGER)"
)
AGE_BY_NAME = Statement[Sqlite, str]("SELECT age FROM users WHERE name = ?")


# an addon: generic over the dialect, knows no backend; the names are those of
# its tables in the schema
USERS, NAME, AGE = SchemaName("users"), SchemaName("name"), SchemaName("age")


class UsersStorage[DialectType]:
    """Prepares its statements once, for the database it is given."""

    def __init__(self, db: BaseSqlDatabase[t.Any, DialectType]) -> None:
        quote = db.queries.quote_name
        marks = db.queries.generate_placeholders()
        self._insert: Statement[DialectType, str, int] = Statement(
            f"INSERT INTO {quote(USERS)} ({quote(NAME)}, {quote(AGE)})"
            f" VALUES ({next(marks)}, {next(marks)})"
        )
        marks = db.queries.generate_placeholders()
        self._get_age: Statement[DialectType, str] = Statement(
            f"SELECT {quote(AGE)} FROM {quote(USERS)}"
            f" WHERE {quote(NAME)} = {next(marks)}"
        )

    async def create(
        self, tx: SqlTransaction[t.Any, DialectType], name: str, age: int
    ) -> None:
        await tx.execute(self._insert.bind(name, age))

    async def get_age(
        self, tx: SqlTransaction[t.Any, DialectType], name: str
    ) -> int | None:
        row = await tx.fetch_one(self._get_age.bind(name))
        if row is None:
            return None
        # the shape of the row is known here, where the text is
        age: int = row[0]
        return age


def count_users[DialectType](
    db: BaseSqlDatabase[t.Any, DialectType],
    *,
    min_age: int | None = None,
    names: tuple[str, ...] = (),
) -> BoundStatement[DialectType]:
    """A text of its own each call: bound at once, no ``Statement`` to keep."""
    quote, marks = db.queries.quote_name, db.queries.generate_placeholders()
    conditions: list[str] = []
    values: list[t.Any] = []
    if min_age is not None:
        conditions.append(f"{quote(AGE)} >= {next(marks)}")
        values.append(min_age)
    if names:
        listed = ", ".join(itertools.islice(marks, len(names)))
        conditions.append(f"{quote(NAME)} IN ({listed})")
        values.extend(names)
    text = f"SELECT count(*) FROM {quote(USERS)}"
    if conditions:
        text += f" WHERE {' AND '.join(conditions)}"
    return BoundStatement(text=text, values=tuple(values))


# two dialects in a project
class ShopSqlDatabasesUnit(SqlDatabasesUnit):
    default = Slot(MysqlDatabase)
    analytics = Slot(PostgresqlDatabase)
    numbered = Slot(NumberedDatabase)


class ShopSqlUnit(SqlUnit):
    databases = Slot(ShopSqlDatabasesUnit)


class ShopProject(SqlProject):
    sql = Slot(ShopSqlUnit)
