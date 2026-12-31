"""The addon: the slots of the metrics, the runner; OpenTelemetry a stub."""

import asyncio
import contextlib
import enum
import typing as t
from collections.abc import Awaitable, Callable, Iterator, Mapping

from ingots_stub import PermissionsError, Project, Runner, Unit

type Attrs = Mapping[str, t.Any]

OPERATION_DURATION: t.Final = "ingots.operation.duration"
OPERATION_NAME: t.Final = "ingots.operation.name"
OPERATION_OUTCOME: t.Final = "ingots.operation.outcome"


class OTelOutcome(enum.StrEnum):
    """How a run of an operation ended."""

    OK = "ok"
    FAILED = "failed"
    REFUSED = "refused"
    CANCELLED = "cancelled"


class Meter:
    """A stub of the meter: it keeps what the instruments are told."""

    def __init__(self) -> None:
        self.points: list[tuple[str, float, dict[str, t.Any]]] = []

    def tell(self, name: str, value: float, attrs: Attrs | None) -> None:
        self.points.append((name, value, dict(attrs or {})))


class BoundCounter[AttrsType]:
    def __init__(self, meter: Meter, name: str) -> None:
        self._meter, self._name = meter, name

    @t.overload
    def add(self: "BoundCounter[None]", amount: float) -> None: ...

    @t.overload
    def add(self, amount: float, attrs: AttrsType) -> None: ...

    def add(self, amount: float, attrs: t.Any = None) -> None:
        self._meter.tell(self._name, amount, attrs)


class OTelCounterSlot[AttrsType]:
    @t.overload
    def __init__(self: "OTelCounterSlot[None]", name: str) -> None: ...

    @t.overload
    def __init__(self, name: str, attrs_cls: type[AttrsType]) -> None: ...

    def __init__(self, name: str, attrs_cls: t.Any = None) -> None:
        if attrs_cls is not None:
            _check_attrs(name, attrs_cls)
        self._name = name

    @t.overload
    def __get__(self, obj: None, owner: type) -> t.Self: ...

    @t.overload
    def __get__(self, obj: Unit, owner: type) -> BoundCounter[AttrsType]: ...

    def __get__(self, obj: Unit | None, owner: type) -> "t.Self | BoundCounter[AttrsType]":
        if obj is None:
            return self
        return BoundCounter(t.cast(OTelProject, obj.project).meter, self._name)


def _check_attrs(name: str, attrs_cls: type) -> None:
    for attr, kind in t.get_type_hints(attrs_cls).items():
        is_enum = isinstance(kind, type) and issubclass(kind, enum.StrEnum)
        if not (is_enum or kind is bool or t.get_origin(kind) is t.Literal):
            raise TypeError(f"{name}: {attr!r} is of {kind!r}, of no few values")


class OTelRunner(Runner):
    def __init__(self, meter: Meter) -> None:
        self._meter = meter
        self._refusals: set[int] = set()  # the addon: a WeakSet of the errors

    async def _check(self, name: str, allowed: bool) -> None:
        try:
            await super()._check(name, allowed)
        except BaseException:
            with self._observe(name):
                raise

    async def _run_operation(self, name: str, run: Callable[[], Awaitable[None]]) -> None:
        with self._observe(name):
            await super()._run_operation(name, run)

    @contextlib.contextmanager
    def _observe(self, name: str) -> Iterator[None]:
        outcome = OTelOutcome.OK
        try:
            yield
        except BaseException as error:
            outcome = self._get_outcome(error)
            raise
        finally:
            attrs = {OPERATION_NAME: name, OPERATION_OUTCOME: outcome}
            self._meter.tell(OPERATION_DURATION, 0, attrs)

    def _get_outcome(self, error: BaseException) -> OTelOutcome:
        if isinstance(error, asyncio.CancelledError):
            return OTelOutcome.CANCELLED
        if isinstance(error, PermissionsError) and id(error) not in self._refusals:
            self._refusals.add(id(error))
            return OTelOutcome.REFUSED
        return OTelOutcome.FAILED


class OTelProject(Project):
    def __init__(self) -> None:
        self.meter = Meter()
        self.runner = OTelRunner(self.meter)
