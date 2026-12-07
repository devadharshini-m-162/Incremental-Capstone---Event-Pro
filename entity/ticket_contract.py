from decimal import Decimal
from typing import Protocol, runtime_checkable

from entity.money import Money


@runtime_checkable
class TicketContract(Protocol):
    @property
    def ticket_type(self) -> str:
        ...

    @property
    def price(self) -> Money:
        ...

    @price.setter
    def price(self, value: Money | Decimal) -> None:
        ...