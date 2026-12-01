"""
ingot-auth as the proofs of authority take it, in memory. The mechanism is
``auth.step_up``: the guard of the project, the base of a protected
operation, the errors, the codes pending. The kinds of a proof live by
their secrets, here two stand-ins: the password of ``auth.methods.password``,
a proof given as it is, and a code by mail of ``auth.methods.code``, a proof
sent by the server once a call asks it; their own stories come later.
"""

import abc
import dataclasses
import hashlib
import typing as t

from ingots_stub import (
    BaseOperation,
    Factory,
    Caller,
    Entity,
    OperationMetadata,
    Permissions,
    Project,
    Slot,
    Unit,
    create_entity,
)

# -- what a client gives ------------------------------------------------------


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthProof:
    """
    What a client gives with a call to prove it, a field of the ``oneof`` of
    ``Proof`` of the contract a subclass, its type the kind.
    """


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthPasswordProof(AuthProof):
    password: str = dataclasses.field(repr=False)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthPinProof(AuthProof):
    pin: str = dataclasses.field(repr=False)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthMailCodeProof(AuthProof):
    code: str = dataclasses.field(repr=False)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthSendCodeProof(AuthProof):
    """Not a proof yet: the call asks a code of ``kind``, sent bound to it."""

    kind: type[AuthProof]


class AuthProvedParameters(t.Protocol):
    """
    The parameters of a protected operation, a dataclass: its proof, if any
    is given; the rest bound to the proof.
    """

    __dataclass_fields__: t.ClassVar[dict[str, t.Any]]

    @property
    def proof(self) -> AuthProof | None: ...


# -- the errors, a client's next step each -------------------------------------


class AuthProofRequiredError(Exception):
    """
    No proof, or none of those accepted: the client asks the user for one of
    them and sends the same call again with it.
    """

    args: tuple[str, tuple[type[AuthProof], ...]]

    @classmethod
    def for_types(cls, accepted: tuple[type[AuthProof], ...]) -> t.Self:
        names = ", ".join(kind.__name__ for kind in accepted)
        return cls(f"a proof is required: {names}", accepted)

    @property
    def accepted(self) -> tuple[type[AuthProof], ...]:
        return self.args[1]


class AuthProofCodeSentError(Exception):
    """
    A step, not a failure: the code asked by the call is sent, bound to it;
    the client asks the user for it and sends the same call again with it.
    """

    args: tuple[str, type[AuthProof]]

    @classmethod
    def for_type(cls, kind: type[AuthProof]) -> t.Self:
        return cls(f"a code is sent: {kind.__name__}", kind)

    @property
    def kind(self) -> type[AuthProof]:
        return self.args[1]


class AuthProofExpiredError(Exception):
    """A code sent past its life or its attempts: the client asks a new one."""


class AuthProofNotConfiguredError(Exception):
    """
    A proof of a kind the profile has not set up: the client reads the
    profile again, and leads the user to set one up.
    """

    args: tuple[str, type[AuthProof]]

    @classmethod
    def for_type(cls, kind: type[AuthProof]) -> t.Self:
        return cls(f"the proof is not set up: {kind.__name__}", kind)

    @property
    def kind(self) -> type[AuthProof]:
        return self.args[1]


class AuthProofRefusedError(Exception):
    """A wrong proof: the session stays, the client asks again."""


class AuthProofLockedError(Exception):
    """A kind locked after its failures: set it again, or prove by another."""


class AuthPinInvalidError(Exception):
    """A PIN out of its policies: digits alone, 4 to 8 of them."""


class AuthSignInRequiredError(Exception):
    """The session is not fresh enough: the user signs in again."""


# -- the units where the secrets live, which know nothing of the step-up ----


class AuthPassword(Unit):
    """``auth.methods.password``: its secrets, their check and their change."""

    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}

    async def verify(self, password: str, uid: str) -> bool:
        return self.secrets.get(uid) == password

    async def change(self, profile_uid: str, old: str, new: str) -> None:
        """Proved by the old password itself: no proof of the project asked."""
        if self.secrets.get(profile_uid) != old:
            raise AuthProofRefusedError("the old password")
        self.secrets[profile_uid] = new


