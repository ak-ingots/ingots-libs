"""
The archive of ingot-auth, cut down to what its consumers touch, in memory:
the log and the closed sessions kept in slices, each of its bounds, kept in
a registry; the slicing a strategy the application picks, a change of it
taking the next slice; the slices cut by the storage itself, ahead; an
operator lists them, searches one, the newest first, then the next, deletes the
oldest that ended.
"""

import abc
import dataclasses
import datetime
import enum
import typing as t
from ingots_stub import (
    BaseOperation,
    Caller,
    Entity,
    Factory,
    OperationMetadata,
    OperationsOwner,
    PermissionFlags,
    Permissions,
    PermissionsSlot,
    Project,
    Slot,
    Unit,
)

UTC = datetime.UTC


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthCaller(Caller):
    session_uid: str


# the slicing, the strategy of 1.1


class BaseAuthSlicing(Entity):
    """
    The period of a slice: the one that holds a moment, its start and end in
    UTC, aligned on the calendar; the archive cuts a slice of it, from the
    end of the last one if that is later, so that a change of the strategy
    takes the next slice, a part of a period the first.
    """

    @t.final
    def get_period(
        self, when: datetime.datetime
    ) -> tuple[datetime.datetime, datetime.datetime]:
        start = self._get_start(when.astimezone(UTC))
        return start, self._get_end(start)

    @abc.abstractmethod
    def _get_start(self, when: datetime.datetime) -> datetime.datetime:
        raise NotImplementedError

    @abc.abstractmethod
    def _get_end(self, start: datetime.datetime) -> datetime.datetime:
        raise NotImplementedError


def _day(when: datetime.datetime) -> datetime.datetime:
    return datetime.datetime(when.year, when.month, when.day, tzinfo=UTC)


class AuthDailySlicing(BaseAuthSlicing):
    @t.override
    def _get_start(self, when: datetime.datetime) -> datetime.datetime:
        return _day(when)

    @t.override
    def _get_end(self, start: datetime.datetime) -> datetime.datetime:
        return start + datetime.timedelta(days=1)


class AuthWeeklySlicing(BaseAuthSlicing):
    """ISO weeks, from Monday: a week of two years is one slice."""

    @t.override
    def _get_start(self, when: datetime.datetime) -> datetime.datetime:
        return _day(when) - datetime.timedelta(days=when.weekday())

    @t.override
    def _get_end(self, start: datetime.datetime) -> datetime.datetime:
        return start + datetime.timedelta(weeks=1)


class AuthMonthlySlicing(BaseAuthSlicing):
    @t.override
    def _get_start(self, when: datetime.datetime) -> datetime.datetime:
        return datetime.datetime(when.year, when.month, 1, tzinfo=UTC)

    @t.override
    def _get_end(self, start: datetime.datetime) -> datetime.datetime:
        year, month = divmod(start.month, 12)
        return datetime.datetime(start.year + year, month + 1, 1, tzinfo=UTC)


class AuthYearlySlicing(BaseAuthSlicing):
    @t.override
    def _get_start(self, when: datetime.datetime) -> datetime.datetime:
        return datetime.datetime(when.year, 1, 1, tzinfo=UTC)

    @t.override
    def _get_end(self, start: datetime.datetime) -> datetime.datetime:
        return datetime.datetime(start.year + 1, 1, 1, tzinfo=UTC)


# the archive: the facade of the core and the hooks of a storage, 1.2


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthSlice:
    """
    A slice of an archive: its uid, of its start, ``20261201``; its bounds,
    ``since`` in, ``until`` out; how many records, approximate where the
    storage counts so; where the storage keeps it, for an export by its tools.
    """

    uid: str
    since: datetime.datetime
    until: datetime.datetime
    count: int
    location: str


