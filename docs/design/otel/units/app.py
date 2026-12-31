"""The code of the author of an application: a unit with its metrics."""

import enum
import typing as t

from ingot_otel import OTelCounterSlot, OTelProject
from ingots_stub import Unit


class PayMethod(enum.StrEnum):
    CARD = "card"
    CASH = "cash"


class PaidOTelAttrs(t.TypedDict):
    method: PayMethod
    is_first: bool


class ShopUnit(Unit):
    mt_paid = OTelCounterSlot("shop.payments", PaidOTelAttrs)
    mt_opened = OTelCounterSlot("shop.opened")


class AppProject(OTelProject):
    def __init__(self) -> None:
        super().__init__()
        self.shop = ShopUnit(self)


def pay(shop: ShopUnit) -> None:
    shop.mt_opened.add(1)
    shop.mt_paid.add(1, {"method": PayMethod.CARD, "is_first": True})


def refused_by_mypy(shop: ShopUnit) -> None:
    shop.mt_paid.add(1)  # error: its attributes forgotten
    shop.mt_paid.add(1, {"method": "card", "is_first": True})  # error: any str
    shop.mt_paid.add(1, {"method": PayMethod.CARD})  # error: one forgotten