class AuthMailCode(Unit):
    """
    ``auth.methods.code``: a code mailed for one call, one use, a few
    attempts, a short life.
    """

    MAX_ATTEMPTS: t.ClassVar[int] = 3
    LIFE_SECONDS: t.ClassVar[float] = 300
    project: "AuthProject"

    def __init__(self) -> None:
        self.emails: dict[str, str] = {}
        self.mailbox: list[tuple[str, str, str]] = []
        self.codes: dict[tuple[str, str], tuple[str, int, float]] = {}

    async def send(self, uid: str, key: str, what: str) -> None:
        code = key[:6]  # random in the code, here seen by the checks
        self.codes[uid, key] = (code, 0, self.project.auth.sessions.now)
        self.mailbox.append((self.emails[uid], what, code))

    async def check(self, uid: str, key: str, given: str) -> None:
        if (uid, key) not in self.codes:
            raise AuthProofRefusedError("no code for this call")
        code, attempts, sent_at = self.codes.pop((uid, key))
        if self.project.auth.sessions.now - sent_at >= self.LIFE_SECONDS:
            raise AuthProofExpiredError("the code is too old")
        if code != given:
            if attempts + 1 >= self.MAX_ATTEMPTS:
                raise AuthProofExpiredError("the code is tried out")
            self.codes[uid, key] = (code, attempts + 1, sent_at)
            raise AuthProofRefusedError("the code")


# -- the verifiers: adapters of those units, slots of auth.step_up ------------


class BaseAuthProofVerifier[ProofType: AuthProof](Entity):
    """
    A kind of a proof: what a client gives, whether a caller has it set up,
    and its check, the call bound by ``binding``; an adapter of the unit
    where its secret lives, in a slot of ``auth.step_up``.
    """

    project: "AuthProject"

    @abc.abstractmethod
    def get_proof_type(self) -> type[ProofType]:
        raise NotImplementedError

    @abc.abstractmethod
    async def is_configured(self, caller: Caller) -> bool:
        raise NotImplementedError

    @abc.abstractmethod
    async def verify(self, caller: Caller, proof: ProofType, binding: str) -> None:
        raise NotImplementedError


class BaseAuthSentProofVerifier[ProofType: AuthProof](BaseAuthProofVerifier[ProofType]):
    """A kind the server sends, a code: asked by the call, bound to it alone."""

    @abc.abstractmethod
    async def send(self, caller: Caller, binding: str, operation: str) -> None:
        raise NotImplementedError


class AuthPasswordVerifier(BaseAuthProofVerifier[AuthPasswordProof]):
    @t.override
    def get_proof_type(self) -> type[AuthPasswordProof]:
        return AuthPasswordProof

    @t.override
    async def is_configured(self, caller: Caller) -> bool:
        return caller.uid in self.project.auth.methods.password.secrets

    @t.override
    async def verify(
        self, caller: Caller, proof: AuthPasswordProof, binding: str
    ) -> None:
        if not await self.project.auth.methods.password.verify(
            proof.password, caller.uid
        ):
            raise AuthProofRefusedError("the password")


class AuthMailCodeVerifier(BaseAuthSentProofVerifier[AuthMailCodeProof]):
    @t.override
    def get_proof_type(self) -> type[AuthMailCodeProof]:
        return AuthMailCodeProof

    @t.override
    async def is_configured(self, caller: Caller) -> bool:
        return caller.uid in self.project.auth.methods.code.emails

    @t.override
    async def send(self, caller: Caller, binding: str, operation: str) -> None:
        await self.project.auth.methods.code.send(caller.uid, binding, operation)

    @t.override
    async def verify(
        self, caller: Caller, proof: AuthMailCodeProof, binding: str
    ) -> None:
        await self.project.auth.methods.code.check(caller.uid, binding, proof.code)