class BaseAuthArchiveStorage[RecordType, QueryType](Entity):
    """
    The facade of an archive: it cuts the slices, ahead, and tells a storage
    which one a record goes to; a storage keeps them by its hooks, a slice a
    collection, a partition of a table, a list. The registry of the slices is
    the truth of their bounds, never their names. A query is data, a
    dataclass, so that a storage turns it into its own: a filter of MongoDB,
    a ``WHERE`` of SQL.
    """

    # the next slice cut once the last ends sooner, AUTH_ARCHIVE_AHEAD
    AHEAD: t.ClassVar = datetime.timedelta(days=1)

    @t.final
    async def cut(self, slicing: BaseAuthSlicing, now: datetime.datetime) -> None:
        """
        Cuts the slice of now and the next if the last ends within
        :attr:`AHEAD`; never in a transaction of a caller, so that a write
        finds its slice there before its transaction starts. On a start and
        on a write; a slice cut by another process at once is taken.
        """
        await self._get_slice(slicing, now)
        last = (await self.get_slices())[0]
        if last.until - now <= self.AHEAD:
            await self._get_slice(slicing, last.until)

    @t.final
    async def get_slices(self) -> tuple[AuthSlice, ...]:
        """The slices, the newest first."""
        slices = await self._get_slices()
        return tuple(sorted(slices, key=lambda kept: kept.since, reverse=True))

    @t.final
    async def get_slice(self, uid: str | None) -> AuthSlice:
        """A slice by its uid; none, the newest that began."""
        for kept in await self.get_slices():
            if uid == kept.uid or uid is None and kept.since <= self._now():
                return kept
        raise AuthSliceNotFoundError(uid)

    @t.final
    async def append(
        self,
        slicing: BaseAuthSlicing,
        when: datetime.datetime,
        record: RecordType,
    ) -> None:
        """
        Into the slice of its moment: one cut ahead, or, after a pause longer
        than a slice, cut now, the one case a transaction may meet a slice
        it did not see begin, retried by its caller.
        """
        await self._append(await self._get_slice(slicing, when), record)

    @t.final
    async def find(self, uid: str | None, query: QueryType) -> tuple[RecordType, ...]:
        """What matches in one slice, the newest first: the next is asked."""
        return await self._find(await self.get_slice(uid), query)

    @t.final
    async def delete(self, uid: str) -> AuthSlice:
        """
        The oldest slice, ended: its records gone, a cold copy the operator's.

        :raises AuthSliceNotDeletableError: not the oldest, or not ended.
        """
        slices = await self.get_slices()
        oldest = slices[-1]
        if uid != oldest.uid or oldest.until > self._now():
            raise AuthSliceNotDeletableError(uid)
        await self._delete(oldest)
        return oldest

    async def _get_slice(
        self, slicing: BaseAuthSlicing, when: datetime.datetime
    ) -> AuthSlice:
        for kept in await self._get_slices():
            if kept.since <= when < kept.until:
                return kept
        since, until = slicing.get_period(when)
        later = [s.until for s in await self._get_slices() if s.until <= when]
        since = max([since, *later])
        uid = since.strftime("%Y%m%d%H%M")
        await self._add_slice(uid, since, until)  # taken if cut meanwhile
        return await self._get_slice(slicing, when)

    def _now(self) -> datetime.datetime:
        return NOW

    # the hooks of a storage

    @abc.abstractmethod
    async def _get_slices(self) -> tuple[AuthSlice, ...]:
        raise NotImplementedError

    @abc.abstractmethod
    async def _add_slice(
        self, uid: str, since: datetime.datetime, until: datetime.datetime
    ) -> None:
        """Never in the transaction of a caller; one of its start there, nothing."""
        raise NotImplementedError

    @abc.abstractmethod
    async def _append(self, kept: AuthSlice, record: RecordType) -> None:
        raise NotImplementedError

    @abc.abstractmethod
    async def _find(self, kept: AuthSlice, query: QueryType) -> tuple[RecordType, ...]:
        raise NotImplementedError

    @abc.abstractmethod
    async def _delete(self, kept: AuthSlice) -> None:
        raise NotImplementedError


