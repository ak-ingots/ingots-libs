"""
What the prototype needs of ingots: the slots and their entities, the units,
the components and their shutdown, the project, the configs as plain typed
attributes.
"""

import typing as t
from collections.abc import Generator


class Entity:
    """Knows its project and parent; the slot sets them before ``__init__``."""

    project: "Project"
    parent: t.Any

    def __init__(self) -> None:
        pass


class SlotsOwner:
    """What owns slots: the project, a unit."""

    project: "Project"


class Slot[EntityType: Entity]:
    """One entity per owner, created on first access."""

    _name: str

    def __init__(self, cls: type[EntityType]) -> None:
        self._cls = cls

    def __set_name__(self, owner: type, name: str) -> None:
        self._name = name

    @t.overload
    def __get__(self, obj: None, owner: type) -> t.Self: ...

    @t.overload
    def __get__(self, obj: SlotsOwner, owner: type) -> EntityType: ...

    def __get__(self, obj: SlotsOwner | None, owner: type) -> t.Self | EntityType:
        if obj is None:
            return self
        key = f"_slot_{self._name}"
        try:
            entity: EntityType = obj.__dict__[key]
        except KeyError:
            entity = self._cls.__new__(self._cls)
            entity.project = obj.project
            entity.parent = obj
            entity.__init__()  # type: ignore[misc]
            obj.__dict__[key] = entity
        return entity


class Unit(SlotsOwner, Entity):
    pass


class Component(Entity):
    """Configured once on the first ``await``, shut down with the project."""

    SHUTDOWN_ORDER: t.ClassVar[int] = 5

    @t.final
    def __await__(self) -> Generator[t.Any, None, t.Self]:
        return self.project.configure(self).__await__()

    async def _configure(self) -> None:
        pass

    async def _shut_down(self) -> None:
        pass


class Configs(Entity):
    """The configs: a typed attribute a config, its default the value here."""


class SettingsUnit(Unit):
    configs = Slot(Configs)


class Project(SlotsOwner):
    settings = Slot(SettingsUnit)

    def __init__(self) -> None:
        self.project = self
        self._configured: list[Component] = []

    async def configure[ComponentType: Component](
        self, component: ComponentType
    ) -> ComponentType:
        if component not in self._configured:
            await component._configure()
            self._configured.append(component)
        return component

    async def shut_down(self) -> None:
        for component in sorted(self._configured, key=lambda c: c.SHUTDOWN_ORDER):
            await component._shut_down()
        self._configured.clear()
