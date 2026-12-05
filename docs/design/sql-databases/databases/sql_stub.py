"""
The core of ingot-sql as the prototype needs it, ``ingot_sql.sql`` and its
settings: the databases unit, the base of a database, a statement, a
transaction, the errors. It knows no backend.
"""

import contextlib
import dataclasses
import string
import typing as t
from collections.abc import AsyncGenerator, AsyncIterator, Iterator

from ingots_stub import Component, Configs, Project, SettingsUnit, Slot, Unit


class Sql[RowType = tuple[t.Any, ...]]:
    """
    A statement or a fragment of one: ``{}`` marks a value, bound, never put
    into the text; a value that is a ``Sql`` is a fragment, put in its place.
    """

    __slots__ = ("_text", "_values")

    def __init__(self, text: t.LiteralString, *values: t.Any) -> None:
        self._text = text
        self._values = values

    @property
    def text(self) -> str:
        return self._text

    @property
    def values(self) -> tuple[t.Any, ...]:
        return self._values

    def __repr__(self) -> str:
        return f"Sql({self._text!r})"  # the values may be secrets


@dataclasses.dataclass(frozen=True)
class Statement:
    """What goes to the driver: the text in its style of placeholders."""

    text: str
    values: tuple[t.Any, ...]


class SqlError(Exception):
    """An error of SQL: of a statement, or of the database."""

    def __str__(self) -> str:
        return str(self.args[0])


class SqlStatementError(SqlError):
    """A statement unfit, found before the driver: a bug of its code."""

    args: tuple[str, Sql]

    @classmethod
    def build(cls, message: str, sql: Sql[t.Any]) -> t.Self:
        return cls(message, sql)

    @property
    def sql(self) -> Sql:
        return self.args[1]


class SqlDatabaseError(SqlError):
    """
    An error of the driver, translated by the backend: the error of the
    driver its cause, its code (``SQLITE_BUSY``, ``1062``, ``23505``) kept;
    its text, which may hold a value, only in the cause.
    """

    args: tuple[str, str]

    @classmethod
    def build(cls, message: str, code: str) -> t.Self:
        return cls(message, code)

    @property
    def code(self) -> str:
        return self.args[1]


class SqlIntegrityError(SqlDatabaseError):
    """A constraint refused the change: unique, foreign key, not null, check."""


class SqlTransientError(SqlDatabaseError):
    """
    The transaction may succeed run again: a deadlock, a serialization
    failure, a lock not taken in time, the connection lost.
    """


class SqlTransaction[ConnectionType]:
    """A transaction of a database, its connection held until it ends."""

    def __init__(
        self, database: "BaseSqlDatabase[ConnectionType]", connection: ConnectionType
    ) -> None:
        self._database = database
        self._connection = connection
        self._is_reading = False

    @property
    def connection(self) -> ConnectionType:
        """The connection of the driver, as it is, in the transaction."""
        return self._connection

    async def execute(self, sql: Sql[t.Any]) -> int:
        """Runs a statement; the rows it changed."""
        statement = self._compile(sql)
        with self._database._translating():
            return await self._database._execute(self._connection, statement)

    @contextlib.asynccontextmanager
    async def fetch_all[RowType](
        self, sql: Sql[RowType]
    ) -> AsyncIterator[AsyncIterator[RowType]]:
        """
        The rows of a query, read as they come, none held but a batch; the
        cursor closed when the block ends, read to the end or not. No other
        statement runs in the block: a connection of MySQL reads one result
        at a time.
        """
        statement = self._compile(sql)
        rows = self._database._fetch(self._connection, statement)
        self._is_reading = True
        try:
            yield self._read(rows, sql)
        finally:
            self._is_reading = False
            with self._database._translating():
                await rows.aclose()

    async def fetch_one[RowType](self, sql: Sql[RowType]) -> RowType | None:
        """The first row of a query, or none."""
        async with self.fetch_all(sql) as rows:
            return await anext(rows, None)

    def _compile(self, sql: Sql[t.Any]) -> Statement:
        if self._is_reading:
            raise SqlStatementError.build("a statement while rows are read", sql)
        return self._database.compile(sql)

    async def _read[RowType](
        self, rows: AsyncIterator[tuple[t.Any, ...]], sql: Sql[RowType]
    ) -> AsyncIterator[RowType]:
        while True:
            if not self._is_reading:
                raise SqlStatementError.build("rows read after their block", sql)
            with self._database._translating():
                row = await anext(rows, None)
            if row is None:
                return
            yield t.cast(RowType, row)