NOW = datetime.datetime(2026, 12, 31, 12, tzinfo=UTC)  # a clock


class AuthSliceNotFoundError(LookupError):
    pass


class AuthSliceNotDeletableError(ValueError):
    pass


class BaseAuthMemoryArchiveStorage[RecordType, QueryType](
    BaseAuthArchiveStorage[RecordType, QueryType]
):
    """A list a slice, the newest record last; a storage of MongoDB a collection."""

    def __init__(self) -> None:
        super().__init__()
        self._slices: dict[str, tuple[AuthSlice, list[RecordType]]] = {}

    @t.override
    async def _get_slices(self) -> tuple[AuthSlice, ...]:
        return tuple(
            dataclasses.replace(kept, count=len(records))
            for kept, records in self._slices.values()
        )

    @t.override
    async def _add_slice(
        self, uid: str, since: datetime.datetime, until: datetime.datetime
    ) -> None:
        kept = AuthSlice(uid=uid, since=since, until=until, count=0, location="memory")
        self._slices.setdefault(uid, (kept, []))

    @t.override
    async def _append(self, kept: AuthSlice, record: RecordType) -> None:
        self._slices[kept.uid][1].append(record)

    @t.override
    async def _find(self, kept: AuthSlice, query: QueryType) -> tuple[RecordType, ...]:
        records = reversed(self._slices[kept.uid][1])
        found = tuple(r for r in records if self._match(r, query))
        return found[: self._get_limit(query)]

    @t.override
    async def _delete(self, kept: AuthSlice) -> None:
        del self._slices[kept.uid]

    @abc.abstractmethod
    def _match(self, record: RecordType, query: QueryType) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    def _get_limit(self, query: QueryType) -> int:
        raise NotImplementedError


# the records


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthActivityRecord:
    who: str
    action: str
    entity_type: str
    entity_uid: str
    when: datetime.datetime


class AuthSessionCloseReason(enum.StrEnum):
    SIGNED_OUT = "signed_out"
    REVOKED = "revoked"
    EXPIRED_IDLE = "expired_idle"


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthSessionRecord:
    uid: str
    profile_uid: str
    opened_at: datetime.datetime
    closed_at: datetime.datetime | None = None
    close_reason: AuthSessionCloseReason | None = None


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthActivityQuery:
    entity_uid: str | None = None
    who: str | None = None
    limit: int = 100


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthClosedSessionQuery:
    profile_uid: str | None = None
    limit: int = 100


class AuthMemoryActivitiesStorage(
    BaseAuthMemoryArchiveStorage[AuthActivityRecord, AuthActivityQuery]
):
    @t.override
    def _match(self, record: AuthActivityRecord, query: AuthActivityQuery) -> bool:
        return query.entity_uid in (None, record.entity_uid) and (
            query.who in (None, record.who)
        )

    @t.override
    def _get_limit(self, query: AuthActivityQuery) -> int:
        return query.limit


class AuthMemoryClosedSessionsStorage(
    BaseAuthMemoryArchiveStorage[AuthSessionRecord, AuthClosedSessionQuery]
):
    @t.override
    def _match(self, record: AuthSessionRecord, query: AuthClosedSessionQuery) -> bool:
        return query.profile_uid in (None, record.profile_uid)

    @t.override
    def _get_limit(self, query: AuthClosedSessionQuery) -> int:
        return query.limit


class AuthStorage(Unit):
    """The open sessions, hot, by their uid; the archives, in slices."""

    def __init__(self) -> None:
        super().__init__()
        self.sessions: dict[str, AuthSessionRecord] = {}

    activities = Slot(AuthMemoryActivitiesStorage)
    closed_sessions = Slot(AuthMemoryClosedSessionsStorage)


