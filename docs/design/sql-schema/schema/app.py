"""
The consumers: two addons declaring their spaces, each writing a statement by
the names of its schema, and an application that merges them, renames a
column and adds one.
"""

import typing as t

from ingots_stub import Slot
from sql_stub import (
    BoundSqlColumn,
    SqlColumn,
    SqlForeignKey,
    SqliteTemplate,
    SqlProject,
    SqlSchemaUnit,
    SqlShardedTable,
    SqlSpace,
    SqlTable,
    SqlUnit,
    Statement,
    sql_foreign_key,
)


# ingot-auth
class AuthProfilesTable(SqlTable):
    tbl_name = "auth_profiles"
    uid = SqlColumn("uid")
    name = SqlColumn("name")

    @t.override
    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        return (self.uid,)


class AuthSessionsTable(SqlTable):
    tbl_name = "auth_sessions"
    uid = SqlColumn("uid")
    profile_uid = SqlColumn("profile_uid")

    @t.override
    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        return (self.uid,)

    @sql_foreign_key
    def fk_profile(self) -> SqlForeignKey[AuthProfilesTable]:
        return SqlForeignKey(AuthProfilesTable, self.profile_uid)


class AuthSecretsTable(SqlTable):
    """A row a profile at most: the reference is the key."""

    tbl_name = "auth_secrets"
    profile_uid = SqlColumn("profile_uid")
    password = SqlColumn("password")

    @t.override
    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        return (self.profile_uid,)

    @sql_foreign_key
    def fk_profile(self) -> SqlForeignKey[AuthProfilesTable]:
        return SqlForeignKey(AuthProfilesTable, self.profile_uid)


class AuthActivitiesTable(SqlShardedTable):
    # a table a month
    tbl_name = "auth_activities"
    uid = SqlColumn("uid")
    who = SqlColumn("who")

    @t.override
    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        return (self.uid,)


class AuthSpace(SqlSpace):
    secrets = AuthSecretsTable()
    profiles = AuthProfilesTable()
    sessions = AuthSessionsTable()
    activities = AuthActivitiesTable()


class AuthSqlSchemaUnit(SqlSchemaUnit):
    auth = Slot(AuthSpace)


class AuthSqlUnit(SqlUnit):
    schema = Slot(AuthSqlSchemaUnit)


class AuthProject(SqlProject):
    sql = Slot(AuthSqlUnit)


FIND_NAME = SqliteTemplate("SELECT {} FROM {} WHERE {} = {}")


@t.final
class Join:
    """A query of two tables: mypy takes only a reference to the one joined."""

    SELECT = SqliteTemplate("SELECT {}.{} FROM {} JOIN {} ON {}.{} = {}.{}")

    def build[TableType: SqlTable](
        self,
        column: BoundSqlColumn,
        fk: SqlForeignKey[TableType],
        joined: TableType,
    ) -> Statement:
        (own,), (pk,) = fk.get_columns(), joined.get_pk()
        table = own.get_table()
        return self.SELECT.build(
            joined, column, table, joined, table, own, joined, pk
        )


@t.final
class Parents:
    """A table joined with itself."""

    SELECT = SqliteTemplate("SELECT p.{} FROM {} AS c JOIN {} AS p ON c.{} = p.{}")

    def build[TableType: SqlTable](
        self,
        column: BoundSqlColumn,
        fk: SqlForeignKey[TableType],
        table: TableType,
    ) -> Statement:
        (own,), (pk,) = fk.get_columns(), table.get_pk()
        return self.SELECT.build(column, table, table, own, pk)


def list_session_names(project: AuthProject) -> Statement:
    space = project.sql.schema.auth
    return Join().build(
        space.profiles.name, space.sessions.fk_profile(), space.profiles
    )


def find_name(project: AuthProject, uid: str) -> Statement:
    profiles = project.sql.schema.auth.profiles
    return FIND_NAME.build(profiles.name, profiles, profiles.uid, uid)


def list_actors(project: AuthProject, month: str) -> Statement:
    activities = project.sql.schema.auth.activities.get_shard(month)
    return SqliteTemplate("SELECT {} FROM {}").build(activities.who, activities)


# ingot-shop
class ShopOrdersTable(SqlTable):
    tbl_name = "shop_orders"
    uid = SqlColumn("uid")
    # a table of another space: no foreign key
    profile_uid = SqlColumn("profile_uid")

    @t.override
    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        return (self.uid,)


