from datetime import datetime
from decimal import Decimal

from entity.attendee import Attendee
from entity.event import Event
from entity.money import Money
from entity.ticket import Ticket


class GeneralAdmissionTicket(Ticket):
    def __init__(
        self,
        ticket_id: int | None = None,
        event: Event | None = None,
        attendee: Attendee | None = None,
        price: Money | Decimal = Money(Decimal("0.00")),
        purchase_date: datetime | None = None,
        ticket_type: str = "General Admission",
    ) -> None:
        super().__init__(
            ticket_id=ticket_id,
            event=event,
            attendee=attendee,
            price=price,
            purchase_date=purchase_date,
        )
        self._ticket_type = ticket_type

    @property
    def ticket_type(self) -> str:
        return self._ticket_type

    def issue(self) -> str:
        return super().issue()