# the slices of an archive, a unit of the tree, 1.1, 1.3, 3.2


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthListSlicesParameters:
    pass


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthDeleteSliceParameters:
    slice_uid: str


class AuthListSlicesOperation(
    BaseOperation[AuthListSlicesParameters, tuple[AuthSlice, ...]]
):
    parent: "BaseAuthSlicesUnit"

    @t.override
    def _get_permissions(self) -> Permissions:
        return self.parent.permissions(self.parent.Flags.CAN_LIST)

    @t.override
    async def _run(
        self, parameters: AuthListSlicesParameters, metadata: OperationMetadata
    ) -> tuple[AuthSlice, ...]:
        return await self.parent.get_archive().get_slices()


class AuthDeleteSliceOperation(BaseOperation[AuthDeleteSliceParameters, AuthSlice]):
    """Deletes the oldest slice, ended; recorded in the log, its bounds told."""

    parent: "BaseAuthSlicesUnit"

    @t.override
    def _get_permissions(self) -> Permissions:
        return self.parent.permissions(self.parent.Flags.CAN_DELETE)

    @t.override
    async def _run(
        self, parameters: AuthDeleteSliceParameters, metadata: OperationMetadata
    ) -> AuthSlice:
        deleted = await self.parent.get_archive().delete(parameters.slice_uid)
        await self.parent.get_auth().activities.record(
            self.parent, deleted.uid, "delete", metadata
        )
        return deleted


class BaseAuthSlicesUnit(OperationsOwner, Unit):
    """
    ``auth.activities.slices``, ``auth.sessions.slices``: the slices of an
    archive, its slicing, their list and the deletion of the oldest, a domain
    of permissions of its own: ``CAN_DELETE`` granted by no group of the core.
    """

    class Flags(PermissionFlags):
        CAN_LIST = 1 << 0
        CAN_DELETE = 1 << 1

    permissions = PermissionsSlot(Flags)
    # none by default, the application picks one, as in ingot-auth
    slicing = Slot(BaseAuthSlicing)  # type: ignore[type-abstract]

    op_list = Factory(AuthListSlicesOperation)
    op_delete = Factory(AuthDeleteSliceOperation)

    @abc.abstractmethod
    def get_archive(self) -> BaseAuthArchiveStorage[t.Any, t.Any]:
        raise NotImplementedError

    @abc.abstractmethod
    def get_auth(self) -> "AuthUnit":
        raise NotImplementedError


class AuthActivitySlicesUnit(BaseAuthSlicesUnit):
    parent: "AuthActivitiesUnit"

    @t.override
    def get_archive(self) -> "AuthMemoryActivitiesStorage":
        return self.get_auth().storage.activities

    @t.override
    def get_auth(self) -> "AuthUnit":
        return self.parent.parent


class AuthSessionSlicesUnit(BaseAuthSlicesUnit):
    parent: "AuthSessionsUnit"

    @t.override
    def get_archive(self) -> "AuthMemoryClosedSessionsStorage":
        return self.get_auth().storage.closed_sessions

    @t.override
    def get_auth(self) -> "AuthUnit":
        return self.parent.parent


# the records of the archives, by a slice, 2.x


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthListActivitiesParameters:
    """In one slice, the newest that began if none; the newest first."""

    slice_uid: str | None = None
    entity_uid: str | None = None
    who: str | None = None
    limit: int = 100


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthListSessionsParameters:
    """The open sessions of a profile: the live ones."""

    profile_uid: str


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthListClosedSessionsParameters:
    """In one slice of the archive, the latest closed first."""

    slice_uid: str | None = None
    profile_uid: str | None = None
    limit: int = 100


