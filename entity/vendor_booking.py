from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from entity.money import Money, as_money

if TYPE_CHECKING:
    from entity.event import Event
    from entity.vendor import Vendor


class VendorBooking:
    def __init__(
        self,
        booking_id: int | None = None,
        event: Event | None = None,
        vendor: Vendor | None = None,
        booking_date: date | None = None,
        cost: Money | Decimal = Money(Decimal("0.00")),
    ) -> None:
        self._booking_id = booking_id
        self._event = event
        self._vendor = vendor
        self._booking_date = booking_date
        self.cost = cost

    @property
    def booking_id(self) -> int | None:
        return self._booking_id

    @booking_id.setter
    def booking_id(self, value: int | None) -> None:
        self._booking_id = value

    @property
    def event(self) -> Event | None:
        return self._event

    @event.setter
    def event(self, value: Event | None) -> None:
        self._event = value

    @property
    def vendor(self) -> Vendor | None:
        return self._vendor

    @vendor.setter
    def vendor(self, value: Vendor | None) -> None:
        self._vendor = value

    @property
    def booking_date(self) -> date | None:
        return self._booking_date

    @booking_date.setter
    def booking_date(self, value: date | None) -> None:
        self._booking_date = value

    @property
    def cost(self) -> Money:
        return self._cost

    @cost.setter
    def cost(self, value: Money | Decimal) -> None:
        amount = as_money(value)
        if amount.amount < 0:
            raise ValueError("Vendor booking cost cannot be negative.")
        self._cost = amount

    def confirm(self) -> None:
        if self._vendor is None:
            raise ValueError("A vendor is required to confirm a booking.")
        if self._event is None or self._event.event_date is None:
            raise ValueError("An event with a date is required to confirm a booking.")
        if self._cost.amount < 0:
            raise ValueError("Vendor booking cost cannot be negative.")
        if self in self._vendor.bookings:
            return
        if not self._vendor.is_available(self._event.event_date):
            raise ValueError("The vendor is already booked for this event date.")
        self._vendor.bookings = [*self._vendor.bookings, self]