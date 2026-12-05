"""
The consumer, an application: the marketing inherited, its own attributes.
The name to show and the avatar of the catalogue bound, the name
customized by a policy; a level of its own, set by the server alone, none
granted its own setting; a birth date, its read model kept by a listener,
the users born in a month, a search the auth does not do; the invite code
of a friend in the context of the sign-up, necessary as a service the user
asked for.
"""

import datetime
import typing as t
from collections import defaultdict

from auth_stub import (
    AttrPurpose,
    AttrValue,
    AuthFlowContext,
    AuthSignInContext,
    AuthSignUpContext,
    AuthStepped,
    AuthAttrChanged,
    AuthAttrProposed,
    AuthAttrRefusedError,
    AuthAvatarAttrUnit,
    AuthDisplayNameAttrUnit,
    AuthProfilesUnit,
    BaseAuthAttrPolicy,
    BaseAuthContextAttrUnit,
    BaseAuthProfileAttrUnit,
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
from marketing_stub import (
    MarketingAuthProject,
    MarketingAuthUnit,
    MarketingSignInUnit,
    MarketingSignUpContext,
    MarketingSignUpUnit,
)

# -- app/attrs/: its own -------------------------------------------------------


class NoBadWordsPolicy(BaseAuthAttrPolicy[str]):
    @t.override
    async def _run(
        self, parameters: AuthAttrProposed[str], metadata: OperationMetadata
    ) -> None:
        if "darn" in parameters.value.lower():
            raise AuthAttrRefusedError("display_name", "bad words")


class AppDisplayNameAttrUnit(AuthDisplayNameAttrUnit):
    policies = Factories[BaseOperation[AuthAttrProposed[str], None]](
        *AuthDisplayNameAttrUnit.policies.classes, NoBadWordsPolicy
    )


class AppLevelAttrUnit(BaseAuthProfileAttrUnit[int]):
    """The level of a player: the game sets it, the player reads it."""

    PURPOSE = AttrPurpose.FUNCTIONAL
    policies = Factories[BaseOperation[AuthAttrProposed[int], None]]()
    ev_changed = Factories[BaseOperation[AuthAttrChanged[int], None]]()

    @t.override
    def _get_signed_in_permissions(self) -> Permissions:
        return self.permissions(self.permissions.flags.CAN_READ_OWN)


BIRTHDAYS: defaultdict[int, set[str]] = defaultdict(set)


class BirthdaysByMonth(BaseOperation[AuthAttrChanged[datetime.date], None]):
    """The read model of the application: the users by the month of birth."""

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(
        self, parameters: AuthAttrChanged[datetime.date], metadata: OperationMetadata
    ) -> None:
        if parameters.old is not None:
            BIRTHDAYS[parameters.old.month].discard(parameters.profile_uid)
        if parameters.new is not None:
            BIRTHDAYS[parameters.new.month].add(parameters.profile_uid)


class AppBirthdayAttrUnit(BaseAuthProfileAttrUnit[datetime.date]):
    PURPOSE = AttrPurpose.FUNCTIONAL
    policies = Factories[BaseOperation[AuthAttrProposed[datetime.date], None]]()
    ev_changed = Factories[BaseOperation[AuthAttrChanged[datetime.date], None]](
        BirthdaysByMonth
    )

    @t.override
    def _check(self, value: datetime.date) -> bool:
        return value.year >= 1900


class AppInviteAttrUnit(BaseAuthContextAttrUnit[str]):
    """The code of a friend's invite: a service the user asked for."""

    PURPOSE = AttrPurpose.NECESSARY

    @t.override
    def _check(self, value: str) -> bool:
        return 4 <= len(value) <= 16 and value.isupper()


ANALYTICS: list[tuple[str, dict[str, AttrValue]]] = []


class StepsToAnalytics(BaseOperation[AuthStepped[AuthFlowContext], None]):
    """Each flow done, its values by their purposes, knowing no name of them."""

    @t.override
    def _get_permissions(self) -> Permissions:
        return Permissions()

    @t.override
    async def _run(
        self, parameters: AuthStepped[AuthFlowContext], metadata: OperationMetadata
    ) -> None:
        values = parameters.context.get_values(
            AttrPurpose.ANALYTICS, AttrPurpose.MARKETING
        )
        ANALYTICS.append((parameters.flow, values))


# -- the composition -----------------------------------------------------------


class AppProfilesUnit(AuthProfilesUnit):
    display_name = Slot(AppDisplayNameAttrUnit)
    avatar = Slot(AuthAvatarAttrUnit)
    level = Slot(AppLevelAttrUnit)
    birthday = Slot(AppBirthdayAttrUnit)


class AppSignUpContext(MarketingSignUpContext):
    invite = Slot(AppInviteAttrUnit)


class AppSignUpUnit(MarketingSignUpUnit):
    context = Factory(AppSignUpContext, BoundContext)
    ev_stepped = Factories[BaseOperation[AuthStepped[AuthSignUpContext], None]](
        *MarketingSignUpUnit.ev_stepped.classes, StepsToAnalytics
    )


class AppSignInUnit(MarketingSignInUnit):
    ev_stepped = Factories[BaseOperation[AuthStepped[AuthSignInContext], None]](
        *MarketingSignInUnit.ev_stepped.classes, StepsToAnalytics
    )


class AppAuthUnit(MarketingAuthUnit):
    profiles = Slot(AppProfilesUnit)
    sign_up = Slot(AppSignUpUnit)
    sign_in = Slot(AppSignInUnit)


class AppProject(MarketingAuthProject):
    auth = Slot(AppAuthUnit)
