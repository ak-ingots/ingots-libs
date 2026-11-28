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
from collections.abc import Sequence

from ingots_stub import (
    BaseOperation,
    Caller,
    Entity,
    OperationMetadata,
    Permissions,
    Project,
    Slot,
    SlotsOwner,
    Unit,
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
    The profile has none of the proofs accepted: the client leads the user to
    set one up, then sends the call again.
    """

    args: tuple[str, tuple[type[AuthProof], ...]]

    @classmethod
    def for_types(cls, configurable: tuple[type[AuthProof], ...]) -> t.Self:
        names = ", ".join(kind.__name__ for kind in configurable)
        return cls(f"no proof set up: {names}", configurable)

    @property
    def configurable(self) -> tuple[type[AuthProof], ...]:
        return self.args[1]


class AuthProofRefusedError(Exception):
    """A wrong proof: the session stays, the client asks again."""


class AuthSignInRequiredError(Exception):
    """The session is not fresh enough: the user signs in again."""


# -- the protocols of the kinds -----------------------------------------------


class AuthProofVerifier[ProofType: AuthProof](t.Protocol):
    """
    A kind of a proof, implemented where its secret lives: what a client
    gives, whether the profile has it, and its check, the call bound by
    ``binding``.
    """

    def get_proof_type(self) -> type[ProofType]: ...

    async def is_configured(self, caller: Caller) -> bool: ...

    async def verify(self, caller: Caller, proof: ProofType, binding: str) -> None: ...


@t.runtime_checkable
class AuthSentProofVerifier[ProofType: AuthProof](
    AuthProofVerifier[ProofType], t.Protocol
):
    """A kind the server sends, a code: asked by the call, bound to it alone."""

    async def send(self, caller: Caller, binding: str, operation: str) -> None: ...


# -- the stand-ins: the kinds in their own spaces ------------------------------


class AuthPassword(Unit, AuthProofVerifier[AuthPasswordProof]):
    """``auth.methods.password``: its secrets, their change, and the proof."""

    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}

    @t.override
    def get_proof_type(self) -> type[AuthPasswordProof]:
        return AuthPasswordProof

    @t.override
    async def is_configured(self, caller: Caller) -> bool:
        return caller.uid in self.secrets

    @t.override
    async def verify(
        self, caller: Caller, proof: AuthPasswordProof, binding: str
    ) -> None:
        if self.secrets.get(caller.uid) != proof.password:
            raise AuthProofRefusedError("the password")

    async def change(self, profile_uid: str, old: str, new: str) -> None:
        """Proved by the old password itself: no proof of the project asked."""
        if self.secrets.get(profile_uid) != old:
            raise AuthProofRefusedError("the old password")
        self.secrets[profile_uid] = new


class AuthMailCode(Unit, AuthSentProofVerifier[AuthMailCodeProof]):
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

    @t.override
    def get_proof_type(self) -> type[AuthMailCodeProof]:
        return AuthMailCodeProof

    @t.override
    async def is_configured(self, caller: Caller) -> bool:
        return caller.uid in self.emails

    @t.override
    async def send(self, caller: Caller, binding: str, operation: str) -> None:
        code = binding[:6]  # random in the code, here seen by the checks
        self.codes[caller.uid, binding] = (code, 0, self.project.auth.sessions.now)
        self.mailbox.append((self.emails[caller.uid], operation, code))

    @t.override
    async def verify(
        self, caller: Caller, proof: AuthMailCodeProof, binding: str
    ) -> None:
        key = caller.uid, binding
        if key not in self.codes:
            raise AuthProofRefusedError("no code for this call")
        code, attempts, sent_at = self.codes.pop(key)
        if self.project.auth.sessions.now - sent_at >= self.LIFE_SECONDS:
            raise AuthProofExpiredError("the code is too old")
        if code != proof.code:
            if attempts + 1 >= self.MAX_ATTEMPTS:
                raise AuthProofExpiredError("the code is tried out")
            self.codes[key] = (code, attempts + 1, sent_at)
            raise AuthProofRefusedError("the code")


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
    How a protected operation is proved, a strategy: :meth:`prove` passes a
    call it waives, else takes a proof of a kind the profile has among those
    of :meth:`_get_verifiers`, the project's by default.
    """

    project: "AuthProject"

    @t.final
    def get_proof_types(self) -> tuple[type[AuthProof], ...]:
        """The kinds it accepts, in the order of preference, the first the default."""
        return tuple(verifier.get_proof_type() for verifier in self._get_verifiers())

    @t.final
    async def prove(
        self, caller: Caller, operation: str, binding: str, proof: AuthProof | None
    ) -> None:
        # root and system have no session to prove, named, not any caller
        # without one, so that a caller of a service turns nothing off
        if caller.is_root or await self._is_waived(caller):
            return
        verifiers = self._get_verifiers()
        configured = [v for v in verifiers if await v.is_configured(caller)]
        if not configured:
            raise AuthProofNotConfiguredError.for_types(self.get_proof_types())
        for verifier in configured:
            if isinstance(proof, AuthSendCodeProof):
                if verifier.get_proof_type() is proof.kind and isinstance(
                    verifier, AuthSentProofVerifier
                ):
                    await verifier.send(caller, binding, operation)
                    raise AuthProofCodeSentError.for_type(proof.kind)
            elif isinstance(proof, verifier.get_proof_type()):
                await verifier.verify(caller, proof, binding)
                return
        # a proof of another kind is no proof, not a wrong one
        raise AuthProofRequiredError.for_types(
            tuple(v.get_proof_type() for v in configured)
        )

    @abc.abstractmethod
    async def _is_waived(self, caller: Caller) -> bool:
        raise NotImplementedError

    def _get_verifiers(self) -> Sequence[AuthProofVerifier[t.Any]]:
        return self.project.auth.step_up._get_verifiers()


class AuthOpenGuard(BaseAuthProofGuard):
    """The default: nothing asked, whatever is given."""

    @t.override
    async def _is_waived(self, caller: Caller) -> bool:
        return True

    @t.override
    def _get_verifiers(self) -> Sequence[AuthProofVerifier[t.Any]]:
        return ()


class AuthEveryCallGuard(BaseAuthProofGuard):
    """A proof with every call."""

    @t.override
    async def _is_waived(self, caller: Caller) -> bool:
        return False


class AuthSignInGuard(BaseAuthProofGuard):
    """
    The setup of a proof: waived within ``SIGN_IN_SECONDS`` of the sign-in,
    else a proof the profile has; with none, a sign-in again, as no proof is
    there to give.
    """

    SIGN_IN_SECONDS: t.ClassVar[float] = 300

    @t.override
    async def _is_waived(self, caller: Caller) -> bool:
        sessions = self.project.auth.sessions
        if sessions.now - sessions.signed_in_at[caller.uid] < self.SIGN_IN_SECONDS:
            return True
        for verifier in self._get_verifiers():
            if await verifier.is_configured(caller):
                return False
        raise AuthSignInRequiredError(caller.uid)


# -- the mechanism ------------------------------------------------------------


class AuthStepUpUnit(Unit):
    """
    ``auth.step_up``: the guard of the project, :attr:`default`, and the kinds
    it accepts, :meth:`_get_verifiers`, in one place.
    """

    default: Slot[BaseAuthProofGuard] = Slot(AuthOpenGuard)
    project: "AuthProject"

    def get_proof_types(self) -> tuple[type[AuthProof], ...]:
        """What the metadata tells a client: none when the project asks none."""
        return self.default.get_proof_types()

    def _get_verifiers(self) -> Sequence[AuthProofVerifier[t.Any]]:
        return (self.project.auth.methods.password,)


class AuthStepUpOwner(SlotsOwner, Entity):
    """
    A mixin of a unit owning protected operations: their guard is that of
    :meth:`_get_proof_guard`, the project's unless the unit overrides it.
    """

    project: "AuthProject"

    def _get_proof_guard(self) -> BaseAuthProofGuard:
        return self.project.auth.step_up.default


class BaseAuthProvedOperation[ParametersType: AuthProvedParameters, ResultType](
    BaseOperation[ParametersType, ResultType]
):
    """
    A protected operation: proved before it runs, whatever runs it, the
    proof bound to the session, the operation and its parameters.
    """

    parent: AuthStepUpOwner

    @t.final
    def get_proof_guard(self) -> BaseAuthProofGuard:
        return self.parent._get_proof_guard()

    @t.final
    @t.override
    async def _run(
        self, parameters: ParametersType, metadata: OperationMetadata
    ) -> ResultType:
        binding = self._get_binding(parameters, metadata)
        await self.get_proof_guard().prove(
            metadata.caller, self.full_name, binding, parameters.proof
        )
        return await self._run_proved(parameters, metadata)

    @t.final
    def _get_binding(
        self, parameters: ParametersType, metadata: OperationMetadata
    ) -> str:
        # of the parameters, not of the request: the same over any transport;
        # the session the caller here
        bound = dataclasses.astuple(dataclasses.replace(parameters, proof=None))
        key = repr((metadata.caller.uid, self.full_name, bound))
        return hashlib.sha256(key.encode()).hexdigest()

    @abc.abstractmethod
    async def _run_proved(
        self, parameters: ParametersType, metadata: OperationMetadata
    ) -> ResultType:
        raise NotImplementedError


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
    "AuthProofVerifier",
    "AuthStepUpOwner",
    "AuthStepUpUnit",
    "AuthSendCodeProof",
    "AuthProject",
    "AuthSentProofVerifier",
    "AuthSessions",
    "AuthSignInGuard",
    "AuthSignInRequiredError",
    "AuthUnit",
    "BaseAuthProofGuard",
    "BaseAuthProvedOperation",
    "Permissions",
]
