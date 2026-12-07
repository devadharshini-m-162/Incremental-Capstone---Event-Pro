from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, ClassVar

from dao.attendee_service import IAttendeeService
from dao.event_service import IEventService
from dao.ticket_service import ITicketService
from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.money import Money
from entity.ticket import Ticket
from entity.venue import Venue
from entity.vip_ticket import VipTicket
from exception.domain_errors import (
    DuplicateAttendeeError,
    EventNotFoundError,
    InvalidTicketPriceError,
    RefundProcessingError,
    VenueCapacityExceededError,
)
from util.database_context import DatabaseContext


_TICKET_SELECT = """
    SELECT t.TicketID, e.EventID, e.EventName, v.VenueID, v.VenueName, v.City,
           v.Capacity, e.EventDate, e.TicketsSold, e.[Status],
           a.AttendeeID, a.FirstName, a.LastName, a.Email,
           t.TicketType, t.Price, t.PurchaseDate
    FROM dbo.Ticket AS t
    INNER JOIN dbo.[Event] AS e ON e.EventID = t.EventID
    INNER JOIN dbo.Venue AS v ON v.VenueID = e.VenueID
    INNER JOIN dbo.Attendee AS a ON a.AttendeeID = t.AttendeeID
"""


def _ticket_from_row(row: Any) -> Ticket:
    venue = Venue(row[3], row[4], row[5], row[6])
    event = Event(row[1], row[2], venue, row[7], row[8], row[9])
    attendee = Attendee(row[10], row[11], row[12], row[13])
    ticket_type = row[14]
    price = Money(Decimal(row[15]))
    if ticket_type.casefold() == "vip":
        ticket = VipTicket(row[0], event, attendee, price, row[16])
    else:
        ticket = GeneralAdmissionTicket(
            row[0], event, attendee, price, row[16], ticket_type=ticket_type
        )
    ticket.issue()
    ticket._mark_sale_counted()
    attendee.tickets = [ticket]
    return ticket


class AttendeeService(IAttendeeService):
    connection: ClassVar[Any | None] = None

    def __init__(
        self,
        database_context: DatabaseContext | None = None,
        event_service: IEventService | None = None,
    ) -> None:
        self.database_context = database_context or DatabaseContext()
        self.event_service = event_service
        type(self).connection = self.database_context.connection

    def get_attendee_by_id(self, attendee_id: int) -> Attendee | None:
        with self.database_context.cursor() as cursor:
            cursor.execute(
                "SELECT AttendeeID, FirstName, LastName, Email "
                "FROM dbo.Attendee WHERE AttendeeID = ?",
                (attendee_id,),
            )
            row = cursor.fetchone()
        return Attendee(*row) if row is not None else None

    def get_all_attendees(self) -> list[Attendee]:
        with self.database_context.cursor() as cursor:
            cursor.execute(
                "SELECT AttendeeID, FirstName, LastName, Email "
                "FROM dbo.Attendee ORDER BY AttendeeID"
            )
            rows = cursor.fetchall()
        return [Attendee(*row) for row in rows]

    def add_attendee(self, attendee_data: Attendee) -> Attendee:
        with self.database_context.transaction() as cursor:
            cursor.execute(
                "SELECT AttendeeID FROM dbo.Attendee "
                "WHERE LOWER(Email) = LOWER(?)",
                (attendee_data.email,),
            )
            if cursor.fetchone() is not None:
                raise DuplicateAttendeeError(
                    f"An attendee with email '{attendee_data.email}' is already registered."
                )
            try:
                cursor.execute(
                    "INSERT INTO dbo.Attendee (FirstName, LastName, Email) "
                    "OUTPUT INSERTED.AttendeeID VALUES (?, ?, ?)",
                    (
                        attendee_data.first_name,
                        attendee_data.last_name,
                        attendee_data.email,
                    ),
                )
                attendee_data.attendee_id = cursor.fetchone()[0]
            except Exception as cause:
                if "UQ_Attendee_Email" in str(cause):
                    raise DuplicateAttendeeError(
                        f"An attendee with email '{attendee_data.email}' is already registered."
                    ) from cause
                raise
        return attendee_data

    def update_attendee(self, attendee_data: Attendee) -> bool:
        if attendee_data.attendee_id is None:
            return False
        with self.database_context.transaction() as cursor:
            cursor.execute(
                "SELECT AttendeeID FROM dbo.Attendee "
                "WHERE LOWER(Email) = LOWER(?) AND AttendeeID <> ?",
                (attendee_data.email, attendee_data.attendee_id),
            )
            if cursor.fetchone() is not None:
                raise DuplicateAttendeeError(
                    f"An attendee with email '{attendee_data.email}' is already registered."
                )
            try:
                cursor.execute(
                    "UPDATE dbo.Attendee SET FirstName = ?, LastName = ?, Email = ? "
                    "WHERE AttendeeID = ?",
                    (
                        attendee_data.first_name,
                        attendee_data.last_name,
                        attendee_data.email,
                        attendee_data.attendee_id,
                    ),
                )
            except Exception as cause:
                if "UQ_Attendee_Email" in str(cause):
                    raise DuplicateAttendeeError(
                        f"An attendee with email '{attendee_data.email}' is already registered."
                    ) from cause
                raise
            return cursor.rowcount > 0

    def delete_attendee(self, attendee_id: int) -> bool:
        with self.database_context.transaction() as cursor:
            cursor.execute("DELETE FROM dbo.Attendee WHERE AttendeeID = ?", (attendee_id,))
            return cursor.rowcount > 0

    def purchase_ticket(self, attendee: Attendee, ticket: Ticket) -> Attendee:
        if attendee.attendee_id is None:
            raise ValueError("An attendee must be saved before purchasing a ticket.")
        if ticket.attendee is not None and ticket.attendee.attendee_id not in (
            None,
            attendee.attendee_id,
        ):
            raise ValueError("The ticket belongs to a different attendee.")
        if ticket.event is None:
            raise ValueError("The ticket must reference an event before purchase.")
        if self.event_service is None:
            raise RuntimeError("AttendeeService requires an IEventService to purchase tickets.")
        original_attendee = ticket.attendee
        if ticket.attendee is None:
            ticket.attendee = attendee
        try:
            self.event_service.sell_ticket(ticket.event, ticket)
        except Exception:
            ticket.attendee = original_attendee
            raise
        return attendee