class AuthMethodsUnit(Unit):
    password = Slot(AuthPassword)
    code = Slot(AuthMailCode)


class AuthSessions(Unit):
    """
    ``auth.sessions``, here when the session of each caller signed in;
    ``now`` the clock.
    """

    def __init__(self) -> None:
        self.now = 0.0
        self.signed_in_at: dict[str, float] = {}

    def sign_in(self, caller: Caller) -> None:
        self.signed_in_at[caller.uid] = self.now


# -- the guards: whether a call is proved, and by what -------------------------


class BaseAuthProofGuard(Entity):
    """
    How a protected operation is proved, a strategy: :meth:`prove` passes
    root and system, then its hook :meth:`_prove` passes the call or
    refuses it.
    """

    project: "AuthProject"

    @t.final
    async def prove(
        self, caller: Caller, operation: str, binding: str, proof: AuthProof | None
    ) -> None:
        # root and system have no session to prove, named, not any caller
        # without one, so that a caller of a service turns nothing off
        if caller.is_root:
            return
        await self._prove(caller, operation, binding, proof)

    @abc.abstractmethod
    async def _prove(
        self, caller: Caller, operation: str, binding: str, proof: AuthProof | None
    ) -> None:
        raise NotImplementedError


class AuthOpenGuard(BaseAuthProofGuard):
    """The default: nothing asked, whatever is given."""

    @t.override
    async def _prove(
        self, caller: Caller, operation: str, binding: str, proof: AuthProof | None
    ) -> None:
        pass


class AuthEveryCallGuard(BaseAuthProofGuard):
    """
    A proof with every call, of a kind among those of :meth:`_get_proof_types`,
    the project's by default, checked by the verifier of its type, taken at
    once: what the profile has set up is the client's to know.
    """

    @t.override
    async def _prove(
        self, caller: Caller, operation: str, binding: str, proof: AuthProof | None
    ) -> None:
        kinds = self._get_proof_types()
        if proof is None:
            raise AuthProofRequiredError.for_types(kinds)
        kind = proof.kind if isinstance(proof, AuthSendCodeProof) else type(proof)
        verifier = self.project.auth.step_up.get_verifier(kind)
        if kind not in kinds or verifier is None:
            raise AuthProofRequiredError.for_types(kinds)
        if not await verifier.is_configured(caller):
            raise AuthProofNotConfiguredError.for_type(kind)
        if isinstance(proof, AuthSendCodeProof):
            if not isinstance(verifier, BaseAuthSentProofVerifier):
                raise AuthProofRequiredError.for_types(kinds)
            await verifier.send(caller, binding, operation)
            raise AuthProofCodeSentError.for_type(kind)
        await verifier.verify(caller, proof, binding)

    def _get_proof_types(self) -> tuple[type[AuthProof], ...]:
        return tuple(self.project.auth.step_up.get_verifiers())


class AuthSignInGuard(AuthEveryCallGuard):
    """
    The setup of a proof: passed within ``SIGN_IN_SECONDS`` of the sign-in,
    else by a proof the profile has; with none given, a sign-in again, the
    client knowing by the profile that it has none to give.
    """

    SIGN_IN_SECONDS: t.ClassVar[float] = 300

    @t.override
    async def _prove(
        self, caller: Caller, operation: str, binding: str, proof: AuthProof | None
    ) -> None:
        sessions = self.project.auth.sessions
        if sessions.now - sessions.signed_in_at[caller.uid] < self.SIGN_IN_SECONDS:
            return
        if proof is None:
            raise AuthSignInRequiredError(caller.uid)
        await super()._prove(caller, operation, binding, proof)


# -- the mechanism ------------------------------------------------------------