class ShopLinesTable(SqlTable):
    """A key of two columns."""

    tbl_name = "shop_lines"
    order_uid = SqlColumn("order_uid")
    position = SqlColumn("position")
    title = SqlColumn("title")

    @t.override
    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        return (self.order_uid, self.position)

    @sql_foreign_key
    def fk_order(self) -> SqlForeignKey[ShopOrdersTable]:
        return SqlForeignKey(ShopOrdersTable, self.order_uid)


class ShopReturnsTable(SqlTable):
    """A reference of two columns."""

    tbl_name = "shop_returns"
    order_uid = SqlColumn("order_uid")
    position = SqlColumn("position")

    @sql_foreign_key
    def fk_line(self) -> SqlForeignKey[ShopLinesTable]:
        return SqlForeignKey(ShopLinesTable, self.order_uid, self.position)


class ShopCategoriesTable(SqlTable):
    tbl_name = "shop_categories"
    uid = SqlColumn("uid")
    parent_uid = SqlColumn("parent_uid")
    title = SqlColumn("title")

    @t.override
    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        return (self.uid,)

    @sql_foreign_key
    def fk_parent(self) -> "SqlForeignKey[ShopCategoriesTable]":
        return SqlForeignKey(ShopCategoriesTable, self.parent_uid)


@t.final
class Returned:
    """A join by two columns: the text is of the key it expects."""

    SELECT = SqliteTemplate(
        "SELECT {}.{} FROM {} JOIN {} ON {}.{} = {}.{} AND {}.{} = {}.{}"
    )

    def build[TableType: SqlTable](
        self,
        column: BoundSqlColumn,
        fk: SqlForeignKey[TableType],
        joined: TableType,
    ) -> Statement:
        (first, second), (pk1, pk2) = fk.get_columns(), joined.get_pk()
        table = first.get_table()
        return self.SELECT.build(
            joined,
            column,
            table,
            joined,
            table,
            first,
            joined,
            pk1,
            table,
            second,
            joined,
            pk2,
        )


class ShopSpace(SqlSpace):
    orders = ShopOrdersTable()
    lines = ShopLinesTable()
    returns = ShopReturnsTable()
    categories = ShopCategoriesTable()


def list_parent_titles(project: "ShopProject") -> Statement:
    categories = project.sql.schema.shop.categories
    return Parents().build(categories.title, categories.fk_parent(), categories)


def list_returned(project: "ShopProject") -> Statement:
    shop = project.sql.schema.shop
    return Returned().build(shop.lines.title, shop.returns.fk_line(), shop.lines)


class ShopSqlSchemaUnit(SqlSchemaUnit):
    shop = Slot(ShopSpace)


class ShopSqlUnit(SqlUnit):
    schema = Slot(ShopSqlSchemaUnit)


class ShopProject(SqlProject):
    sql = Slot(ShopSqlUnit)


# the application: its table has a column renamed and one of its own
class AppProfilesTable(AuthProfilesTable):
    tbl_name = "users"
    name = SqlColumn("login")
    locale = SqlColumn("locale")


class AppActivitiesTable(AuthActivitiesTable):
    tbl_name = "log"
    trace = SqlColumn("trace")


class AppAuthSpace(AuthSpace):
    profiles = AppProfilesTable()
    activities = AppActivitiesTable()


class AppSqlSchemaUnit(AuthSqlSchemaUnit, ShopSqlSchemaUnit):
    auth = Slot(AppAuthSpace)


class AppSqlUnit(AuthSqlUnit, ShopSqlUnit):
    schema = Slot(AppSqlSchemaUnit)


class AppProject(AuthProject, ShopProject):
    sql = Slot(AppSqlUnit)


@t.final
class Locales:
    """The own table of the app is typed: its new column is there."""

    SELECT = SqliteTemplate("SELECT {} FROM {}")

    def build(self, project: AppProject) -> Statement:
        profiles = project.sql.schema.auth.profiles
        return self.SELECT.build(profiles.locale, profiles)


def list_traces(project: AppProject) -> Statement:
    """A shard is of the class of the app, its new column there."""
    activities = project.sql.schema.auth.activities.get_shard("202612")
    return SqliteTemplate("SELECT {} FROM {}").build(activities.trace, activities)
