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


class SignUpsToTouches(BaseOperation[AuthStepped, None]):
    project: "MarketingAuthProject"

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(
        self, parameters: AuthStepped, metadata: OperationMetadata
    ) -> None:
        context = self.project.auth.sign_up.context
        values = parameters.context
        if (source := context.utm_source.get(values)) is not None:
            TOUCHES.append(
                MarketingTouch(
                    profile_uid=parameters.profile_uid,
                    flow=parameters.flow,
                    source=source,
                    campaign=context.utm_campaign.get(values),
                )
            )


class MarketingSignUpUnit(AuthSignUpUnit):
    context = Slot(MarketingSignUpContext)
    ev_stepped = Factories[BaseOperation[AuthStepped, None]](
        *AuthSignUpUnit.ev_stepped.classes, SignUpsToTouches
    )


class MarketingSignInUnit(AuthSignInUnit):
    context = Slot(MarketingSignInContext)


class MarketingAuthUnit(AuthUnit):
    sign_up = Slot(MarketingSignUpUnit)
    sign_in = Slot(MarketingSignInUnit)


class MarketingAuthProject(AuthProject):
    auth = Slot(MarketingAuthUnit)
