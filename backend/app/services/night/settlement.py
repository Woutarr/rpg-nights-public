"""Booking settlement (paid / unpaid / no-show)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

SettlementState = Literal["paid", "unpaid", "no_show"]


@dataclass(frozen=True)
class SettlementFlags:
    paid: bool
    no_show: bool

    @staticmethod
    def from_state(state: SettlementState) -> "SettlementFlags":
        if state == "paid":
            return SettlementFlags(paid=True, no_show=False)
        if state == "no_show":
            return SettlementFlags(paid=False, no_show=True)
        return SettlementFlags(paid=False, no_show=False)

    @property
    def settled(self) -> bool:
        return self.paid or self.no_show

    def to_state(self) -> SettlementState:
        if self.no_show:
            return "no_show"
        if self.paid:
            return "paid"
        return "unpaid"


def settlement_from_booking(*, paid: bool, no_show: bool) -> SettlementFlags:
    if paid and no_show:
        raise ValueError("paid and no_show cannot both be true")
    return SettlementFlags(paid=paid, no_show=no_show)