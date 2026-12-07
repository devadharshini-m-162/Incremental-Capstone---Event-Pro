from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from entity.ticket import Ticket


class Attendee:
    def __init__(
        self,
        attendee_id: int | None = None,
        first_name: str = "",
        last_name: str = "",
        email: str = "",
        tickets: list[Ticket] | None = None,
    ) -> None:
        self._attendee_id = attendee_id
        self._first_name = first_name
        self._last_name = last_name
        self._email = email
        self._tickets = list(tickets) if tickets is not None else []

    @property
    def attendee_id(self) -> int | None:
        return self._attendee_id

    @attendee_id.setter
    def attendee_id(self, value: int | None) -> None:
        self._attendee_id = value

    @property
    def first_name(self) -> str:
        return self._first_name

    @first_name.setter
    def first_name(self, value: str) -> None:
        self._first_name = value

    @property
    def last_name(self) -> str:
        return self._last_name

    @last_name.setter
    def last_name(self, value: str) -> None:
        self._last_name = value

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        self._email = value

    @property
    def tickets(self) -> list[Ticket]:
        return self._tickets

    @tickets.setter
    def tickets(self, value: list[Ticket]) -> None:
        self._tickets = list(value)

    def purchase_ticket(self, ticket: Ticket) -> None:
        if ticket.attendee is not None and ticket.attendee is not self:
            raise ValueError("The ticket belongs to a different attendee.")
        if ticket.event is None:
            raise ValueError("The ticket must be associated with an event before purchase.")
        ticket.event.sell_ticket(ticket, attendee=self)