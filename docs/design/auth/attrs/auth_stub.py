"""
The attributes of the auth, code, cut down; no registry. An attribute is a
unit of a module of its own, autonomous: its value a scalar of a kind, its
purpose, its check, its description in the metadata. Where it is bound, by a
slot, is its place, and its full name its domain: ``auth.profiles.avatar``,
``auth.sign_up.context.device``.

- ``ingot_auth/attrs.py``: :class:`BaseAuthAttrUnit`, what every one has.
- ``ingot_auth/contexts/``: :class:`BaseContext`, a container of the
  attributes a client gives a flow, made by a factory on each request, its
  attributes holding the values of that request, a derived one computed
  from the others; ``contexts/attrs/`` those of the auth, the device, the
  locale, the IP, the country of the IP.
- ``ingot_auth/sign_up/contexts.py``, ``sign_in/contexts.py``: the
  containers of the flows; ``methods/<name>/contexts.py``, of a step of a
  method that asks more.
- ``ingot_auth/profiles/``: the attributes of a profile, one manager each,
  its value in the document of the profile, its management an API of its
  own: the flags of its domain, its operations, its policies, its event;
  ``profiles/attrs/`` the catalogue, the name to show and the avatar,
  bound by an application that wants them.
"""

import abc
import dataclasses
import datetime
import enum
import types
import typing as t
from collections.abc import Mapping

