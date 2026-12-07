from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from exception.domain_errors import EventCancellationError, VenueCapacityExceededError

if TYPE_CHECKING:
    from entity.venue import Venue


class Event:
    def __init__(
        self,
        event_id: int | None = None,
        event_name: str = "",
        venue: Venue | None = None,
        event_date: datetime | None = None,
        tickets_sold: int = 0,
        status: str = "Scheduled",
    ) -> None:
        self._event_id = event_id
        self._event_name = event_name
        self._venue: Venue | None = None
        self._tickets_sold = 0
        self.venue = venue
        self._event_date = event_date
        self._status = status
        self.tickets_sold = tickets_sold

    @property
    def event_id(self) -> int | None:
        return self._event_id

    @event_id.setter
    def event_id(self, value: int | None) -> None:
        self._event_id = value

    @property
    def event_name(self) -> str:
        return self._event_name

    @event_name.setter
    def event_name(self, value: str) -> None:
        self._event_name = value

    @property
    def venue(self) -> Venue | None:
        return self._venue

    @venue.setter
    def venue(self, value: Venue | None) -> None:
        if value is None and self._tickets_sold > 0:
            raise ValueError("An event with tickets sold must have a venue.")
        if value is not None and not value.has_available_capacity(0, self._tickets_sold):
            raise ValueError("Tickets sold cannot exceed the venue capacity.")
        self._venue = value

    @property
    def event_date(self) -> datetime | None:
        return self._event_date

    @event_date.setter
    def event_date(self, value: datetime | None) -> None:
        self._event_date = value

    @property
    def tickets_sold(self) -> int:
        return self._tickets_sold

    @tickets_sold.setter
    def tickets_sold(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("Tickets sold must be a non-negative integer.")
        if self._venue is not None and not self._venue.has_available_capacity(0, value):
            raise ValueError("Tickets sold cannot exceed the venue capacity.")
        self._tickets_sold = value

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        self._status = value

    def sell_ticket(self, ticket: Ticket, attendee: Attendee | None = None) -> None:
        if self._venue is None:
            raise ValueError("An event must have a venue before tickets can be sold.")
        if (
            ticket.event is not None
            and ticket.event is not self
            and (
                ticket.event.event_id is None
                or self._event_id is None
                or ticket.event.event_id != self._event_id
            )
        ):
            raise ValueError("The ticket belongs to a different event.")
        if (
            attendee is not None
            and ticket.attendee is not None
            and ticket.attendee is not attendee
            and (
                ticket.attendee.attendee_id is None
                or attendee.attendee_id is None
                or ticket.attendee.attendee_id != attendee.attendee_id
            )
        ):
            raise ValueError("The ticket belongs to a different attendee.")
        if ticket.is_issued:
            raise ValueError("The ticket has already been issued.")
        buyer = ticket.attendee if attendee is None else attendee
        if buyer is not None and ticket in buyer.tickets:
            raise ValueError("The attendee already has this ticket.")
        if not self._venue.has_available_capacity(1, self._tickets_sold):
            raise VenueCapacityExceededError(
                f"Event '{self._event_name}' has reached venue capacity."
            )

        ticket.event = self
        if buyer is not None:
            ticket.attendee = buyer
        ticket.issue()
        self._tickets_sold += 1
        ticket._mark_sale_counted()
        if buyer is not None:
            buyer.tickets = [*buyer.tickets, ticket]

    def cancel(self) -> None:
        if self._status.casefold() == "cancelled":
            raise EventCancellationError(
                f"Event '{self._event_name}' cannot be cancelled; current status is {self._status}."
            )
        if self._event_date is not None:
            now = datetime.now(self._event_date.tzinfo)
            if self._event_date < now:
                raise EventCancellationError(
                    f"Event '{self._event_name}' cannot be cancelled; it has already occurred."
                )
        self._status = "Cancelled"

    def get_remaining_capacity(self) -> int:
        if self._venue is None:
            raise ValueError("The event does not have a venue.")
        return self._venue.capacity - self._tickets_sold