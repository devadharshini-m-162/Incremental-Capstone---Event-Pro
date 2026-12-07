from __future__ import annotations

from datetime import datetime
from typing import Any, ClassVar

from dao.event_service import IEventService
from dao.venue_service import IVenueService
from entity.event import Event
from entity.ticket import Ticket
from entity.venue import Venue
from exception.domain_errors import (
    EventNotFoundError,
    InvalidTicketPriceError,
    VenueCapacityExceededError,
)
from util.database_context import DatabaseContext


def _venue_from_row(row: Any) -> Venue:
    return Venue(row[0], row[1], row[2], row[3])


def _event_from_row(row: Any) -> Event:
    venue = Venue(row[2], row[3], row[4], row[5])
    return Event(row[0], row[1], venue, row[6], row[7], row[8])


_EVENT_SELECT = """
    SELECT e.EventID, e.EventName, v.VenueID, v.VenueName, v.City, v.Capacity,
           e.EventDate, e.TicketsSold, e.[Status]
    FROM dbo.[Event] AS e
    INNER JOIN dbo.Venue AS v ON v.VenueID = e.VenueID
"""


class VenueService(IVenueService):
    connection: ClassVar[Any | None] = None

    def __init__(self, database_context: DatabaseContext | None = None) -> None:
        self.database_context = database_context or DatabaseContext()
        type(self).connection = self.database_context.connection

    def get_venue_by_id(self, venue_id: int) -> Venue | None:
        with self.database_context.cursor() as cursor:
            cursor.execute(
                "SELECT VenueID, VenueName, City, Capacity "
                "FROM dbo.Venue WHERE VenueID = ?",
                (venue_id,),
            )
            row = cursor.fetchone()
        return _venue_from_row(row) if row is not None else None

    def get_all_venues(self) -> list[Venue]:
        with self.database_context.cursor() as cursor:
            cursor.execute(
                "SELECT VenueID, VenueName, City, Capacity "
                "FROM dbo.Venue ORDER BY VenueID"
            )
            rows = cursor.fetchall()
        return [_venue_from_row(row) for row in rows]

    def add_venue(self, venue_data: Venue) -> Venue:
        if venue_data.capacity <= 0:
            raise ValueError("Venue capacity must be greater than zero.")
        with self.database_context.transaction() as cursor:
            cursor.execute(
                "INSERT INTO dbo.Venue (VenueName, City, Capacity) "
                "OUTPUT INSERTED.VenueID VALUES (?, ?, ?)",
                (venue_data.venue_name, venue_data.city, venue_data.capacity),
            )
            row = cursor.fetchone()
            venue_data.venue_id = row[0]
        return venue_data

    def update_venue(self, venue_data: Venue) -> bool:
        if venue_data.venue_id is None:
            return False
        if venue_data.capacity <= 0:
            raise ValueError("Venue capacity must be greater than zero.")
        with self.database_context.transaction() as cursor:
            cursor.execute(
                "SELECT MAX(TicketsSold) FROM dbo.[Event] WHERE VenueID = ?",
                (venue_data.venue_id,),
            )
            row = cursor.fetchone()
            max_tickets_sold = row[0] or 0
            if max_tickets_sold > venue_data.capacity:
                raise ValueError("Venue capacity cannot be less than tickets already sold.")
            cursor.execute(
                "UPDATE dbo.Venue SET VenueName = ?, City = ?, Capacity = ? "
                "WHERE VenueID = ?",
                (
                    venue_data.venue_name,
                    venue_data.city,
                    venue_data.capacity,
                    venue_data.venue_id,
                ),
            )
            return cursor.rowcount > 0

    def delete_venue(self, venue_id: int) -> bool:
        with self.database_context.transaction() as cursor:
            cursor.execute("DELETE FROM dbo.Venue WHERE VenueID = ?", (venue_id,))
            return cursor.rowcount > 0

    def has_available_capacity(
        self,
        venue: Venue,
        requested: int,
        already_sold: int,
    ) -> bool:
        return venue.has_available_capacity(requested, already_sold)