from ingots_stub import (
    BaseOperation,
    BoundFactories,
    BoundFactory,
    Caller,
    Entity,
    EventsUnit,
    Factories,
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

# == ingot_auth/attrs.py ======================================================

# the kinds of a value: a scalar a backend keeps natively, a field of a
# document of MongoDB, a column of SQL, so that it is queried as itself
type AttrValue = str | int | bool | datetime.date
KINDS: t.Final = (str, int, bool, datetime.date)


class AttrPurpose(enum.StrEnum):
    """Why a value is collected: the categories of a consent of a client."""

    NECESSARY = "necessary"
    FUNCTIONAL = "functional"
    ANALYTICS = "analytics"
    MARKETING = "marketing"


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthAttrInfo:
    """An attribute as a client sees it in the metadata."""

    name: str
    kind: str
    purpose: AttrPurpose


class AuthAttrInvalidError(ValueError):
    args: tuple[str, str]  # the attribute, what is wrong


class BaseAuthAttrUnit[ValueType: (str, int, bool, datetime.date)](Unit):
    """
    An attribute: a value of its kind, the parameter of its class, read
    once at its creation; its purpose; its check, :meth:`_check`, of the
    value alone, a policy of the project being an operation of its place;
    its domain, its full name, where it is bound.
    """

    PURPOSE: t.ClassVar[AttrPurpose]
    _kind: t.ClassVar[type]

    def __init_subclass__(cls, **kwargs: t.Any) -> None:
        super().__init_subclass__(**kwargs)
        for base in types.get_original_bases(cls):
            for arg in t.get_args(base):
                if arg in KINDS:
                    cls._kind = arg

    @t.final
    def describe(self) -> AuthAttrInfo:
        return AuthAttrInfo(
            name=self.full_name, kind=self._kind.__name__, purpose=self.PURPOSE
        )

    @t.final
    def take(self, value: object) -> ValueType:
        """
        A value from outside, untyped, as one of its kind, checked.

        :raises AuthAttrInvalidError: of another kind, or refused.
        """
        # a bool is an int to isinstance, a datetime a date: the exact type
        if type(value) is not self._kind:
            raise AuthAttrInvalidError(self.full_name, f"not {self._kind.__name__}")
        taken = t.cast(ValueType, value)
        if not self._check(taken):
            raise AuthAttrInvalidError(self.full_name, "refused by its check")
        return taken

    def _check(self, value: ValueType) -> bool:
        return True


# == ingot_auth/contexts/ =====================================================


class AttrSource(enum.StrEnum):
    CLIENT = "client"
    TRANSPORT = "transport"
    DERIVED = "derived"  # by the attribute, from the others of its context


class BaseAuthContextAttrUnit[ValueType: (str, int, bool, datetime.date)](
    BaseAuthAttrUnit[ValueType]
):
    """
    An attribute of a context: the value of a request, of its source, none
    if not given; one that must be given extends
    :class:`BaseAuthRequiredAttrUnit`.
    """

    SOURCE: t.ClassVar[AttrSource] = AttrSource.CLIENT

    def __init__(self) -> None:
        self._value: ValueType | None = None

    @property
    def value(self) -> ValueType | None:
        return self._value

    @t.final
    def _load(self, value: ValueType) -> None:
        self._value = value


class BaseAuthRequiredAttrUnit[ValueType: (str, int, bool, datetime.date)](
    BaseAuthContextAttrUnit[ValueType]
):
    """An attribute a request must give: necessary, no consent dropping it."""

    PURPOSE = AttrPurpose.NECESSARY

    @property
    @t.override
    def value(self) -> ValueType:
        # a context is made by its factory, which refuses one not given
        return t.cast(ValueType, self._value)


class BaseAuthDerivedAttrUnit[ValueType: (str, int, bool, datetime.date)](
    BaseAuthContextAttrUnit[ValueType]
):
    """
    An attribute computed from the others of its context, once they are
    taken, by :meth:`_derive`: its context, its parent, narrowed by its
    annotation, so that mypy checks what it reads.
    """

    SOURCE = AttrSource.DERIVED

    @abc.abstractmethod
    def _derive(self) -> ValueType | None:
        raise NotImplementedError


class BaseContext(Unit):
    """
    A container of the attributes a client gives a place: its slots, each
    an attribute, its domain the place and its name. Made by its factory on
    each request, the values in its attributes.
    """

    @t.final
    def get_attrs(self) -> tuple[BaseAuthContextAttrUnit[t.Any], ...]:
        return _find_attrs(self, BaseAuthContextAttrUnit)

    @t.final
    def get_values(self, *purposes: AttrPurpose) -> dict[str, AttrValue]:
        """The values given, of the purposes, by the names of the attributes."""
        return {
            attr.name: attr.value
            for attr in self.get_attrs()
            if attr.PURPOSE in purposes and attr.value is not None
        }


def _find_attrs(owner: Unit, kind: type) -> tuple[t.Any, ...]:
    """The attributes in the slots of a unit, of its class and bases."""
    # a base of attributes is abstract: no type[T] takes it, the callers type it
    names = dict.fromkeys(
        name
        for cls in reversed(type(owner).__mro__)
        for name, slot in vars(cls).items()
        if isinstance(slot, Slot) and issubclass(slot.cls, kind)
    )
    return tuple(getattr(owner, name) for name in names)


class AuthContextInvalidError(ValueError):
    args: tuple[str, tuple[str, ...]]  # the place, the attributes refused


class BoundContext[ContextType: BaseContext](BoundFactory[ContextType]):
    """
    The bound class of the factory of a context: what a client gives at its
    place, the metadata; a context of the values of a request, valid.
    """

    @t.final
    def describe(self) -> tuple[AuthAttrInfo, ...]:
        """The attributes the client gives, the metadata."""
        # its attributes hold their parents weakly: the context is kept here
        context = self()
        attrs = context.get_attrs()
        return tuple(a.describe() for a in attrs if a.SOURCE is AttrSource.CLIENT)

    @t.final
    def take(
        self,
        client: Mapping[str, object],
        consent: frozenset[AttrPurpose],
        *,
        transport: Mapping[str, object] = {},
    ) -> ContextType:
        """
        A context of the values of a request, by their sources: unknown
        names passed by, as a newer client sends to an older server; those
        of a purpose not consented dropped, the necessary never.

        :raises AuthContextInvalidError: one missing or invalid, every one
            named.
        """
        given = {AttrSource.CLIENT: client, AttrSource.TRANSPORT: transport}
        context = self()
        refused: list[str] = []
        attrs = context.get_attrs()
        consented = [
            attr
            for attr in attrs
            if attr.PURPOSE is AttrPurpose.NECESSARY or attr.PURPOSE in consent
        ]
        for attr in consented:
            if isinstance(attr, BaseAuthDerivedAttrUnit):
                continue
            value = given[attr.SOURCE].get(attr.name)
            if value is None:
                if isinstance(attr, BaseAuthRequiredAttrUnit):
                    refused.append(f"{attr.name}: missing")
                continue
            try:
                attr._load(attr.take(value))
            except AuthAttrInvalidError as error:
                refused.append(f"{attr.name}: {error.args[1]}")
        if refused:
            raise AuthContextInvalidError(self.full_name, tuple(refused))
        for attr in consented:
            if isinstance(attr, BaseAuthDerivedAttrUnit):
                if (derived := attr._derive()) is not None:
                    attr._load(derived)
        return context


# -- ingot_auth/contexts/attrs/: the auth's ------------------------------------


class AuthDeviceAttrUnit(BaseAuthRequiredAttrUnit[str]):
    """The device of a sign-in, the list of the sessions shows it."""


class AuthLocaleAttrUnit(BaseAuthContextAttrUnit[str]):
    PURPOSE = AttrPurpose.FUNCTIONAL

    @t.override
    def _check(self, value: str) -> bool:
        return 2 <= len(value) <= 5 and value[:2].isalpha()


class AuthIpAttrUnit(BaseAuthRequiredAttrUnit[str]):
    """The address of a request: the transport's, never the client's."""

    SOURCE = AttrSource.TRANSPORT


class AuthCountryAttrUnit(BaseAuthDerivedAttrUnit[str]):
    """The country of the address: of a database of the deployment."""

    PURPOSE = AttrPurpose.ANALYTICS

    parent: "AuthFlowContext"
    project: "AuthProject"

    @t.override
    def _derive(self) -> str | None:
        return self.project.auth.geo.find_country(self.parent.ip.value)


class AuthAutofilledAttrUnit(BaseAuthContextAttrUnit[bool]):
    """A code filled in by the system of the device, not typed."""

    PURPOSE = AttrPurpose.ANALYTICS


# == ingot_auth/profiles/ =====================================================


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthAttrProposed[ValueType]:
    """A value a policy of an attribute judges before it is kept."""

    profile_uid: str
    value: ValueType


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthAttrChanged[ValueType]:
    """The event of an attribute of a profile: what it was, what it is."""

    profile_uid: str
    attr: str
    old: ValueType | None
    new: ValueType | None


class AuthAttrRefusedError(ValueError):
    args: tuple[str, str]  # the attribute, the policy refusing


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthSetAttrParameters:
    profile_uid: str
    value: object


class BaseAuthProfileAttrOperation[ParametersType, ResultType](
    BaseOperation[ParametersType, ResultType]
):
    parent: "BaseAuthProfileAttrUnit[t.Any]"


class AuthGetOwnAttrOperation(BaseAuthProfileAttrOperation[None, AttrValue | None]):
    """The value of the profile of the caller."""

    @t.override
    def _get_permissions(self) -> Permissions:
        permissions = self.parent.permissions
        return permissions(permissions.flags.CAN_READ_OWN)

    @t.override
    async def _run(
        self, parameters: None, metadata: OperationMetadata
    ) -> AttrValue | None:
        value: AttrValue | None = self.parent.get_value(metadata.caller.uid)
        return value


class AuthSetOwnAttrOperation(BaseAuthProfileAttrOperation[object, None]):
    """Sets the value of the profile of the caller, a value of a request."""

    @t.override
    def _get_permissions(self) -> Permissions:
        permissions = self.parent.permissions
        return permissions(permissions.flags.CAN_SET_OWN)

    @t.override
    async def _run(self, parameters: object, metadata: OperationMetadata) -> None:
        value = None if parameters is None else self.parent.take(parameters)
        await self.parent.set_value(metadata.caller.uid, value, metadata)


class AuthSetAttrOperation(BaseAuthProfileAttrOperation[AuthSetAttrParameters, None]):
    """Sets the value of any profile: the support's."""

    @t.override
    def _get_permissions(self) -> Permissions:
        permissions = self.parent.permissions
        return permissions(permissions.flags.CAN_SET)

    @t.override
    async def _run(
        self, parameters: AuthSetAttrParameters, metadata: OperationMetadata
    ) -> None:
        value = None if parameters.value is None else self.parent.take(parameters.value)
        await self.parent.set_value(parameters.profile_uid, value, metadata)


class BaseAuthProfileAttrUnit[ValueType: (str, int, bool, datetime.date)](
    OperationsOwner, BaseAuthAttrUnit[ValueType]
):
    """
    An attribute of a profile, its manager: its value in the document of
    the profile under its full name, its flags in its domain, its
    operations; a value judged by its check, then by its policies,
    ``policies``, an operation each, which veto; its change published to
    ``ev_changed``. Both declared by the attribute, typed by its kind.
    """

    class Flags(PermissionFlags):
        CAN_READ_OWN = enum.auto()
        CAN_SET_OWN = enum.auto()
        CAN_SET = enum.auto()

    permissions = PermissionsSlot(Flags)
    op_get_own = Factory(AuthGetOwnAttrOperation)
    op_set_own = Factory(AuthSetOwnAttrOperation)
    op_set = Factory(AuthSetAttrOperation)

    project: "AuthProject"

    @property
    @abc.abstractmethod
    def policies(
        self,
    ) -> BoundFactories[BaseOperation[AuthAttrProposed[ValueType], None]]:
        raise NotImplementedError

    @property
    @abc.abstractmethod
    def ev_changed(
        self,
    ) -> BoundFactories[BaseOperation[AuthAttrChanged[ValueType], None]]:
        raise NotImplementedError

    @t.final
    def get_signed_in_permissions(self) -> Permissions:
        """What every signed-in user may of it: its own, read and set here."""
        return self._get_signed_in_permissions()

    def _get_signed_in_permissions(self) -> Permissions:
        flags = self.permissions.flags
        return self.permissions(flags.CAN_READ_OWN, flags.CAN_SET_OWN)

    @t.final
    def get_value(self, profile_uid: str) -> ValueType | None:
        document = self.project.auth.storage.documents.get(profile_uid, {})
        return t.cast(ValueType | None, document.get(self.full_name))

    @t.final
    async def set_value(
        self, profile_uid: str, value: ValueType | None, metadata: OperationMetadata
    ) -> None:
        """
        Sets the value of a profile, none unsets it: what its operations run,
        and the code of the server setting it by itself.

        :raises AuthAttrRefusedError: a policy refuses it.
        """
        if value is not None:
            proposed = AuthAttrProposed(profile_uid=profile_uid, value=value)
            for policy in self.policies():
                await policy._run(proposed, metadata)
        old = self.get_value(profile_uid)
        document = self.project.auth.storage.documents.setdefault(profile_uid, {})
        if value is None:
            document.pop(self.full_name, None)
        else:
            document[self.full_name] = value
        if old != value:
            event = AuthAttrChanged(
                profile_uid=profile_uid, attr=self.full_name, old=old, new=value
            )
            self.project.events.publish(self.ev_changed, event, metadata)


class BaseAuthAttrPolicy[ValueType](BaseOperation[AuthAttrProposed[ValueType], None]):
    """A policy of an attribute of a profile: refuses a value by raising."""

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()


# -- ingot_auth/profiles/attrs/: the catalogue --------------------------------


class AuthDisplayNameAttrUnit(BaseAuthProfileAttrUnit[str]):
    """The name a user is shown by: not an identifier, no sign-in by it."""

    PURPOSE = AttrPurpose.FUNCTIONAL
    policies = Factories[BaseOperation[AuthAttrProposed[str], None]]()
    ev_changed = Factories[BaseOperation[AuthAttrChanged[str], None]]()

    @t.override
    def _check(self, value: str) -> bool:
        return 1 <= len(value.strip()) <= 32


class AuthAvatarAttrUnit(BaseAuthProfileAttrUnit[str]):
    """The picture of a user, a URL now."""

    PURPOSE = AttrPurpose.FUNCTIONAL
    policies = Factories[BaseOperation[AuthAttrProposed[str], None]]()
    ev_changed = Factories[BaseOperation[AuthAttrChanged[str], None]]()

    @t.override
    def _check(self, value: str) -> bool:
        return value.startswith("https://")


# -- the profiles --------------------------------------------------------------


class AuthProfilesStorage(Entity):
    """The documents of the profiles, the values of their attributes."""

    def __init__(self) -> None:
        self.documents: dict[str, dict[str, AttrValue]] = {}


class AuthGetOwnProfileOperation(BaseOperation[None, dict[str, AttrValue]]):
    """The values of the caller, of the attributes it may read its own."""

    parent: "AuthProfilesUnit"

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(
        self, parameters: None, metadata: OperationMetadata
    ) -> dict[str, AttrValue]:
        caller = metadata.caller
        values: dict[str, AttrValue] = {}
        for attr in self.parent.get_attrs():
            readers = attr.permissions(attr.permissions.flags.CAN_READ_OWN)
            value = attr.get_value(caller.uid)
            if caller.permissions.has(readers) and value is not None:
                values[attr.name] = value
        return values


class AuthProfilesUnit(Unit):
    """The profiles: no attribute of their own; an application binds them."""

    op_get_own = Factory(AuthGetOwnProfileOperation)

    @t.final
    def get_attrs(self) -> tuple[BaseAuthProfileAttrUnit[t.Any], ...]:
        return _find_attrs(self, BaseAuthProfileAttrUnit)


# == ingot_auth/sign_up/, sign_in/ ============================================


class AuthFlowContext(BaseContext):
    """What every flow takes of a client and of the transport."""

    device = Slot(AuthDeviceAttrUnit)
    locale = Slot(AuthLocaleAttrUnit)
    ip = Slot(AuthIpAttrUnit)
    country = Slot(AuthCountryAttrUnit)


class AuthSignUpContext(AuthFlowContext):
    """``sign_up/contexts.py``: the container of the sign-up."""


class AuthSignInContext(AuthFlowContext):
    """``sign_in/contexts.py``: the container of the sign-in."""


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthStepped[ContextType: AuthFlowContext]:
    """A step done: the flow, the profile once done, the context filled."""

    flow: str
    profile_uid: str
    context: ContextType


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthFlowParameters:
    """A request of a flow, its method cut out: who, and its context."""

    profile_uid: str
    context: Mapping[str, object]
    consent: frozenset[AttrPurpose]
    transport: Mapping[str, object]


class AuthFlowOperation(BaseOperation[AuthFlowParameters, str]):
    parent: "BaseAuthFlowUnit[t.Any]"

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(self, parameters: AuthFlowParameters, metadata: OperationMetadata) -> str:
        flow = self.parent
        context = flow.get_context().take(
            parameters.context, parameters.consent, transport=parameters.transport
        )
        event = AuthStepped(
            flow=flow.name, profile_uid=parameters.profile_uid, context=context
        )
        flow.project.events.publish(flow.get_stepped(), event, metadata)
        return parameters.profile_uid


class BaseAuthFlowUnit[ContextType: AuthFlowContext](Unit):
    """A flow: its context in the slot ``context``, its listeners ``ev_stepped``."""

    project: "AuthProject"
    op_run = Factory(AuthFlowOperation)

    @abc.abstractmethod
    def get_context(self) -> BoundContext[ContextType]:
        raise NotImplementedError

    @abc.abstractmethod
    def get_stepped(
        self,
    ) -> BoundFactories[BaseOperation[AuthStepped[ContextType], None]]:
        raise NotImplementedError


class AuthSignUpUnit(BaseAuthFlowUnit[AuthSignUpContext]):
    context = Factory(AuthSignUpContext, BoundContext)
    ev_stepped = Factories[BaseOperation[AuthStepped[AuthSignUpContext], None]]()

    @t.final
    @t.override
    def get_context(self) -> BoundContext[AuthSignUpContext]:
        return self.context

    @t.final
    @t.override
    def get_stepped(
        self,
    ) -> BoundFactories[BaseOperation[AuthStepped[AuthSignUpContext], None]]:
        return self.ev_stepped


class AuthSignInUnit(BaseAuthFlowUnit[AuthSignInContext]):
    context = Factory(AuthSignInContext, BoundContext)
    ev_stepped = Factories[BaseOperation[AuthStepped[AuthSignInContext], None]]()

    @t.final
    @t.override
    def get_context(self) -> BoundContext[AuthSignInContext]:
        return self.context

    @t.final
    @t.override
    def get_stepped(
        self,
    ) -> BoundFactories[BaseOperation[AuthStepped[AuthSignInContext], None]]:
        return self.ev_stepped


# == ingot_auth/methods/ ======================================================


class AuthCodeAnswerContext(BaseContext):
    """``methods/email_code/contexts.py``: what the answer of a code gives."""

    autofilled = Slot(AuthAutofilledAttrUnit)


class AuthEmailCodeMethod(Unit):
    """A method, cut down to the context of a step of its own."""

    ctx_answer = Factory(AuthCodeAnswerContext, BoundContext)


class AuthMethodsUnit(Unit):
    email_code = Slot(AuthEmailCodeMethod)

    @t.final
    def get_contexts(self) -> tuple[BoundContext[t.Any], ...]:
        return (self.email_code.ctx_answer,)


class AuthGeoUnit(Unit):
    """A strategy of the deployment, a database of the addresses in life."""

    def find_country(self, ip: str) -> str | None:
        return {"10.0.0.1": "BY", "10.0.0.2": "PL"}.get(ip)


# == the auth =================================================================


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthMetadata:
    """What a client reads before anything: each place and its attributes."""

    contexts: dict[str, tuple[AuthAttrInfo, ...]]
    profile: tuple[AuthAttrInfo, ...]


class AuthSignedInGroup(Unit):
    """Every signed-in user: of each attribute what it grants one."""

    project: "AuthProject"

    def get_permissions(self) -> Permissions:
        return Permissions(
            *(
                attr.get_signed_in_permissions()
                for attr in self.project.auth.profiles.get_attrs()
            )
        )


class AuthUnit(Unit):
    geo = Slot(AuthGeoUnit)
    methods = Slot(AuthMethodsUnit)
    storage = Slot(AuthProfilesStorage)
    profiles = Slot(AuthProfilesUnit)
    sign_up = Slot(AuthSignUpUnit)
    sign_in = Slot(AuthSignInUnit)
    grp_signed_in = Slot(AuthSignedInGroup)

    @t.final
    def get_caller(self) -> Caller:
        """``auth.system``: a call bearing no token runs as it (ADR 0022)."""
        return Caller(uid="auth.system", permissions=Permissions())

    @t.final
    def sign_in_as(self, profile_uid: str) -> Caller:
        """A caller signed in, with what its group grants; no session here."""
        permissions = self.grp_signed_in.get_permissions()
        return Caller(uid=profile_uid, permissions=permissions)

    @t.final
    def get_metadata(self) -> AuthMetadata:
        """The contexts as classes, the attributes of the profile a user owns."""
        contexts = (
            self.sign_up.get_context(),
            self.sign_in.get_context(),
            *self.methods.get_contexts(),
        )
        caller = self.sign_in_as("")
        return AuthMetadata(
            contexts={context.full_name: context.describe() for context in contexts},
            profile=tuple(
                attr.describe()
                for attr in self.profiles.get_attrs()
                if caller.permissions.has(
                    attr.permissions(attr.permissions.flags.CAN_READ_OWN)
                )
            ),
        )


class AuthProject(Project):
    events = Slot(EventsUnit)
    auth = Slot(AuthUnit)
