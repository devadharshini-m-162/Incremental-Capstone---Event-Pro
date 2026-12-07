from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: str = "USD"


def as_money(value: Money | Decimal) -> Money:
    if isinstance(value, Money):
        return value
    return Money(value)