class AuthStepUpUnit(Unit):
    """
    ``auth.step_up``, the container: the guards of the project, :attr:`default`
    and its exceptions, whether a call asks a proof and how; beside them the
    kinds of the project, its slots of verifiers, a kind a slot more; no
    logic of a check.
    """

    default: Slot[BaseAuthProofGuard] = Slot(AuthOpenGuard)
    setup = Slot(AuthSignInGuard)
    password = Slot(AuthPasswordVerifier)
    project: "AuthProject"

    _verifiers: dict[type[AuthProof], BaseAuthProofVerifier[t.Any]]

    def get_verifiers(self) -> dict[type[AuthProof], BaseAuthProofVerifier[t.Any]]:
        """The kinds of the project by their types, which the metadata tells."""
        try:
            return self._verifiers
        except AttributeError:
            pass
        self._verifiers = self._build_verifiers()
        return self._verifiers

    def get_verifier[ProofType: AuthProof](
        self, kind: type[ProofType]
    ) -> BaseAuthProofVerifier[ProofType] | None:
        verifier: BaseAuthProofVerifier[ProofType] | None = self.get_verifiers().get(
            kind
        )
        return verifier

    def _build_verifiers(self) -> dict[type[AuthProof], BaseAuthProofVerifier[t.Any]]:
        """Its slots of verifiers, in their order, as slots_iter of ingots."""
        names: dict[str, None] = {}
        for cls in reversed(type(self).__mro__):
            for name, value in vars(cls).items():
                if isinstance(value, Slot) and issubclass(
                    value.cls, BaseAuthProofVerifier
                ):
                    names[name] = None
        verifiers = [getattr(self, name) for name in names]
        return {v.get_proof_type(): v for v in verifiers}


class BaseAuthProvedOperation[ParametersType: AuthProvedParameters, ResultType](
    BaseOperation[ParametersType, ResultType]
):
    """
    A protected operation, a wrapper of an operation as it is, of its hook
    :meth:`_get_wrapped_cls`: proved, then the wrapped runs, created at the
    place of the wrapper, its permissions and its body those it had; the
    proof bound to the session, the operation and its parameters; by the
    guard of :meth:`_get_proof_guard`, the project's, or another of
    ``auth.step_up``, so that every guard of the project is in one place.
    """

    project: "AuthProject"
    _wrapped: BaseOperation[ParametersType, ResultType]

    @t.final
    @t.override
    def _get_permissions(self) -> Permissions:
        return self._get_wrapped().get_permissions()

    @t.final
    @t.override
    async def _run(
        self, parameters: ParametersType, metadata: OperationMetadata
    ) -> ResultType:
        binding = self._get_binding(parameters, metadata)
        await self._get_proof_guard().prove(
            metadata.caller, self.full_name, binding, parameters.proof
        )
        return await self._get_wrapped()._run(parameters, metadata)

    @abc.abstractmethod
    def _get_wrapped_cls(self) -> type[BaseOperation[ParametersType, ResultType]]:
        raise NotImplementedError

    def _get_proof_guard(self) -> BaseAuthProofGuard:
        return self.project.auth.step_up.default

    @t.final
    def _get_wrapped(self) -> BaseOperation[ParametersType, ResultType]:
        try:
            return self._wrapped
        except AttributeError:
            pass
        self._wrapped = create_entity(self._get_wrapped_cls(), self.parent, self.name)
        return self._wrapped

    @t.final
    def _get_binding(
        self, parameters: ParametersType, metadata: OperationMetadata
    ) -> str:
        # of the parameters, not of the request: the same over any transport;
        # the session the caller here
        bound = dataclasses.astuple(dataclasses.replace(parameters, proof=None))
        key = repr((metadata.caller.uid, self.full_name, bound))
        return hashlib.sha256(key.encode()).hexdigest()


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthSetOwnPinParameters:
    pin: str = dataclasses.field(repr=False)


class AuthSetOwnPinOperation(BaseOperation[AuthSetOwnPinParameters, None]):
    """Sets the PIN of the caller, as it is; its wrapper proves it."""

    parent: "AuthPinUnit"

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(
        self, parameters: AuthSetOwnPinParameters, metadata: OperationMetadata
    ) -> None:
        self.parent.set(metadata.caller.uid, parameters.pin)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class AuthProvedSetOwnPinParameters(AuthSetOwnPinParameters):
    proof: AuthProof | None = None