class AuthListActivitiesOperation(
    BaseOperation[AuthListActivitiesParameters, tuple[AuthActivityRecord, ...]]
):
    parent: "AuthActivitiesUnit"

    @t.override
    def _get_permissions(self) -> Permissions:
        return self.parent.permissions(self.parent.Flags.CAN_READ)

    @t.override
    async def _run(
        self, parameters: AuthListActivitiesParameters, metadata: OperationMetadata
    ) -> tuple[AuthActivityRecord, ...]:
        query = AuthActivityQuery(
            entity_uid=parameters.entity_uid,
            who=parameters.who,
            limit=parameters.limit,
        )
        archive = self.parent.slices.get_archive()
        return await archive.find(parameters.slice_uid, query)


class AuthListSessionsOperation(
    BaseOperation[AuthListSessionsParameters, tuple[AuthSessionRecord, ...]]
):
    parent: "AuthSessionsUnit"

    @t.override
    def _get_permissions(self) -> Permissions:
        return self.parent.permissions(self.parent.Flags.CAN_LIST)

    @t.override
    async def _run(
        self, parameters: AuthListSessionsParameters, metadata: OperationMetadata
    ) -> tuple[AuthSessionRecord, ...]:
        storage = self.parent.parent.storage
        return tuple(
            s
            for s in storage.sessions.values()
            if s.profile_uid == parameters.profile_uid
        )


class AuthListClosedSessionsOperation(
    BaseOperation[AuthListClosedSessionsParameters, tuple[AuthSessionRecord, ...]]
):
    parent: "AuthSessionsUnit"

    @t.override
    def _get_permissions(self) -> Permissions:
        return self.parent.permissions(self.parent.Flags.CAN_LIST)

    @t.override
    async def _run(
        self,
        parameters: AuthListClosedSessionsParameters,
        metadata: OperationMetadata,
    ) -> tuple[AuthSessionRecord, ...]:
        query = AuthClosedSessionQuery(
            profile_uid=parameters.profile_uid, limit=parameters.limit
        )
        archive = self.parent.slices.get_archive()
        return await archive.find(parameters.slice_uid, query)


class AuthActivitiesUnit(OperationsOwner, Unit):
    class Flags(PermissionFlags):
        CAN_READ = 1 << 0

    parent: "AuthUnit"
    permissions = PermissionsSlot(Flags)
    slices = Slot(AuthActivitySlicesUnit)

    op_list = Factory(AuthListActivitiesOperation)

    @t.final
    async def record(
        self, unit: Unit, entity_uid: str, action: str, metadata: OperationMetadata
    ) -> None:
        record = AuthActivityRecord(
            who=metadata.caller.uid,
            action=action,
            entity_type=unit.full_name,
            entity_uid=entity_uid,
            when=NOW,
        )
        slices = self.slices
        await slices.get_archive().append(slices.slicing, record.when, record)


class AuthSessionsUnit(OperationsOwner, Unit):
    class Flags(PermissionFlags):
        CAN_LIST = 1 << 2

    parent: "AuthUnit"
    permissions = PermissionsSlot(Flags)
    slices = Slot(AuthSessionSlicesUnit)

    op_list = Factory(AuthListSessionsOperation)
    op_list_closed = Factory(AuthListClosedSessionsOperation)

    @t.final
    async def close(
        self,
        uid: str,
        reason: AuthSessionCloseReason,
        when: datetime.datetime,
    ) -> None:
        """Moves the session from the hot ones into the slice of its closing."""
        session = self.parent.storage.sessions.pop(uid)
        closed = dataclasses.replace(session, closed_at=when, close_reason=reason)
        slices = self.slices
        await slices.get_archive().append(slices.slicing, when, closed)


class AuthUnit(Unit):
    storage = Slot(AuthStorage)
    sessions = Slot(AuthSessionsUnit)
    activities = Slot(AuthActivitiesUnit)

    async def start(self, now: datetime.datetime) -> None:
        """The start of a process: the slices of now, and the next ahead."""
        for slices in (self.activities.slices, self.sessions.slices):
            await slices.get_archive().cut(slices.slicing, now)


class AuthProject(Project):
    auth = Slot(AuthUnit)
