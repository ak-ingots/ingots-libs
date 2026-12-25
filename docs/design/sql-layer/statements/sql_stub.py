"""
The core of ingot-sql as the prototype needs it: a statement and the same with
its values, the queries of a dialect, a database and its transaction. It knows
no backend. The pool, the errors of the driver and ``fetch_all`` are those of
``sql-databases``, the tables and columns those of ``sql-schema``, left out.
"""

import contextlib
import dataclasses
import typing as t
from collections.abc import AsyncIterator, Iterator

from ingots_stub import Component, Project, Slot, Unit


class SqlError(Exception):
    pass


class BaseSqlName:
    """A name of a table or a column: a table and a column of the schema too."""

    def get_name(self) -> str:
        raise NotImplementedError


class SchemaName(BaseSqlName):
    """Stands for ``SqlTable`` and ``BoundSqlColumn`` of ``sql-schema``."""

    def __init__(self, name: str) -> None:
        self._name = name

    @t.override
    def get_name(self) -> str:
        return self._name


class SqlStatementError(SqlError):
    """A statement unfit, found before the driver: a bug of its code."""

    args: tuple[str, BaseSqlName]

    @classmethod
    def for_name(cls, message: str, name: BaseSqlName) -> t.Self:
        return cls(message, name)

    @property
    def sql(self) -> BaseSqlName:
        return self.args[1]


@dataclasses.dataclass(slots=True, kw_only=True, eq=False)
class BoundStatement[DialectType]:
    """
    What the runners take, made for one call: the text and its values. No
    ``frozen``, which makes the creation dearer; its ``repr``, which an error
    shows, tells no values.
    """

    text: str
    values: tuple[t.Any, ...] = dataclasses.field(default=(), repr=False)


class Statement[DialectType, *ValuesType]:
    """
    A text ready for the driver of one dialect, made once and bound to the
    values of each call. It reads nothing of the text: that the text suits the
    dialect, and its placeholders ``ValuesType``, is the promise of its author.
    A placeholder is never put in quotes: a driver that puts the values into
    the text itself, that of MySQL, would let one out of them.
    Both are markers for mypy alone.
    """

    # a class and no dataclass: it has a behaviour
    __slots__ = ("text",)

    def __init__(self, text: str) -> None:
        self.text = text

    @t.override
    def __repr__(self) -> str:
        return f"{type(self).__qualname__}({self.text!r})"

    def bind(self, *values: *ValuesType) -> BoundStatement[DialectType]:
        return BoundStatement(text=self.text, values=values)


class BaseSqlQueriesUnit[DialectType](Unit):
    """
    What the author of a text needs of a dialect, a backend's in a subclass;
    the builders to come take their slots here.
    """

    # what no name may hold, a backend adds to it: libpq ends a statement at a NUL
    FORBIDDEN_IN_NAMES: t.ClassVar[tuple[str, ...]] = ("\0",)

    @t.final
    def generate_placeholders(self) -> Iterator[str]:
        """
        The placeholders of one text, in the order of its values, never put in
        quotes: ``next()`` gives the one of the next value. Without end: take as
        many as there are values. Each text its own, some drivers number them.
        """
        return self._generate_placeholders()

    @t.final
    def quote_name(self, name: BaseSqlName) -> str:
        """The name as it goes into a text."""
        text = name.get_name()
        for mark in self.FORBIDDEN_IN_NAMES:
            if mark in text:
                raise SqlStatementError.for_name(f"{mark!r} in a name", name)
        return self._quote_name(text)

    def _generate_placeholders(self) -> Iterator[str]:
        """A new iterator each call, from the first value, without end."""
        raise NotImplementedError

    def _quote_name(self, name: str) -> str:
        raise NotImplementedError


# the database
class SqlTransaction[ConnectionType, DialectType]:
    def __init__(
        self,
        database: "BaseSqlDatabase[ConnectionType, DialectType]",
        connection: ConnectionType,
    ) -> None:
        self._database = database
        self._connection = connection

    async def execute(self, statement: BoundStatement[DialectType]) -> int:
        return await self._database._execute(self._connection, statement)

    async def fetch_one(
        self, statement: BoundStatement[DialectType]
    ) -> tuple[t.Any, ...] | None:
        return await self._database._fetch_one(self._connection, statement)


class BaseSqlDatabase[ConnectionType, DialectType](Unit, Component):
    """A component, for its pool, that is a node: a unit, of its queries."""

    queries: "Slot[BaseSqlQueriesUnit[DialectType]]"

    @t.final
    @contextlib.asynccontextmanager
    async def transaction(
        self,
    ) -> AsyncIterator[SqlTransaction[ConnectionType, DialectType]]:
        connection = await self._begin()
        try:
            yield SqlTransaction(self, connection)
        except BaseException:
            await self._end(connection, commit=False)
            raise
        await self._end(connection, commit=True)

    async def _begin(self) -> ConnectionType:
        raise NotImplementedError

    async def _end(self, connection: ConnectionType, *, commit: bool) -> None:
        raise NotImplementedError

    async def _execute(
        self, connection: ConnectionType, statement: BoundStatement[DialectType]
    ) -> int:
        raise NotImplementedError

    async def _fetch_one(
        self, connection: ConnectionType, statement: BoundStatement[DialectType]
    ) -> tuple[t.Any, ...] | None:
        raise NotImplementedError


class SqlDatabasesUnit(Unit):
    default: "Slot[BaseSqlDatabase[t.Any, t.Any]]"


class SqlUnit(Unit):
    databases = Slot(SqlDatabasesUnit)


class SqlProject(Project):
    sql = Slot(SqlUnit)
