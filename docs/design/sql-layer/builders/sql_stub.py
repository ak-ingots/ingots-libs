"""
The core of ingot-sql as the prototype needs it: the statements typed by
their dialect, the builders, the unit of them, a database and its
transaction. It knows no backend. The pool, the errors of the driver and
``fetch_all`` are those of ``sql-databases``, left out.
"""

import contextlib
import dataclasses
import typing as t
from collections.abc import AsyncIterator, Sequence

from ingots_stub import Component, Entity, Project, Slot, Unit


class SqlError(Exception):
    pass


class SqlStatementError(SqlError):
    """A statement unfit, found while built: a bug of its code."""


@dataclasses.dataclass(frozen=True)
class SqlName:
    """A name of a table or a column: put into the text, quoted."""

    name: str


@dataclasses.dataclass(frozen=True)
class Statement[DialectType, RowType = tuple[t.Any, ...]]:
    """
    What the runners take: the text of one dialect and the values.
    ``DialectType`` is a marker, for mypy alone.
    """

    text: str
    values: tuple[t.Any, ...] = dataclasses.field(default=(), repr=False)


type SqlValue = str | int | float | bytes | None


class BaseSqlTemplate[DialectType, RowType = tuple[t.Any, ...]]:
    """
    A template of one backend: ``{}`` marks a param of ``build``. It reads
    no SQL, so it refuses what could change the place of a placeholder:
    literals, quoted names, comments.

    Give the text from your own code alone, data of outside as params, names
    as ``SqlName``: the check catches slips, not an f-string. Test each new
    template on a real database.
    """

    FORBIDDEN: t.ClassVar[tuple[str, ...]] = ("'", '"', "`", "$", "--", "/*", "\0")

    __slots__ = ("_parts",)

    def __init__(self, text: t.LiteralString) -> None:
        parts = text.split("{}")
        for mark in (*self.FORBIDDEN, "{", "}"):
            if any(mark in part for part in parts):
                raise SqlStatementError(f"{mark!r} in a template: {text!r}")
        # ``?1`` is a numbered placeholder of SQLite, and ``%s1`` is ``$11``
        # to PostgreSQL
        if any(part[:1].isdigit() for part in parts[1:]):
            raise SqlStatementError(f"a digit right after {{}}: {text!r}")
        self._parts = tuple(parts)

    @t.final
    def build(
        self, *params: "SqlValue | SqlName | Statement[DialectType, t.Any]"
    ) -> Statement[DialectType, RowType]:
        if len(params) != len(self._parts) - 1:
            raise SqlStatementError("the params do not match the placeholders")
        text = [self._parts[0]]
        values: list[t.Any] = []
        for param, part in zip(params, self._parts[1:]):
            if isinstance(param, Statement):
                text.append(f" {param.text} ")
                values.extend(param.values)
            elif isinstance(param, SqlName):
                if "\0" in param.name:
                    raise SqlStatementError("a NUL in a name")
                text.append(self._quote_name(param.name))
            else:
                text.append(self._get_placeholder())
                values.append(param)
            text.append(part)
        return Statement("".join(text), tuple(values))

    def _get_placeholder(self) -> str:
        raise NotImplementedError

    def _quote_name(self, name: str) -> str:
        raise NotImplementedError


# the tables, no more than the builders need of the draft in ``sql/schema``
class Column:
    name: str

    def __init__(self, type: type = str, *, is_key: bool = False) -> None:
        self.type = type
        self.is_key = is_key

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name


class Table:
    NAME: t.ClassVar[str]
    columns: t.ClassVar[tuple[Column, ...]]

    def __init_subclass__(cls) -> None:
        cls.columns = tuple(v for v in vars(cls).values() if isinstance(v, Column))


# the builders: ``build`` of each takes what its statement needs; no state,
# what a build carries goes through the private methods
class BaseSqlBuilder[DialectType](Entity):
    parent: "BaseSqlQueriesUnit[DialectType]"

    def _template(self, text: str) -> BaseSqlTemplate[DialectType]:
        return self.parent.create_template(text)


def _slots(number: int) -> str:
    return ", ".join(["{}"] * number)


def _names(columns: Sequence[Column]) -> list[SqlName]:
    return [SqlName(c.name) for c in columns]


