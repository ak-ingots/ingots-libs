"""What the prototype needs of ingots: a runner of two steps, a unit."""

from collections.abc import Awaitable, Callable


class PermissionsError(Exception):
    """The caller may not run the operation."""


class Unit:
    def __init__(self, project: "Project") -> None:
        self.project = project


class Project:
    pass


class Runner:
    """The flow of a run is one: a subclass surrounds its two steps."""

    async def run(self, name: str, run: Callable[[], Awaitable[None]], allowed: bool = True) -> None:
        await self._check(name, allowed)
        await self._run_operation(name, run)

    async def _check(self, name: str, allowed: bool) -> None:
        if not allowed:
            raise PermissionsError(name)

    async def _run_operation(self, name: str, run: Callable[[], Awaitable[None]]) -> None:
        await run()
