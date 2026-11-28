"""
An application as words-project would write it: a shop whose payment is
protected, its cart not; the pages of a CMS whose deletion takes the
password alone; the project proved by the password or a code by mail, set
in one place.
"""

import dataclasses
import typing as t
from collections.abc import Sequence

from auth_stub import (
    AuthEveryCallGuard,
    AuthProof,
    AuthProofVerifier,
    AuthStepUpOwner,
    AuthStepUpUnit,
    AuthProject,
    AuthSignInGuard,
    AuthUnit,
    BaseAuthProofGuard,
    BaseAuthProvedOperation,
)
from ingots_stub import (
    BaseOperation,
    Factory,
    OperationMetadata,
    Permissions,
    Slot,
    Unit,
)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class PayParameters:
    order_uid: str
    proof: AuthProof | None = None


class PayOperation(BaseAuthProvedOperation[PayParameters, str]):
    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run_proved(
        self, parameters: PayParameters, metadata: OperationMetadata
    ) -> str:
        return f"paid {parameters.order_uid}"


class ViewCartOperation(BaseOperation[None, list[str]]):
    """Not protected: no proof in its parameters, none asked."""

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(self, parameters: None, metadata: OperationMetadata) -> list[str]:
        return ["a book"]


class ShopUnit(AuthStepUpOwner, Unit):
    op_pay = Factory(PayOperation)
    op_view_cart = Factory(ViewCartOperation)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class DeletePageParameters:
    page_uid: str
    proof: AuthProof | None = None


class DeletePageOperation(BaseAuthProvedOperation[DeletePageParameters, None]):
    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run_proved(
        self, parameters: DeletePageParameters, metadata: OperationMetadata
    ) -> None:
        pass


class CmsPagesUnit(AuthStepUpOwner, Unit):
    op_delete = Factory(DeletePageOperation)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class SetUpParameters:
    """A stand-in of the setup of a kind, its own story later."""

    proof: AuthProof | None = None


class SetUpOperation(BaseAuthProvedOperation[SetUpParameters, None]):
    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run_proved(
        self, parameters: SetUpParameters, metadata: OperationMetadata
    ) -> None:
        pass


class SetUpUnit(AuthStepUpOwner, Unit):
    """Its guard by the sign-in, the setup of a kind in the auth."""

    guard = Slot(AuthSignInGuard)
    op_set_up = Factory(SetUpOperation)

    @t.override
    def _get_proof_guard(self) -> BaseAuthProofGuard:
        return self.guard


# -- the application ----------------------------------------------------------


class AppStepUpUnit(AuthStepUpUnit):
    default = Slot(AuthEveryCallGuard)

    @t.override
    def _get_verifiers(self) -> Sequence[AuthProofVerifier[t.Any]]:
        methods = self.project.auth.methods
        return (methods.password, methods.code)


class AppAuthUnit(AuthUnit):
    step_up = Slot(AppStepUpUnit)


class AppPasswordGuard(AuthEveryCallGuard):
    """The password alone, whatever else the project accepts."""

    @t.override
    def _get_verifiers(self) -> Sequence[AuthProofVerifier[t.Any]]:
        return (self.project.auth.methods.password,)


class AppCmsPagesUnit(CmsPagesUnit):
    """Proved by the password alone: an exception, declared where it is."""

    guard = Slot(AppPasswordGuard)

    @t.override
    def _get_proof_guard(self) -> BaseAuthProofGuard:
        return self.guard


class AppProject(AuthProject):
    auth = Slot(AppAuthUnit)
    shop = Slot(ShopUnit)
    pages = Slot(AppCmsPagesUnit)
    setup = Slot(SetUpUnit)
