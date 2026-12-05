"""
The lines mypy refuses: an attribute of a kind no backend keeps natively, a
value of another kind set by the code, an optional value read as given, a
policy of another kind, a listener of another kind, a context of the auth
bound where the marketing bound its own.
"""

import datetime

from app import AppLevelAttrUnit, AppSignUpContext, BirthdaysByMonth
from auth_stub import (
    AuthAttrChanged,
    AuthAttrProposed,
    AttrValue,
    AuthSignUpContext,
    BaseAuthContextAttrUnit,
)
from ingots_stub import BaseOperation, Factories, OperationMetadata, Slot
from marketing_stub import MarketingSignUpUnit


class WeightAttrUnit(BaseAuthContextAttrUnit[float]):  # error: no kind
    pass


async def level_up(level: AppLevelAttrUnit, metadata: OperationMetadata) -> None:
    await level.set_value("p:alice", "ten", metadata)  # error: an int


def shout(context: AppSignUpContext, values: dict[str, AttrValue]) -> str:
    return context.invite.get(values).upper()  # error: may be None


ev_changed = Factories[BaseOperation[AuthAttrChanged[int], None]](
    BirthdaysByMonth  # error: of a date
)
policies = Factories[BaseOperation[AuthAttrProposed[datetime.date], None]](
    *AppLevelAttrUnit.policies.classes  # error: of an int
)


class LinkLostSignUpUnit(MarketingSignUpUnit):
    context = Slot(AuthSignUpContext)  # error: drops the link