class EventService(IEventService):
    connection: ClassVar[Any | None] = None

    def __init__(self, database_context: DatabaseContext | None = None) -> None:
        self.database_context = database_context or DatabaseContext()
        type(self).connection = self.database_context.connection

    def get_event_by_id(self, event_id: int) -> Event:
        with self.database_context.cursor() as cursor:
            cursor.execute(_EVENT_SELECT + " WHERE e.EventID = ?", (event_id,))
            row = cursor.fetchone()
        if row is None:
            raise EventNotFoundError(f"Event with ID {event_id} was not found.")
        return _event_from_row(row)

    def get_all_events(self) -> list[Event]:
        with self.database_context.cursor() as cursor:
            cursor.execute(_EVENT_SELECT + " ORDER BY e.EventID")
            rows = cursor.fetchall()
        return [_event_from_row(row) for row in rows]

    def add_event(self, event_data: Event) -> Event:
        if event_data.venue is None or event_data.venue.venue_id is None:
            raise ValueError("An event must reference a saved venue.")
        if event_data.event_date is None:
            raise ValueError("An event date is required.")
        if event_data.tickets_sold < 0:
            raise ValueError("Tickets sold cannot be negative.")

        with self.database_context.transaction() as cursor:
            cursor.execute(
                "SELECT VenueID, VenueName, City, Capacity "
                "FROM dbo.Venue WHERE VenueID = ?",
                (event_data.venue.venue_id,),
            )
            venue_row = cursor.fetchone()
            if venue_row is None:
                raise ValueError(
                    f"Venue with ID {event_data.venue.venue_id} was not found."
                )
            venue = _venue_from_row(venue_row)
            if not venue.has_available_capacity(0, event_data.tickets_sold):
                raise ValueError("Tickets sold cannot exceed venue capacity.")
            cursor.execute(
                "INSERT INTO dbo.[Event] "
                "(EventName, VenueID, EventDate, TicketsSold, [Status]) "
                "OUTPUT INSERTED.EventID VALUES (?, ?, ?, ?, ?)",
                (
                    event_data.event_name,
                    venue.venue_id,
                    event_data.event_date,
                    event_data.tickets_sold,
                    event_data.status,
                ),
            )
            event_data.event_id = cursor.fetchone()[0]
            event_data.venue = venue
        return event_data

    def update_event(self, event_data: Event) -> bool:
        if event_data.event_id is None:
            return False
        if event_data.venue is None or event_data.venue.venue_id is None:
            raise ValueError("An event must reference a saved venue.")
        if event_data.event_date is None:
            raise ValueError("An event date is required.")
        if event_data.tickets_sold < 0:
            raise ValueError("Tickets sold cannot be negative.")

        with self.database_context.transaction() as cursor:
            cursor.execute(
                "SELECT VenueID, VenueName, City, Capacity "
                "FROM dbo.Venue WHERE VenueID = ?",
                (event_data.venue.venue_id,),
            )
            venue_row = cursor.fetchone()
            if venue_row is None:
                raise ValueError(
                    f"Venue with ID {event_data.venue.venue_id} was not found."
                )
            venue = _venue_from_row(venue_row)
            if not venue.has_available_capacity(0, event_data.tickets_sold):
                raise ValueError("Tickets sold cannot exceed venue capacity.")
            cursor.execute(
                "UPDATE dbo.[Event] SET EventName = ?, VenueID = ?, EventDate = ?, "
                "TicketsSold = ?, [Status] = ? WHERE EventID = ?",
                (
                    event_data.event_name,
                    venue.venue_id,
                    event_data.event_date,
                    event_data.tickets_sold,
                    event_data.status,
                    event_data.event_id,
                ),
            )
            updated = cursor.rowcount > 0
            if updated:
                event_data.venue = venue
            return updated

    def delete_event(self, event_id: int) -> bool:
        with self.database_context.transaction() as cursor:
            cursor.execute("DELETE FROM dbo.[Event] WHERE EventID = ?", (event_id,))
            return cursor.rowcount > 0

    def sell_ticket(self, event: Event, ticket: Ticket) -> Event:
        if event.event_id is None:
            raise EventNotFoundError("Event must have a saved ID before selling tickets.")
        if ticket.event is not None and ticket.event.event_id not in (None, event.event_id):
            raise ValueError("The ticket belongs to a different event.")
        if ticket.attendee is None or ticket.attendee.attendee_id is None:
            raise ValueError("A ticket must reference a saved attendee.")
        if ticket.price.amount < 0:
            raise InvalidTicketPriceError("Ticket price cannot be negative.")
        if ticket.is_issued:
            raise ValueError("The ticket has already been issued.")

        with self.database_context.transaction() as cursor:
            cursor.execute(_EVENT_SELECT + " WHERE e.EventID = ?", (event.event_id,))
            event_row = cursor.fetchone()
            if event_row is None:
                raise EventNotFoundError(f"Event with ID {event.event_id} was not found.")
            canonical_event = _event_from_row(event_row)
            cursor.execute(
                "UPDATE e SET TicketsSold = e.TicketsSold + 1 "
                "FROM dbo.[Event] AS e "
                "INNER JOIN dbo.Venue AS v ON v.VenueID = e.VenueID "
                "WHERE e.EventID = ? AND e.TicketsSold < v.Capacity",
                (event.event_id,),
            )
            if cursor.rowcount != 1:
                raise VenueCapacityExceededError(
                    f"Event '{canonical_event.event_name}' has reached venue capacity."
                )

            purchase_date = ticket.purchase_date or datetime.now()
            cursor.execute(
                "INSERT INTO dbo.Ticket "
                "(EventID, AttendeeID, TicketType, Price, PurchaseDate) "
                "OUTPUT INSERTED.TicketID VALUES (?, ?, ?, ?, ?)",
                (
                    event.event_id,
                    ticket.attendee.attendee_id,
                    ticket.ticket_type,
                    ticket.price.amount,
                    purchase_date,
                ),
            )
            ticket.ticket_id = cursor.fetchone()[0]

        canonical_event.tickets_sold += 1
        ticket.event = canonical_event
        ticket.purchase_date = purchase_date
        ticket.issue()
        ticket._mark_sale_counted()
        ticket.attendee.tickets = [*ticket.attendee.tickets, ticket]
        return canonical_event

    def cancel_event(self, event: Event) -> Event:
        if event.event_id is None:
            raise EventNotFoundError("Event must have a saved ID before it can be cancelled.")
        with self.database_context.transaction() as cursor:
            cursor.execute(_EVENT_SELECT + " WHERE e.EventID = ?", (event.event_id,))
            row = cursor.fetchone()
            if row is None:
                raise EventNotFoundError(f"Event with ID {event.event_id} was not found.")
            canonical_event = _event_from_row(row)
            canonical_event.cancel()
            cursor.execute(
                "UPDATE dbo.[Event] SET [Status] = ? WHERE EventID = ?",
                (canonical_event.status, canonical_event.event_id),
            )
            if cursor.rowcount != 1:
                raise EventNotFoundError(
                    f"Event with ID {canonical_event.event_id} was not found."
                )
        event.status = canonical_event.status
        return event

    def get_remaining_capacity(self, event: Event) -> int:
        if event.event_id is None:
            raise EventNotFoundError("Event must have a saved ID to check capacity.")
        with self.database_context.cursor() as cursor:
            cursor.execute(
                "SELECT v.Capacity - e.TicketsSold "
                "FROM dbo.[Event] AS e "
                "INNER JOIN dbo.Venue AS v ON v.VenueID = e.VenueID "
                "WHERE e.EventID = ?",
                (event.event_id,),
            )
            row = cursor.fetchone()
        if row is None:
            raise EventNotFoundError(f"Event with ID {event.event_id} was not found.")
        return row[0]