"""
The core of ingot-sql as the prototype needs it: the statements typed by
their dialect, the builders, the unit of them, a database and its
transaction. It knows no backend. The pool, the errors of the driver and
``fetch_all`` are those of ``sql-databases``, left out.
"""

import contextlib
import dataclasses
import re
import typing as t
from collections.abc import AsyncIterator, Iterable, Sequence

from ingots_stub import Component, Entity, Project, Slot, Unit


class SqlError(Exception):
    pass


class SqlStatementError(SqlError):
    """A statement unfit, found while built: a bug of its code."""


class Sql[RowType = tuple[t.Any, ...]]:
    """
    A template, of no dialect: ``{}`` marks a value, bound; a value that is a
    ``Sql`` is a fragment, one that is a ``SqlName`` a name, quoted.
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

    @classmethod
    def join(cls, parts: Iterable["Sql[t.Any]"]) -> "Sql[t.Any]":
        """The fragments, a comma between them."""
        given = tuple(parts)
        return cls(", ".join("{}" for _ in given), *given)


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
    parent: "SqlQueriesUnit[DialectType]"

    def _render(self, sql: Sql[t.Any]) -> Statement[DialectType, t.Any]:
        return self.parent.sql.build(sql)


# a literal or a quoted name, a comment, a placeholder, a doubled brace, or
# what is refused: a lone brace, a quote or a comment not closed
_TOKENS = r"""('(?:[^']|'')*'|"(?:[^"]|"")*"|--[^\n]*|/\*(?s:.*?)\*/|\{\}|\{\{|\}\}|/\*|[{}'"])"""


class SqlTemplateBuilder[DialectType](BaseSqlBuilder[DialectType]):
    """
    A template as the dialect reads it; the other builders render through it,
    so that the placeholders and the quotes of a dialect are written once.
    """

    TOKENS: t.ClassVar[re.Pattern[str]] = re.compile(_TOKENS)

    def build[RowType](self, sql: Sql[RowType]) -> Statement[DialectType, RowType]:
        text: list[str] = []
        values: list[t.Any] = []
        self._build_into(sql, text, values)
        return Statement("".join(text), tuple(values))

    def _build_into(
        self, sql: Sql[t.Any], text: list[str], values: list[t.Any]
    ) -> None:
        parts = self.TOKENS.split(sql.text)
        literals, tokens = parts[::2], parts[1::2]
        if tokens.count("{}") != len(sql.values):
            raise SqlStatementError("the values do not match the placeholders")
        given = iter(sql.values)
        text.append(self._escape_literal(literals[0]))
        for token, literal in zip(tokens, literals[1:]):
            if token == "{}":
                self._build_value(next(given), text, values)
            elif token in ("{{", "}}"):
                text.append(token[0])
            elif token in ("{", "}", "'", '"', "/*"):
                raise SqlStatementError("a brace, a quote or a comment left open")
            elif token.startswith(("--", "/*")) and (
                token.startswith("/*!") or not self._is_keeping_comments()
            ):
                if token.startswith("/*+"):
                    raise SqlStatementError("a hint, dropped with the comments")
                text.append(" ")
            else:  # opaque: braces in it are its own
                text.append(self._escape_literal(token))
            text.append(self._escape_literal(literal))

    def _build_value(self, value: t.Any, text: list[str], values: list[t.Any]) -> None:
        if isinstance(value, Sql):
            self._build_into(value, text, values)
        elif isinstance(value, SqlName):
            text.append(self._escape_literal(self._quote_name(value.name)))
        else:
            values.append(value)
            text.append(self._get_placeholder(len(values)))

    def _is_keeping_comments(self) -> bool:
        """Of ``SQL_KEEP_COMMENTS`` in ingot-sql."""
        return False

    def _get_placeholder(self, number: int) -> str:
        return "?"

    def _escape_literal(self, text: str) -> str:
        return text

    def _quote_name(self, name: str) -> str:
        return '"' + name.replace('"', '""') + '"'


def _names(columns: Iterable[Column]) -> Sql[t.Any]:
    return Sql.join(Sql("{}", SqlName(c.name)) for c in columns)


def _row(table: type[Table], row: tuple[t.Any, ...]) -> Sql[t.Any]:
    if len(row) != len(table.columns):
        raise SqlStatementError("a row does not match the columns")
    return Sql("({})", Sql.join(Sql("{}", value) for value in row))


class SqlInsertBuilder[DialectType](BaseSqlBuilder[DialectType]):
    """Inserts the rows in one statement."""

    def build(
        self, table: type[Table], values: Sequence[tuple[t.Any, ...]]
    ) -> Statement[DialectType]:
        if not values:
            raise SqlStatementError("an insert of no rows")
        return self._render(self._compose(table, values))

    def _compose(
        self, table: type[Table], values: Sequence[tuple[t.Any, ...]]
    ) -> Sql[t.Any]:
        return Sql(
            "INSERT INTO {} ({}) VALUES {}",
            SqlName(table.NAME),
            _names(table.columns),
            Sql.join(_row(table, row) for row in values),
        )


class SqlUpsertBuilder[DialectType](BaseSqlBuilder[DialectType]):
    """
    Inserts the row, or updates the one of its key. ``ON CONFLICT``, of
    SQLite and PostgreSQL; MySQL builds its own.
    """

    def build(
        self, table: type[Table], value: tuple[t.Any, ...]
    ) -> Statement[DialectType]:
        keys = [c for c in table.columns if c.is_key]
        others = [c for c in table.columns if not c.is_key]
        if not keys or not others:
            raise SqlStatementError("an upsert needs a key and another column")
        return self._render(self._compose(table, value, keys, others))

    def _compose(
        self,
        table: type[Table],
        value: tuple[t.Any, ...],
        keys: list[Column],
        others: list[Column],
    ) -> Sql[t.Any]:
        return Sql(
            "INSERT INTO {} ({}) VALUES {} ON CONFLICT ({}) DO UPDATE SET {}",
            SqlName(table.NAME),
            _names(table.columns),
            _row(table, value),
            _names(keys),
            Sql.join(
                Sql("{} = excluded.{}", SqlName(c.name), SqlName(c.name))
                for c in others
            ),
        )


class SqlCreateTableBuilder[DialectType](BaseSqlBuilder[DialectType]):
    def build(self, table: type[Table]) -> Statement[DialectType]:
        keys = [c for c in table.columns if c.is_key]
        parts = [
            Sql("{} {}", SqlName(c.name), self._get_type(c)) for c in table.columns
        ]
        if keys:
            parts.append(Sql("PRIMARY KEY ({})", _names(keys)))
        return self._render(
            Sql("CREATE TABLE {} ({})", SqlName(table.NAME), Sql.join(parts))
        )

    def _get_type(self, column: Column) -> Sql[t.Any]:
        if column.type is int:
            return Sql("INTEGER")
        return Sql("TEXT")


class SqlQueriesUnit[DialectType](Unit):
    """
    The builders of a dialect, a backend's in a subclass: each declared
    again where the dialect differs. The defaults are of no use unbound.
    """

    sql: "Slot[SqlTemplateBuilder[DialectType]]"
    dml_insert: "Slot[SqlInsertBuilder[DialectType]]"
    dml_upsert: "Slot[SqlUpsertBuilder[DialectType]]"
    ddl_create_table: "Slot[SqlCreateTableBuilder[DialectType]]"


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

    queries: "Slot[SqlQueriesUnit[DialectType]]"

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
