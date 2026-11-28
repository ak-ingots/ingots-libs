"""The lines mypy refuses: what the proofs let no one write."""

import dataclasses
import typing as t
from collections.abc import Sequence

from app import PayParameters
from auth_stub import (
    AuthPassword,
    AuthPasswordProof,
    AuthProofVerifier,
    AuthStepUpUnit,
    BaseAuthProvedOperation,
)
from ingots_stub import Caller, Entity, OperationMetadata, Permissions, Slot


class WrongStepUp(AuthStepUpUnit):
    default = Slot(AuthPassword)  # error: a kind, not a guard

    @t.override
    def _get_verifiers(self) -> Sequence[AuthProofVerifier[t.Any]]:
        return (self.project.auth.sessions,)  # error: no kind of a proof


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class RefundParameters:
    order_uid: str


class RefundOperation(
    BaseAuthProvedOperation[RefundParameters, None]  # error: no proof
):
    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run_proved(
        self, parameters: RefundParameters, metadata: OperationMetadata
    ) -> None:
        pass


PAY = PayParameters(order_uid="o1", proof="s3cret")  # error: a string is no proof


class PasswordVerifier(Entity, AuthProofVerifier[AuthPasswordProof]):
    @t.override
    def get_proof_type(self) -> type[AuthPasswordProof]:
        return AuthPasswordProof

    @t.override
    async def is_configured(self, caller: Caller) -> bool:
        return True

    @t.override
    async def verify(
        self, caller: Caller, proof: AuthPasswordProof, binding: str
    ) -> None:
        print(proof.code)  # error: a password is no code
