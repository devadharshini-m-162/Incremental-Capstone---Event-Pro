from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from exception.domain_errors import InvalidTicketPriceError
from entity.money import Money, as_money

if TYPE_CHECKING:
    from entity.attendee import Attendee
    from entity.event import Event


class Ticket(ABC):
    def __init__(
        self,
        ticket_id: int | None = None,
        event: Event | None = None,
        attendee: Attendee | None = None,
        price: Money | Decimal = Money(Decimal("0.00")),
        purchase_date: datetime | None = None,
    ) -> None:
        self._ticket_id = ticket_id
        self._event = event
        self._attendee = attendee
        self._price = as_money(price)
        self._purchase_date = purchase_date
        if self._price.amount < 0:
            raise InvalidTicketPriceError("Ticket price cannot be negative.")
        self._is_issued = False
        self._is_refunded = False
        self._sale_counted = False

    @property
    @abstractmethod
    def ticket_type(self) -> str:
        raise NotImplementedError

    @property
    def ticket_id(self) -> int | None:
        return self._ticket_id

    @ticket_id.setter
    def ticket_id(self, value: int | None) -> None:
        self._ticket_id = value

    @property
    def event(self) -> Event | None:
        return self._event

    @event.setter
    def event(self, value: Event | None) -> None:
        self._event = value

    @property
    def attendee(self) -> Attendee | None:
        return self._attendee

    @attendee.setter
    def attendee(self, value: Attendee | None) -> None:
        self._attendee = value

    @property
    def price(self) -> Money:
        return self._price

    @price.setter
    def price(self, value: Money | Decimal) -> None:
        amount = as_money(value)
        if amount.amount < 0:
            raise InvalidTicketPriceError("Ticket price cannot be negative.")
        self._price = amount

    @property
    def purchase_date(self) -> datetime | None:
        return self._purchase_date

    @purchase_date.setter
    def purchase_date(self, value: datetime | None) -> None:
        self._purchase_date = value

    @property
    def is_issued(self) -> bool:
        return self._is_issued

    @property
    def is_refunded(self) -> bool:
        return self._is_refunded

    def issue(self) -> str:
        self._is_issued = True
        self._is_refunded = False
        return f"{self.ticket_type} ticket issued."

    def refund(self) -> str:
        if not self._is_issued:
            raise ValueError("Only an issued ticket can be refunded.")
        if self._sale_counted and self._event is not None:
            self._event.tickets_sold -= 1
            self._sale_counted = False
        if self._attendee is not None:
            self._attendee.tickets = [
                ticket for ticket in self._attendee.tickets if ticket is not self
            ]
        self._is_issued = False
        self._is_refunded = True
        return f"{self.ticket_type} ticket refunded."

    def _mark_sale_counted(self) -> None:
        self._sale_counted = True