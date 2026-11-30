"""The lines mypy refuses: what the proofs let no one write."""

import dataclasses
import typing as t

from app import PayOperation, ProvedPayParameters
from auth_stub import (
    AuthEveryCallGuard,
    AuthProof,
    AuthPasswordProof,
    AuthPasswordVerifier,
    AuthStepUpUnit,
    BaseAuthProofVerifier,
    BaseAuthProvedOperation,
)
from ingots_stub import (
    BaseOperation,
    Caller,
    OperationMetadata,
    Permissions,
    Slot,
)


class WrongStepUp(AuthStepUpUnit):
    default = Slot(AuthPasswordVerifier)  # error: a kind, not a guard


class WrongGuard(AuthEveryCallGuard):
    @t.override
    def _get_proof_types(self) -> tuple[type[AuthProof], ...]:
        return (AuthPasswordVerifier,)  # error: a verifier, not a proof


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class RefundParameters:
    order_uid: str


class RefundOperation(BaseOperation[RefundParameters, None]):
    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(
        self, parameters: RefundParameters, metadata: OperationMetadata
    ) -> None:
        pass


class ProvedRefundOperation(
    BaseAuthProvedOperation[RefundParameters, None]  # error: no proof
):
    @t.override
    def _get_wrapped_cls(self) -> type[RefundOperation]:
        return RefundOperation


class ProvedRefundByPayOperation(BaseAuthProvedOperation[ProvedPayParameters, None]):
    @t.override
    def _get_wrapped_cls(self) -> type[PayOperation]:  # error: another result
        return PayOperation


class ProvedPayByRefundOperation(BaseAuthProvedOperation[ProvedPayParameters, None]):
    @t.override
    def _get_wrapped_cls(self) -> type[RefundOperation]:  # error: other parameters
        return RefundOperation


PAY = ProvedPayParameters(order_uid="o1", proof="s3cret")  # error: a string is no proof


class PasswordVerifier(BaseAuthProofVerifier[AuthPasswordProof]):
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
