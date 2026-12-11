"""
What the prototype needs of ingot-sql: the names, a template that takes them,
and the schema. One dialect, SQLite: dialects, and the builders, are the
business of the design of sql-layer.
"""

import dataclasses
import typing as t
from collections.abc import Callable, Iterator

from ingots_stub import Entity, Project, Slot, Unit


class SqlStatementError(Exception):
    pass


class BaseSqlName:
    """What a template puts into its text, quoted."""

    def get_name(self) -> str:
        raise NotImplementedError


class SqlName(BaseSqlName):
    """A name as it is: by hand, of no schema, and the base of the columns'."""

    def __init__(self, name: str) -> None:
        self._name = name

    @t.override
    def get_name(self) -> str:
        return self._name


# not `class SqlForeignKey[...]`: the parameter would be inferred covariant, and
# a method given two tables would settle on their common base
TableType = t.TypeVar("TableType", bound="SqlTable")
SelfType = t.TypeVar("SelfType", bound="SqlTable")


class BoundSqlColumn(SqlName):
    """A column of a table: what a statement takes."""

    def __init__(self, name: str, table: "SqlTable") -> None:
        super().__init__(name)
        self._table = table

    def get_table(self) -> "SqlTable":
        return self._table

    @t.override
    def __eq__(self, other: object) -> bool:
        """Bound anew at each access, equal by its table and name."""
        if type(other) is not type(self):
            return NotImplemented
        return other._table is self._table and other._name == self._name

    @t.override
    def __hash__(self) -> int:
        return hash((self._table, self._name))


class SqlForeignKey(t.Generic[TableType]):
    """The columns of a table referring to the key of another, or of its own."""

    def __init__(self, references: type[TableType], *columns: BoundSqlColumn) -> None:
        self._references = references
        self._columns = columns

    def get_references(self) -> type[TableType]:
        return self._references

    def get_columns(self) -> tuple[BoundSqlColumn, ...]:
        return self._columns


def sql_foreign_key(
    method: Callable[[SelfType], SqlForeignKey[TableType]],
) -> Callable[[SelfType], SqlForeignKey[TableType]]:
    """Marks a method of a table, for its space to check what it refers to."""
    setattr(method, "tbl_foreign_key", True)
    return method


class SqlColumn:
    """
    A column as a table declares it: on the class of the table the column
    itself, on a table a :class:`BoundSqlColumn`.
    """

    def __init__(self, name: str) -> None:
        self._name = name

    @t.overload
    def __get__(self, table: None, owner: type) -> t.Self: ...

    @t.overload
    def __get__(self, table: "SqlTable", owner: type) -> BoundSqlColumn: ...

    def __get__(
        self, table: "SqlTable | None", owner: type
    ) -> "t.Self | BoundSqlColumn":
        if table is None:
            return self
        return BoundSqlColumn(self._name, table)

    def __set__(self, table: "SqlTable", value: t.Never) -> None:
        """Read only: a table is shared by all who query it."""
        raise AttributeError(f"{table.tbl_name}: a column is read only")


class SqlTable(BaseSqlName):
    """
    A table as the database has it: its name and its columns, a class
    attribute each.
    """

    tbl_name: t.ClassVar[str]
    _tbl_columns: t.ClassVar[tuple[SqlColumn, ...]] = ()
    _tbl_foreign_keys: t.ClassVar[tuple[str, ...]] = ()

    @t.override
    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        cls._tbl_columns = _collect_columns(cls)
        cls._tbl_foreign_keys = _collect_foreign_keys(cls)

    @t.override
    def get_name(self) -> str:
        return self.tbl_name

    def list_columns(self) -> Iterator[BoundSqlColumn]:
        """The columns of the table, bound, in the order of their declaration."""
        for column in self._tbl_columns:
            yield column.__get__(self, type(self))

    def get_pk(self) -> tuple[BoundSqlColumn, ...]:
        """The columns of the key, none by default."""
        return ()

    def list_foreign_keys(self) -> Iterator[SqlForeignKey[t.Any]]:
        for name in self._tbl_foreign_keys:
            yield getattr(self, name)()


def _collect_columns(cls: type[SqlTable]) -> tuple[SqlColumn, ...]:
    attrs: dict[str, object] = {}
    for base in reversed(cls.__mro__):
        attrs.update(vars(base))
    columns = {k: v for k, v in attrs.items() if isinstance(v, SqlColumn)}
    for name in columns:
        if name.startswith("tbl_"):
            raise TypeError(f"{cls.__qualname__}.{name}: tbl_ is of the table")
    return tuple(columns.values())


def _collect_foreign_keys(cls: type[SqlTable]) -> tuple[str, ...]:
    # through the bases: a method declared again keeps the mark of its parent
    marked = {
        name: None
        for base in reversed(cls.__mro__)
        for name, value in vars(base).items()
        if getattr(value, "tbl_foreign_key", False)
    }
    return tuple(marked)


class SqlShardedTable(SqlTable):
    """
    Many tables of one shape, a shard each. The one of a space, of no shard,
    tells the shape and the name they start with, and is no name itself.
    """

    def __init__(self, shard: str | None = None) -> None:
        self._shard = shard

    @t.override
    def get_name(self) -> str:
        if self._shard is None:
            raise SqlStatementError(f"{self.tbl_name}: of no shard")
        return f"{self.tbl_name}_{self._shard}"

    @t.final
    def get_shard(self, key: str) -> t.Self:
        """The table of a shard, of the same class."""
        return type(self)(key)


class SqlSpace(Entity):
    """
    The tables of one addon, plain attributes: an app patches them. Closed:
    a reference of one of them is to one of them.
    """

    @t.override
    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        _check_references(cls)


def _check_references(cls: type[SqlSpace]) -> None:
    tables = [
        value
        for name in dir(cls)
        if isinstance(value := getattr(cls, name, None), SqlTable)
    ]
    for table in tables:
        for key in table.list_foreign_keys():
            references = key.get_references()
            referred = [o for o in tables if isinstance(o, references)]
            if not referred:
                raise TypeError(
                    f"{cls.__qualname__}: {table.tbl_name} refers to "
                    f"{references.__qualname__}, not a table of the space"
                )
            columns = key.get_columns()
            if not columns or len(columns) != len(referred[0].get_pk()):
                raise TypeError(
                    f"{cls.__qualname__}: {table.tbl_name} does not refer to "
                    f"the whole key of {referred[0].tbl_name}"
                )


class SqlSchemaUnit(Unit):
    """The spaces of the project, a slot each."""


@dataclasses.dataclass(frozen=True)
class Statement:
    text: str
    values: tuple[t.Any, ...] = dataclasses.field(default=(), repr=False)


type SqlValue = str | int | float | bytes | None


class SqliteTemplate:
    def __init__(self, text: t.LiteralString) -> None:
        self._parts = tuple(text.split("{}"))

    def build(self, *params: SqlValue | BaseSqlName) -> Statement:
        if len(params) != len(self._parts) - 1:
            raise SqlStatementError("the params do not match the placeholders")
        text = [self._parts[0]]
        values: list[t.Any] = []
        for param, part in zip(params, self._parts[1:]):
            if isinstance(param, BaseSqlName):
                text.append('"' + param.get_name().replace('"', '""') + '"')
            else:
                text.append("?")
                values.append(param)
            text.append(part)
        return Statement("".join(text), tuple(values))


class SqlUnit(Unit):
    schema = Slot(SqlSchemaUnit)


class SqlProject(Project):
    sql = Slot(SqlUnit)
