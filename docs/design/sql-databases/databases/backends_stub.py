"""
Two backends of their own addons, ingot-mysql and ingot-postgresql, as far
as the prototype needs them: their connections typed, their placeholders.
No server here: they are compiled against, never run.
"""

from ingots_stub import Slot
from sql_stub import (
    BaseSqlDatabase,
    SqlConfigs,
    SqlDatabasesUnit,
    SqlProject,
    SqlSettingsUnit,
    SqlUnit,
)


class MysqlConnection:
    """Stands for the connection of the MySQL driver."""

    async def ping(self) -> None: ...


class PostgresqlConnection:
    """Stands for ``asyncpg.Connection``."""

    async def copy_records_to_table(
        self, table: str, records: list[tuple[object, ...]]
    ) -> None: ...


class MysqlDatabase(BaseSqlDatabase[MysqlConnection]):
    def _get_placeholder(self, number: int) -> str:
        return "%s"


class PostgresqlDatabase(BaseSqlDatabase[PostgresqlConnection]):
    def _get_placeholder(self, number: int) -> str:
        return f"${number}"


class MysqlConfigs(SqlConfigs):
    MYSQL_DEFAULT_HOST: str = "localhost"
    MYSQL_DEFAULT_PORT: int = 3306


class MysqlSettingsUnit(SqlSettingsUnit):
    configs = Slot(MysqlConfigs)


class DefaultMysqlDatabase(MysqlDatabase):
    """The database of the configs ``MYSQL_DEFAULT_*``."""

    project: "MysqlProject"

    def _get_host(self) -> str:
        return self.project.settings.configs.MYSQL_DEFAULT_HOST


class MysqlSqlDatabasesUnit(SqlDatabasesUnit):
    default = Slot(DefaultMysqlDatabase)


class MysqlSqlUnit(SqlUnit):
    databases = Slot(MysqlSqlDatabasesUnit)


class MysqlProject(SqlProject):
    settings = Slot(MysqlSettingsUnit)
    sql = Slot(MysqlSqlUnit)
