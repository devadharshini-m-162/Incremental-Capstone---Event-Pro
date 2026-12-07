from datetime import datetime
from decimal import Decimal

from entity.attendee import Attendee
from entity.event import Event
from entity.money import Money
from entity.ticket import Ticket


class VipTicket(Ticket):
    def __init__(
        self,
        ticket_id: int | None = None,
        event: Event | None = None,
        attendee: Attendee | None = None,
        price: Money | Decimal = Money(Decimal("0.00")),
        purchase_date: datetime | None = None,
        perks: list[str] | None = None,
    ) -> None:
        super().__init__(
            ticket_id=ticket_id,
            event=event,
            attendee=attendee,
            price=price,
            purchase_date=purchase_date,
        )
        self._perks = list(perks) if perks is not None else []

    @property
    def ticket_type(self) -> str:
        return "VIP"

    @property
    def perks(self) -> list[str]:
        return self._perks

    @perks.setter
    def perks(self, value: list[str]) -> None:
        self._perks = list(value)

    def issue(self) -> str:
        message = super().issue()
        return f"{message} VIP perks: {', '.join(self._perks)}." if self._perks else message