class TicketService(ITicketService):
    connection: ClassVar[Any | None] = None

    def __init__(
        self,
        database_context: DatabaseContext | None = None,
        event_service: IEventService | None = None,
    ) -> None:
        self.database_context = database_context or DatabaseContext()
        self.event_service = event_service
        type(self).connection = self.database_context.connection

    @staticmethod
    def _validate_ticket(ticket: Ticket) -> None:
        if ticket.price.amount < 0:
            raise InvalidTicketPriceError("Ticket price cannot be negative.")
        if ticket.event is None or ticket.event.event_id is None:
            raise ValueError("A ticket must reference a saved event.")
        if ticket.attendee is None or ticket.attendee.attendee_id is None:
            raise ValueError("A ticket must reference a saved attendee.")

    def get_ticket_by_id(self, ticket_id: int) -> Ticket | None:
        with self.database_context.cursor() as cursor:
            cursor.execute(_TICKET_SELECT + " WHERE t.TicketID = ?", (ticket_id,))
            row = cursor.fetchone()
        return _ticket_from_row(row) if row is not None else None

    def get_all_tickets(self) -> list[Ticket]:
        with self.database_context.cursor() as cursor:
            cursor.execute(_TICKET_SELECT + " ORDER BY t.TicketID")
            rows = cursor.fetchall()
        return [_ticket_from_row(row) for row in rows]

    def add_ticket(self, ticket_data: Ticket) -> Ticket:
        return self.issue_ticket(ticket_data)

    def update_ticket(self, ticket_data: Ticket) -> bool:
        if ticket_data.ticket_id is None:
            return False
        self._validate_ticket(ticket_data)
        purchase_date = ticket_data.purchase_date or datetime.now()
        with self.database_context.transaction() as cursor:
            cursor.execute(
                "SELECT EventID FROM dbo.Ticket WHERE TicketID = ?",
                (ticket_data.ticket_id,),
            )
            row = cursor.fetchone()
            if row is None:
                return False
            previous_event_id = row[0]
            next_event_id = ticket_data.event.event_id

            if previous_event_id != next_event_id:
                cursor.execute(
                    "UPDATE e SET TicketsSold = e.TicketsSold + 1 "
                    "FROM dbo.[Event] AS e "
                    "INNER JOIN dbo.Venue AS v ON v.VenueID = e.VenueID "
                    "WHERE e.EventID = ? AND e.TicketsSold < v.Capacity",
                    (next_event_id,),
                )
                if cursor.rowcount != 1:
                    cursor.execute(
                        "SELECT EventID FROM dbo.[Event] WHERE EventID = ?",
                        (next_event_id,),
                    )
                    if cursor.fetchone() is None:
                        raise EventNotFoundError(
                            f"Event with ID {next_event_id} was not found."
                        )
                    raise VenueCapacityExceededError(
                        f"Event with ID {next_event_id} has reached venue capacity."
                    )
                cursor.execute(
                    "UPDATE dbo.[Event] SET TicketsSold = TicketsSold - 1 "
                    "WHERE EventID = ? AND TicketsSold > 0",
                    (previous_event_id,),
                )
                if cursor.rowcount != 1:
                    raise ValueError(
                        f"Event with ID {previous_event_id} has no sold ticket to move."
                    )

            cursor.execute(
                "UPDATE dbo.Ticket SET EventID = ?, AttendeeID = ?, TicketType = ?, "
                "Price = ?, PurchaseDate = ? WHERE TicketID = ?",
                (
                    next_event_id,
                    ticket_data.attendee.attendee_id,
                    ticket_data.ticket_type,
                    ticket_data.price.amount,
                    purchase_date,
                    ticket_data.ticket_id,
                ),
            )
            updated = cursor.rowcount > 0
        if updated:
            ticket_data.purchase_date = purchase_date
        return updated

    def delete_ticket(self, ticket_id: int) -> bool:
        ticket = self.get_ticket_by_id(ticket_id)
        if ticket is None:
            return False
        self.refund_ticket(ticket)
        return True

    def issue_ticket(self, ticket: Ticket) -> Ticket:
        self._validate_ticket(ticket)
        if ticket.is_issued:
            raise ValueError("The ticket has already been issued.")
        if self.event_service is None:
            raise RuntimeError("TicketService requires an IEventService to issue tickets.")
        self.event_service.sell_ticket(ticket.event, ticket)
        return ticket

    def refund_ticket(self, ticket: Ticket) -> Ticket:
        if ticket.ticket_id is None:
            cause = LookupError("Ticket has no saved ID.")
            raise RefundProcessingError(str(cause)) from cause
        try:
            with self.database_context.transaction() as cursor:
                cursor.execute(_TICKET_SELECT + " WHERE t.TicketID = ?", (ticket.ticket_id,))
                row = cursor.fetchone()
                if row is None:
                    cause = LookupError(f"Ticket with ID {ticket.ticket_id} was not found.")
                    raise RefundProcessingError(str(cause)) from cause
                persisted_ticket = _ticket_from_row(row)
                cursor.execute("DELETE FROM dbo.Ticket WHERE TicketID = ?", (ticket.ticket_id,))
                if cursor.rowcount != 1:
                    raise LookupError(
                        f"Ticket with ID {ticket.ticket_id} could not be deleted."
                    )
                cursor.execute(
                    "UPDATE dbo.[Event] SET TicketsSold = TicketsSold - 1 "
                    "WHERE EventID = ? AND TicketsSold > 0",
                    (persisted_ticket.event.event_id,),
                )
                if cursor.rowcount != 1:
                    raise ValueError(
                        f"Event with ID {persisted_ticket.event.event_id} has no sold ticket to refund."
                    )
        except RefundProcessingError:
            raise
        except Exception as cause:
            raise RefundProcessingError(
                f"Refund failed for ticket {ticket.ticket_id}: {cause}"
            ) from cause

        if (
            ticket.event is None
            or ticket.event.event_id != persisted_ticket.event.event_id
        ):
            ticket.event = persisted_ticket.event
        else:
            ticket.event.tickets_sold = persisted_ticket.event.tickets_sold
        if ticket.attendee is None:
            ticket.attendee = persisted_ticket.attendee
        ticket.attendee.tickets = [
            stored_ticket
            for stored_ticket in ticket.attendee.tickets
            if stored_ticket.ticket_id != ticket.ticket_id
        ]
        if not ticket.is_issued:
            ticket.issue()
        ticket._mark_sale_counted()
        ticket.refund()
        return ticket