class BaseSqlDatabase[ConnectionType](Component):
    """
    A database: its pool opened when configured, closed at the shutdown; a
    backend implements the hooks, ``ConnectionType`` the connection of its driver.
    """

    SHUTDOWN_ORDER = 8

    @t.final
    @contextlib.asynccontextmanager
    async def transaction(self) -> AsyncIterator[SqlTransaction[ConnectionType]]:
        """
        A connection of the pool to itself, in a transaction: committed at
        the end, rolled back on an error or a cancellation.
        """
        # the hooks translated one by one: an error of the block is the
        # caller's own and leaves as it is
        async with contextlib.AsyncExitStack() as stack:
            with self._translating():
                connection = await stack.enter_async_context(self._acquire())
                await self._begin(connection)
            try:
                yield SqlTransaction(self, connection)
            except BaseException:
                with self._translating():
                    await self._rollback(connection)
                raise
            with self._translating():
                await self._commit(connection)

    @t.final
    def compile(self, sql: Sql[t.Any]) -> Statement:
        """The text and the values the driver gets: no database needed."""
        text: list[str] = []
        values: list[t.Any] = []
        self._compile_into(sql, text, values)
        return Statement("".join(text), tuple(values))

    @contextlib.contextmanager
    def _translating(self) -> Iterator[None]:
        """The errors of the driver, raised in the hooks, translated."""
        try:
            yield
        except SqlError:
            raise
        except Exception as error:
            raise self._translate_error(error) from error

    def _compile_into(self, sql: Sql[t.Any], text: list[str], values: list[t.Any]) -> None:
        parts = list(string.Formatter().parse(sql.text))
        holes = sum(1 for _, field, _, _ in parts if field is not None)
        if holes != len(sql.values):
            raise SqlStatementError.build("values do not match the placeholders", sql)
        given = iter(sql.values)
        for literal, field, _, _ in parts:
            text.append(literal)
            if field is None:
                continue
            if field:
                raise SqlStatementError.build("a placeholder is {} alone", sql)
            value = next(given)
            if isinstance(value, Sql):
                self._compile_into(value, text, values)
            else:
                values.append(value)
                text.append(self._get_placeholder(len(values)))

    def _translate_error(self, error: Exception) -> SqlDatabaseError:
        """
        The error of the driver as one of the core: integrity, transient, or
        else :class:`SqlDatabaseError`; by its code, never by its text.
        """
        raise NotImplementedError

    def _get_placeholder(self, number: int) -> str:
        """The placeholder of the driver for the value of this number, from 1."""
        raise NotImplementedError

    def _acquire(self) -> contextlib.AbstractAsyncContextManager[ConnectionType]:
        """A connection of the pool, given back at the end."""
        raise NotImplementedError

    async def _begin(self, connection: ConnectionType) -> None:
        raise NotImplementedError

    async def _commit(self, connection: ConnectionType) -> None:
        raise NotImplementedError

    async def _rollback(self, connection: ConnectionType) -> None:
        raise NotImplementedError

    async def _execute(self, connection: ConnectionType, statement: Statement) -> int:
        raise NotImplementedError

    def _fetch(
        self, connection: ConnectionType, statement: Statement
    ) -> AsyncGenerator[tuple[t.Any, ...]]:
        """The rows, a batch at a time; the cursor closed by ``aclose()``."""
        raise NotImplementedError


class SqlDatabasesUnit(Unit):
    """The databases of the project; the slot of the core is abstract."""

    default = Slot(BaseSqlDatabase)


class SqlUnit(Unit):
    databases = Slot(SqlDatabasesUnit)


class SqlConfigs(Configs):
    """The configs of the core alone; a backend's are of its own."""

    SQL_LOGGING_LEVEL: str = "INFO"


class SqlSettingsUnit(SettingsUnit):
    configs = Slot(SqlConfigs)


class SqlProject(Project):
    settings = Slot(SqlSettingsUnit)
    sql = Slot(SqlUnit)
