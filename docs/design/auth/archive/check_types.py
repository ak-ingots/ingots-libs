"""
Runs the archive as its actors meet it: the slices cut on the start, the next
ahead; a record and a closed session each in the slice of its moment; an
operator lists the slices and searches one, then the next; a change of the
slicing takes the next slice, of its own size; the oldest slice deleted once
ended, in the log, an auditor never deleting. mypy refuses the lines the
other file marks.
"""

import asyncio
import datetime

import auth_stub
from app import AppProject, DailyProject
from auth_stub import (
    AuthCaller,
    AuthClosedSessionQuery,
    AuthDeleteSliceParameters,
    AuthListActivitiesParameters,
    AuthListClosedSessionsParameters,
    AuthListSessionsParameters,
    AuthListSlicesParameters,
    AuthSessionCloseReason,
    AuthSessionRecord,
    AuthSliceNotDeletableError,
    AuthSliceNotFoundError,
)
from ingots_stub import ROOT, OperationMetadata, OperationPermissionsError, run

UTC = datetime.UTC


def at(year: int, month: int, day: int, hour: int = 0) -> datetime.datetime:
    return datetime.datetime(year, month, day, hour, tzinfo=UTC)


async def main() -> None:
    auth_stub.NOW = at(2026, 12, 31, 12)
    project = AppProject()
    auth = project.auth
    lists = AuthListSlicesParameters()

    # 1.2: the start cuts the slice of now, and the next, the month ending
    await auth.start(auth_stub.NOW)
    slices = await run(auth.activities.slices.op_list, lists, ROOT)
    assert [(s.since, s.until) for s in slices] == [
        (at(2027, 1, 1), at(2027, 2, 1)),
        (at(2026, 12, 1), at(2027, 1, 1)),
    ]
    weeks = await run(auth.sessions.slices.op_list, lists, ROOT)
    assert [(s.since, s.until) for s in weeks] == [(at(2026, 12, 28), at(2027, 1, 4))]

    # 2.3: a record in the slice of its moment, found in the newest begun
    await auth.activities.record(auth.sessions, "s1", "revoke", _metadata())
    found = await run(auth.activities.op_list, AuthListActivitiesParameters(), ROOT)
    assert [(r.who, r.entity_uid) for r in found] == [("root", "s1")]
    slices = await run(auth.activities.slices.op_list, lists, ROOT)
    assert [s.count for s in slices] == [0, 1]

    # 2.1, 2.2: no live session of alice; her closed ones, slice by slice
    auth.storage.sessions["s1"] = AuthSessionRecord(
        uid="s1", profile_uid="alice", opened_at=at(2026, 12, 30)
    )
    await auth.sessions.close("s1", AuthSessionCloseReason.REVOKED, auth_stub.NOW)
    live = AuthListSessionsParameters(profile_uid="alice")
    assert await run(auth.sessions.op_list, live, ROOT) == ()
    further: list[str] = []
    for kept in await run(auth.sessions.slices.op_list, lists, ROOT):
        closed = AuthListClosedSessionsParameters(
            slice_uid=kept.uid, profile_uid="alice"
        )
        found_closed = await run(auth.sessions.op_list_closed, closed, ROOT)
        further.append(f"{kept.uid}: {[s.uid for s in found_closed]}")
    assert further == ["202612280000: ['s1']"]
    try:
        unknown = AuthListClosedSessionsParameters(slice_uid="202001010000")
        await run(auth.sessions.op_list_closed, unknown, ROOT)
    except AuthSliceNotFoundError as error:
        print("no slice:", error)
    else:
        raise AssertionError("a slice of nothing")

    # 1.1: a change of the slicing takes the next slice; the old keep theirs
    archive = auth.activities.slices.get_archive()
    daily = DailyProject().auth.activities.slices.slicing
    weekly = auth.sessions.slices.slicing
    await archive.cut(daily, at(2027, 1, 15))  # in January, a month still
    await archive.cut(daily, at(2027, 2, 1, 5))  # then a day, the next ahead
    await archive.cut(weekly, at(2027, 2, 3, 10))  # then the rest of a week
    bounds = [(s.since.date(), s.until.date()) for s in await archive.get_slices()]
    assert bounds == [
        (datetime.date(2027, 2, 3), datetime.date(2027, 2, 8)),
        (datetime.date(2027, 2, 2), datetime.date(2027, 2, 3)),
        (datetime.date(2027, 2, 1), datetime.date(2027, 2, 2)),
        (datetime.date(2027, 1, 1), datetime.date(2027, 2, 1)),
        (datetime.date(2026, 12, 1), datetime.date(2027, 1, 1)),
    ], bounds

    # 3.2: the oldest deleted once ended, in the log; an auditor never deletes
    december = AuthDeleteSliceParameters(slice_uid="202612010000")
    for refused, when in ((december, at(2026, 12, 31, 12)),):
        auth_stub.NOW = when
        try:
            await run(auth.activities.slices.op_delete, refused, ROOT)
        except AuthSliceNotDeletableError as error:
            print("not ended:", error)
        else:
            raise AssertionError("a slice of now deleted")
    auth_stub.NOW = at(2027, 2, 10)
    unit = auth.activities.slices
    auditor = AuthCaller(  # auth.activities.grp_auditors
        uid="aud",
        session_uid="s9",
        permissions=unit.permissions(unit.Flags.CAN_LIST),
    )
    await run(auth.activities.slices.op_list, lists, auditor)
    try:
        await run(auth.activities.slices.op_delete, december, auditor)
    except OperationPermissionsError as error:
        print("refused:", error)
    else:
        raise AssertionError("an auditor deleted a slice")
    february = AuthDeleteSliceParameters(slice_uid="202702010000")
    try:
        await run(auth.activities.slices.op_delete, february, ROOT)
    except AuthSliceNotDeletableError as error:
        print("not the oldest:", error)
    else:
        raise AssertionError("a slice of the middle deleted")
    deleted = await run(auth.activities.slices.op_delete, december, ROOT)
    assert (deleted.uid, deleted.count) == ("202612010000", 1)
    newest = await run(auth.activities.op_list, AuthListActivitiesParameters(), ROOT)
    assert [(r.action, r.entity_uid) for r in newest] == [("delete", "202612010000")]
    assert await auth.sessions.slices.get_archive().find(None, AuthClosedSessionQuery())


def _metadata() -> OperationMetadata:
    return OperationMetadata(caller=ROOT)


asyncio.run(main())
