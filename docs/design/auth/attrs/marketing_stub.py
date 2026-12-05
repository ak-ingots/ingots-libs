"""
An addon imagined, ingot-marketing, its extra of the auth: the tags of a
link, attributes of its own modules, bound into the contexts of the flows
by its subclasses of them, its factories declared again; its listeners make
a touch of each flow done by a link. No code of the auth changed.
"""

import dataclasses
import typing as t

from auth_stub import (
    AttrPurpose,
    AuthProject,
    AuthSignInContext,
    AuthSignInUnit,
    AuthSignUpContext,
    AuthSignUpUnit,
    AuthStepped,
    AuthUnit,
    BaseAuthContextAttrUnit,
    BoundContext,
)
from ingots_stub import (
    BaseOperation,
    Factories,
    Factory,
    OperationMetadata,
    Permissions,
    Slot,
)

# -- ingot_marketing/attrs/: autonomous ----------------------------------------


class MarketingTagAttrUnit(BaseAuthContextAttrUnit[str]):
    """A tag of a link, ``utm_*``: lower case, short."""

    PURPOSE = AttrPurpose.MARKETING

    @t.override
    def _check(self, value: str) -> bool:
        return 1 <= len(value) <= 64 and value == value.lower()


class MarketingUtmSourceAttrUnit(MarketingTagAttrUnit):
    pass


class MarketingUtmCampaignAttrUnit(MarketingTagAttrUnit):
    pass


# -- ingot_marketing/contrib/auth/: the extra ----------------------------------


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class MarketingTouch:
    profile_uid: str
    flow: str
    source: str
    campaign: str | None


TOUCHES: list[MarketingTouch] = []


class MarketingSignUpContext(AuthSignUpContext):
    utm_source = Slot(MarketingUtmSourceAttrUnit)
    utm_campaign = Slot(MarketingUtmCampaignAttrUnit)


class MarketingSignInContext(AuthSignInContext):
    utm_source = Slot(MarketingUtmSourceAttrUnit)
    utm_campaign = Slot(MarketingUtmCampaignAttrUnit)


class SignUpsToTouches(BaseOperation[AuthStepped[AuthSignUpContext], None]):
    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(
        self, parameters: AuthStepped[AuthSignUpContext], metadata: OperationMetadata
    ) -> None:
        # the factory of the flow below makes a context of the link; a check
        # on each event would repeat what the slot checked once (ADR 0018)
        context = t.cast(MarketingSignUpContext, parameters.context)
        if (source := context.utm_source.value) is not None:
            TOUCHES.append(
                MarketingTouch(
                    profile_uid=parameters.profile_uid,
                    flow=parameters.flow,
                    source=source,
                    campaign=context.utm_campaign.value,
                )
            )


class MarketingSignUpUnit(AuthSignUpUnit):
    context = Factory(MarketingSignUpContext, BoundContext)
    ev_stepped = Factories[BaseOperation[AuthStepped[AuthSignUpContext], None]](
        *AuthSignUpUnit.ev_stepped.classes, SignUpsToTouches
    )


class MarketingSignInUnit(AuthSignInUnit):
    context = Factory(MarketingSignInContext, BoundContext)


class MarketingAuthUnit(AuthUnit):
    sign_up = Slot(MarketingSignUpUnit)
    sign_in = Slot(MarketingSignInUnit)


class MarketingAuthProject(AuthProject):
    auth = Slot(MarketingAuthUnit)
