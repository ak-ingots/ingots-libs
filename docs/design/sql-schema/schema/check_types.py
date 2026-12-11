"""
Runs the consumers: the statements of the addons on SQLite, by their own
names and by those of the application. mypy refuses the lines of
``mistakes.py``.
"""

import sqlite3

from app import (
    AppProject,
    AuthProfilesTable,
    AuthProject,
    Locales,
    find_name,
    list_actors,
    list_parent_titles,
    list_returned,
    list_session_names,
    list_traces,
)
from sql_stub import (
    SqlColumn,
    SqlForeignKey,
    SqlName,
    SqlSpace,
    SqlStatementError,
    SqlTable,
    sql_foreign_key,
)


def run(project: AuthProject, create: str, insert: str) -> None:
    db = sqlite3.connect(":memory:")
    db.execute(create)
    db.execute(insert)
    statement = find_name(project, "1")
    assert db.execute(statement.text, statement.values).fetchall() == [("bee",)]
    db.execute("CREATE TABLE auth_sessions (uid TEXT, profile_uid TEXT)")
    db.execute("INSERT INTO auth_sessions VALUES ('s', '1')")
    statement = list_session_names(project)
    assert db.execute(statement.text, statement.values).fetchall() == [("bee",)]


NAMES = {
    "SqlColumn": SqlColumn,
    "SqlForeignKey": SqlForeignKey,
    "SqlSpace": SqlSpace,
    "SqlTable": SqlTable,
    "sql_foreign_key": sql_foreign_key,
}


def refused(declare: str) -> None:
    try:
        exec(declare, dict(NAMES))
    except TypeError:
        return
    raise AssertionError(declare)


run(
    AuthProject(),
    "CREATE TABLE auth_profiles (uid TEXT, name TEXT)",
    "INSERT INTO auth_profiles VALUES ('1', 'bee')",
)
app = AppProject()
run(
    app,
    "CREATE TABLE users (uid TEXT, login TEXT, locale TEXT)",
    "INSERT INTO users VALUES ('1', 'bee', 'en')",
)
assert Locales().build(app).text == 'SELECT "locale" FROM "users"'
assert app.sql.schema.shop.orders.tbl_name == "shop_orders"
profiles = app.sql.schema.auth.profiles
assert [c.get_name() for c in profiles.list_columns()] == [
    "uid",
    "login",
    "locale",
]
assert SqlName("a").get_name() == "a"
assert profiles.get_pk() == (profiles.uid,)
secrets = app.sql.schema.auth.secrets
assert secrets.get_pk() == (secrets.profile_uid,)
assert secrets.fk_profile().get_references() is AuthProfilesTable
assert profiles.uid.get_table() is profiles
assert profiles.uid != profiles.name
assert len(app.sql.schema.shop.lines.get_pk()) == 2
assert app.sql.schema.shop.returns.get_pk() == ()

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE shop_categories (uid TEXT, parent_uid TEXT, title TEXT)")
db.execute("INSERT INTO shop_categories VALUES ('1', NULL, 'root')")
db.execute("INSERT INTO shop_categories VALUES ('2', '1', 'leaf')")
statement = list_parent_titles(app)
assert db.execute(statement.text, statement.values).fetchall() == [("root",)]

db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE shop_lines (order_uid TEXT, position INT, title TEXT)")
db.execute("CREATE TABLE shop_returns (order_uid TEXT, position INT)")
db.execute("INSERT INTO shop_lines VALUES ('o', 1, 'a'), ('o', 2, 'b')")
db.execute("INSERT INTO shop_returns VALUES ('o', 2)")
statement = list_returned(app)
assert db.execute(statement.text, statement.values).fetchall() == [("b",)]

# a shard is a table of its own, the one of the space none
assert list_actors(app, "202612").text == 'SELECT "who" FROM "log_202612"'
assert list_traces(app).text == 'SELECT "trace" FROM "log_202612"'
assert list_actors(AuthProject(), "1").text.endswith('FROM "auth_activities_1"')
activities = app.sql.schema.auth.activities
try:
    activities.get_name()
except SqlStatementError:
    pass
else:
    raise AssertionError("a name of no shard")

# the prefix of the table is no column's
head = "class A(SqlTable):\n    tbl_name = 'a'\n    uid = SqlColumn('u')\n"
refused(head + "    tbl_x = SqlColumn('x')\n")
# a space is closed: the table referred to is one of it, by its whole key
referring = (
    "class R(SqlTable):\n    tbl_name = 'r'\n    a = SqlColumn('a')\n"
    "    @sql_foreign_key\n    def fk_a(self):\n"
    "        return SqlForeignKey(A, self.a)\n"
)
refused(head + referring + "class S(SqlSpace):\n    r = R()\n")
refused(head + referring + "class S(SqlSpace):\n    a = A()\n    r = R()\n")
print("ok")