class AuthProvedSetOwnPinOperation(
    BaseAuthProvedOperation[AuthProvedSetOwnPinParameters, None]
):
    """The setup of a kind: proved by ``auth.step_up.setup``."""

    @t.override
    def _get_wrapped_cls(self) -> type[AuthSetOwnPinOperation]:
        return AuthSetOwnPinOperation

    @t.override
    def _get_proof_guard(self) -> BaseAuthProofGuard:
        return self.project.auth.step_up.setup


# -- the PIN: a kind born of the step-up, its unit its verifier --------------


class AuthPinUnit(BaseAuthProofVerifier[AuthPinProof], Unit):
    """
    ``auth.step_up.pin``, taken by a project in a slot: its secrets, here in
    memory, the count of their failures, locked over ``MAX_FAILURES``.
    """

    MAX_FAILURES: t.ClassVar[int] = 5
    op_set_own = Factory(AuthProvedSetOwnPinOperation)
    LENGTHS: t.ClassVar[range] = range(4, 9)

    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}
        self.failures: dict[str, int] = {}

    @t.override
    def get_proof_type(self) -> type[AuthPinProof]:
        return AuthPinProof

    @t.override
    async def is_configured(self, caller: Caller) -> bool:
        return caller.uid in self.secrets

    @t.override
    async def verify(self, caller: Caller, proof: AuthPinProof, binding: str) -> None:
        await self.check(caller.uid, proof.pin)

    async def check(self, uid: str, pin: str) -> None:
        if self.failures.get(uid, 0) >= self.MAX_FAILURES:
            raise AuthProofLockedError(uid)
        if self.secrets.get(uid) != pin:
            self.failures[uid] = self.failures.get(uid, 0) + 1
            raise AuthProofRefusedError("the PIN")
        self.failures.pop(uid, None)

    def set(self, uid: str, pin: str) -> None:
        """Its setup proved by ``auth.step_up.setup``, by its operation."""
        if not pin.isdigit() or len(pin) not in self.LENGTHS:
            raise AuthPinInvalidError(uid)
        self.secrets[uid] = pin
        self.failures.pop(uid, None)

    async def change(self, uid: str, old: str, new: str) -> None:
        """Proved by the old PIN itself, as the password by the old one."""
        await self.check(uid, old)
        self.set(uid, new)

    async def delete(self, uid: str, pin: str) -> None:
        await self.check(uid, pin)
        del self.secrets[uid]

    def reset(self, uid: str) -> None:
        """By an operator: the PIN dropped, never set by it."""
        self.secrets.pop(uid, None)
        self.failures.pop(uid, None)


class AuthUnit(Unit):
    methods = Slot(AuthMethodsUnit)
    sessions = Slot(AuthSessions)
    step_up = Slot(AuthStepUpUnit)


class AuthProject(Project):
    auth = Slot(AuthUnit)


__all__ = [
    "AuthEveryCallGuard",
    "AuthMailCode",
    "AuthMailCodeProof",
    "AuthMethodsUnit",
    "AuthOpenGuard",
    "AuthPassword",
    "AuthPasswordProof",
    "AuthProof",
    "AuthProofCodeSentError",
    "AuthProofExpiredError",
    "AuthProofNotConfiguredError",
    "AuthProofRefusedError",
    "AuthProofRequiredError",
    "AuthMailCodeVerifier",
    "AuthPasswordVerifier",
    "AuthPinInvalidError",
    "AuthPinProof",
    "AuthPinUnit",
    "AuthProofLockedError",
    "BaseAuthProofVerifier",
    "BaseAuthSentProofVerifier",
    "AuthStepUpUnit",
    "AuthSendCodeProof",
    "AuthProject",
    "AuthSessions",
    "AuthSignInGuard",
    "AuthSignInRequiredError",
    "AuthUnit",
    "BaseAuthProofGuard",
    "BaseAuthProvedOperation",
    "Permissions",
]
