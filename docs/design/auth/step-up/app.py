"""
An application as words-project would write it: a shop whose payment is
protected, its cart not; the pages of a CMS whose deletion takes the
password alone; the project proved by the password or a code by mail, set
in one place.
"""

import dataclasses
import typing as t

from auth_stub import (
    AuthEveryCallGuard,
    AuthPasswordProof,
    AuthProof,
    AuthMailCodeVerifier,
    AuthStepUpUnit,
    AuthProject,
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


class PayOperation(BaseOperation[PayParameters, str]):
    """An operation as it is, which knows no proof."""

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(self, parameters: PayParameters, metadata: OperationMetadata) -> str:
        return f"paid {parameters.order_uid}"


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class ProvedPayParameters(PayParameters):
    proof: AuthProof | None = None


class ProvedPayOperation(BaseAuthProvedOperation[ProvedPayParameters, str]):
    """Protected: the payment wrapped, its body where it was."""

    @t.override
    def _get_wrapped_cls(self) -> type[PayOperation]:
        return PayOperation


class ViewCartOperation(BaseOperation[None, list[str]]):
    """Not protected: no proof in its parameters, none asked."""

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(self, parameters: None, metadata: OperationMetadata) -> list[str]:
        return ["a book"]


class ShopUnit(Unit):
    op_pay = Factory(ProvedPayOperation)
    op_view_cart = Factory(ViewCartOperation)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class DeletePageParameters:
    page_uid: str


class DeletePageOperation(BaseOperation[DeletePageParameters, None]):
    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(
        self, parameters: DeletePageParameters, metadata: OperationMetadata
    ) -> None:
        pass


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class ProvedDeletePageParameters(DeletePageParameters):
    proof: AuthProof | None = None


class ProvedDeletePageOperation(
    BaseAuthProvedOperation[ProvedDeletePageParameters, None]
):
    @t.override
    def _get_wrapped_cls(self) -> type[DeletePageOperation]:
        return DeletePageOperation


class CmsPagesUnit(Unit):
    op_delete = Factory(ProvedDeletePageOperation)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class SetUpParameters:
    """A stand-in of the setup of a kind, its own story later."""


class SetUpOperation(BaseOperation[SetUpParameters, None]):
    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(
        self, parameters: SetUpParameters, metadata: OperationMetadata
    ) -> None:
        pass


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class ProvedSetUpParameters(SetUpParameters):
    proof: AuthProof | None = None


class ProvedSetUpOperation(BaseAuthProvedOperation[ProvedSetUpParameters, None]):
    """Of the auth: its guard by the sign-in, ``auth.step_up.setup``."""

    @t.override
    def _get_wrapped_cls(self) -> type[SetUpOperation]:
        return SetUpOperation

    @t.override
    def _get_proof_guard(self) -> BaseAuthProofGuard:
        return self.project.auth.step_up.setup


class SetUpUnit(Unit):
    op_set_up = Factory(ProvedSetUpOperation)


# -- the application ----------------------------------------------------------


class AppPasswordGuard(AuthEveryCallGuard):
    """The password alone, whatever else the project accepts."""

    @t.override
    def _get_proof_types(self) -> tuple[type[AuthProof], ...]:
        return (AuthPasswordProof,)


class AppStepUpUnit(AuthStepUpUnit):
    """
    Every guard of the project, its default and its exceptions, and beside
    them its kinds, the password of the core and a code by mail, a slot more.
    """

    default = Slot(AuthEveryCallGuard)
    by_password = Slot(AppPasswordGuard)
    code = Slot(AuthMailCodeVerifier)


class AppAuthUnit(AuthUnit):
    step_up = Slot(AppStepUpUnit)


class AppProvedDeletePageOperation(ProvedDeletePageOperation):
    """Proved by the password alone: an exception, seen in its code."""

    project: "AppProject"

    @t.override
    def _get_proof_guard(self) -> BaseAuthProofGuard:
        return self.project.auth.step_up.by_password


class AppCmsPagesUnit(CmsPagesUnit):
    op_delete = Factory(AppProvedDeletePageOperation)


class AppProject(AuthProject):
    auth = Slot(AppAuthUnit)
    shop = Slot(ShopUnit)
    pages = Slot(AppCmsPagesUnit)
    setup = Slot(SetUpUnit)
