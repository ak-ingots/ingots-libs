"""
Runs the stories: a unit tells its metrics; an attribute of any value is
refused when its class is created; an operation refused is told so once, the
one that ran it as failed; a cancellation is no failure.
"""

import asyncio
import typing as t

from app import AppProject, pay
from ingot_otel import OPERATION_NAME, OPERATION_OUTCOME, OTelCounterSlot, OTelOutcome
from ingots_stub import PermissionsError


async def nothing() -> None: ...


async def cancelled() -> None:
    raise asyncio.CancelledError


async def main() -> None:
    project = AppProject()
    pay(project.shop)
    assert project.meter.points == [
        ("shop.opened", 1, {}),
        ("shop.payments", 1, {"method": "card", "is_first": True}),
    ]
    project.meter.points.clear()

    runner = project.runner
    await runner.run("shop.ping", nothing)
    try:
        await runner.run("shop.checkout", lambda: runner.run("shop.pay", nothing, allowed=False))
    except PermissionsError:
        pass
    try:
        await runner.run("shop.sleep", cancelled)
    except asyncio.CancelledError:
        pass
    told = [(attrs[OPERATION_NAME], attrs[OPERATION_OUTCOME]) for _, _, attrs in project.meter.points]
    assert told == [
        ("shop.ping", OTelOutcome.OK),
        ("shop.pay", OTelOutcome.REFUSED),
        ("shop.checkout", OTelOutcome.FAILED),
        ("shop.sleep", OTelOutcome.CANCELLED),
    ]

    class ByUserOTelAttrs(t.TypedDict):
        user_uid: str

    try:
        OTelCounterSlot("shop.payments", ByUserOTelAttrs)
    except TypeError:
        pass
    else:
        raise AssertionError("a series for each user")


asyncio.run(main())
