"""The lines mypy refuses: what an operator, an application cannot get wrong."""

from auth_stub import (
    AuthClosedSessionQuery,
    AuthDeleteSliceParameters,
    AuthListActivitiesParameters,
    AuthListSlicesParameters,
    AuthUnit,
)
from ingots_stub import ROOT, run


async def operate(auth: AuthUnit) -> None:
    AuthListActivitiesParameters(slice_uid=202612010000)  # error: a uid a string
    AuthDeleteSliceParameters()  # error: which slice
    slices = await run(auth.activities.slices.op_list, AuthListSlicesParameters(), ROOT)
    slices[0].count = 0  # error: a slice told, not changed
    archive = auth.activities.slices.get_archive()
    await archive.find(None, AuthClosedSessionQuery())  # error: of another archive
