"""The lines mypy refuses: a schema patched or read wrongly."""

from app import (
    AppProject,
    AuthProfilesTable,
    AuthProject,
    AuthSessionsTable,
    AuthSpace,
    Join,
    Parents,
    ShopOrdersTable,
)
from sql_stub import SqlForeignKey, SqliteTemplate, sql_foreign_key


class WrongSpace(AuthSpace):
    profiles = ShopOrdersTable()  # error: not a table of profiles


class WrongReference(AuthSessionsTable):
    @sql_foreign_key
    def fk_profile(self) -> SqlForeignKey[ShopOrdersTable]:  # error: other table
        return SqlForeignKey(ShopOrdersTable, self.profile_uid)


def join(project: AuthProject, app: AppProject) -> None:
    space = project.sql.schema.auth
    orders = app.sql.schema.shop.orders
    fk = space.sessions.fk_profile()
    name = space.profiles.name
    Join().build(name, fk, orders)  # error: not the table referred to
    Parents().build(name, fk, space.sessions)  # error: no reference to itself
    Join().build(name, space.sessions.profile_uid, space.profiles)  # error: no key
    space.sessions.fk_prof()  # error: no such reference


def use(project: AuthProject, app: AppProject) -> None:
    profiles = project.sql.schema.auth.profiles
    profiles.name = profiles.uid  # error: read only
    SqliteTemplate("SELECT {}").build(AuthProfilesTable.uid)  # error: not bound
    SqliteTemplate("SELECT {}").build(profiles.locale)  # error: of the app alone
    project.sql.schema.auth.profiles.get_shard("1")  # error: not sharded
    app.sql.schema.shop.orders.status  # error: no such column
    SqliteTemplate("SELECT {}").build(project.sql.schema.auth)  # error: a space