class SqlInsertBuilder[DialectType](BaseSqlBuilder[DialectType]):
    """Inserts the rows in one statement: the same on every backend."""

    def build(
        self, table: type[Table], values: Sequence[tuple[t.Any, ...]]
    ) -> Statement[DialectType]:
        if not values:
            raise SqlStatementError("an insert of no rows")
        width = len(table.columns)
        if any(len(row) != width for row in values):
            raise SqlStatementError("a row does not match the columns")
        rows = ", ".join([f"({_slots(width)})"] * len(values))
        template = self._template(
            f"{self._get_verb()} {{}} ({_slots(width)}) VALUES {rows}"
        )
        return template.build(
            SqlName(table.NAME),
            *_names(table.columns),
            *(item for row in values for item in row),
        )

    def _get_verb(self) -> str:
        return "INSERT INTO"


class SqlUpsertBuilder[DialectType](BaseSqlBuilder[DialectType]):
    """
    Inserts the row, or updates the one of its key. The dialects differ in
    the whole statement: each backend writes its ``build``.
    """

    def build(
        self, table: type[Table], value: tuple[t.Any, ...]
    ) -> Statement[DialectType]:
        raise NotImplementedError

    def _split(
        self, table: type[Table], value: tuple[t.Any, ...]
    ) -> tuple[list[Column], list[Column]]:
        """The keys and the others; refuses what no upsert takes."""
        keys = [c for c in table.columns if c.is_key]
        others = [c for c in table.columns if not c.is_key]
        if not keys or not others:
            raise SqlStatementError("an upsert needs a key and another column")
        if len(value) != len(table.columns):
            raise SqlStatementError("a row does not match the columns")
        return keys, others


class SqlCreateTableBuilder[DialectType](BaseSqlBuilder[DialectType]):
    def build(self, table: type[Table]) -> Statement[DialectType]:
        keys = [c for c in table.columns if c.is_key]
        parts = [f"{{}} {self._get_type(c)}" for c in table.columns]
        names = [SqlName(c.name) for c in table.columns]
        if keys:
            parts.append(f"PRIMARY KEY ({_slots(len(keys))})")
            names += _names(keys)
        template = self._template(f"CREATE TABLE {{}} ({', '.join(parts)})")
        return template.build(SqlName(table.NAME), *names)

    def _get_type(self, column: Column) -> str:
        if column.type is int:
            return "INTEGER"
        return "TEXT"


class BaseSqlQueriesUnit[DialectType](Unit):
    """
    The queries of a dialect, a backend's in a subclass: its ``BaseSqlTemplate`` and its
    builders, each declared again.
    """

    dml_insert: "Slot[SqlInsertBuilder[DialectType]]"
    dml_upsert: "Slot[SqlUpsertBuilder[DialectType]]"
    ddl_create_table: "Slot[SqlCreateTableBuilder[DialectType]]"

    def create_template(
        self, text: t.LiteralString
    ) -> BaseSqlTemplate[DialectType, t.Any]:
        """A template of the backend, for code of any dialect; one each call."""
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

    async def execute(self, statement: Statement[DialectType, t.Any]) -> int:
        return await self._database._execute(self._connection, statement)

    async def fetch_one[RowType](
        self, statement: Statement[DialectType, RowType]
    ) -> RowType | None:
        row = await self._database._fetch_one(self._connection, statement)
        return t.cast(RowType | None, row)


class BaseSqlDatabase[ConnectionType, DialectType](Unit, Component):
    """A component, for its pool, that is a node: a unit, of its builders."""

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
        self,
        connection: ConnectionType,
        statement: Statement[DialectType, t.Any],
    ) -> int:
        raise NotImplementedError

    async def _fetch_one(
        self,
        connection: ConnectionType,
        statement: Statement[DialectType, t.Any],
    ) -> tuple[t.Any, ...] | None:
        raise NotImplementedError


class SqlDatabasesUnit(Unit):
    default: "Slot[BaseSqlDatabase[t.Any, t.Any]]"


class SqlUnit(Unit):
    databases = Slot(SqlDatabasesUnit)


class SqlProject(Project):
    sql = Slot(SqlUnit)
