from __future__ import annotations

from datetime import date, datetime
from typing import TypeVar

from dao.attendee_service import IAttendeeService
from dao.event_service import IEventService
from dao.in_memory_store import InMemoryStore
from dao.ticket_service import ITicketService
from dao.vendor_booking_service import IVendorBookingService
from dao.vendor_service import IVendorService
from dao.venue_service import IVenueService
from entity.attendee import Attendee
from entity.event import Event
from entity.ticket import Ticket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from exception.domain_errors import (
    DuplicateAttendeeError,
    EventNotFoundError,
    InvalidTicketPriceError,
    RefundProcessingError,
    VendorDoubleBookingError,
)

TEntity = TypeVar("TEntity")


def _find_by_id(items: list[TEntity], id_attribute: str, entity_id: int) -> TEntity | None:
    return next(
        (item for item in items if getattr(item, id_attribute) == entity_id),
        None,
    )


def _find_entity(items: list[TEntity], id_attribute: str, entity: TEntity) -> TEntity | None:
    entity_id = getattr(entity, id_attribute)
    if entity_id is None:
        return next((item for item in items if item is entity), None)
    return _find_by_id(items, id_attribute, entity_id)


def _ensure_id(items: list[TEntity], entity: TEntity, id_attribute: str) -> None:
    entity_id = getattr(entity, id_attribute)
    if entity_id is None:
        entity_id = max(
            (getattr(item, id_attribute) or 0 for item in items),
            default=0,
        ) + 1
        setattr(entity, id_attribute, entity_id)
    existing = _find_by_id(items, id_attribute, entity_id)
    if existing is not None and existing is not entity:
        raise ValueError(f"An entity with {id_attribute} {entity_id} already exists.")


def _append(items: list[TEntity], entity: TEntity, id_attribute: str) -> TEntity:
    _ensure_id(items, entity, id_attribute)
    if not any(item is entity for item in items):
        items.append(entity)
    return entity


def _copy_fields(target: TEntity, source: TEntity, fields: tuple[str, ...]) -> None:
    for field in fields:
        setattr(target, field, getattr(source, field))


def _remove(items: list[TEntity], id_attribute: str, entity_id: int) -> TEntity | None:
    for index, entity in enumerate(items):
        if getattr(entity, id_attribute) == entity_id:
            return items.pop(index)
    return None


def _require_event(store: InMemoryStore, event: Event) -> Event:
    canonical = _find_entity(store.events, "event_id", event)
    if canonical is None:
        raise EventNotFoundError(f"Event with ID {event.event_id} was not found.")
    return canonical


def _require_venue(store: InMemoryStore, event: Event) -> Venue:
    if event.venue is None:
        raise ValueError("An event must have a venue.")
    venue = _find_entity(store.venues, "venue_id", event.venue)
    if venue is None:
        raise ValueError(f"Venue with ID {event.venue.venue_id} was not found.")
    return venue


def _sell_ticket(
    store: InMemoryStore,
    event: Event,
    ticket: Ticket,
    attendee: Attendee | None = None,
) -> Event:
    with store.lock:
        return _sell_ticket_locked(store, event, ticket, attendee)


def _sell_ticket_locked(
    store: InMemoryStore,
    event: Event,
    ticket: Ticket,
    attendee: Attendee | None,
) -> Event:
    canonical_event = _require_event(store, event)
    canonical_event.venue = _require_venue(store, canonical_event)
    buyer = ticket.attendee if attendee is None else attendee
    if buyer is None:
        raise ValueError("A ticket must be associated with an attendee before it is sold.")
    buyer = _find_entity(store.attendees, "attendee_id", buyer)
    if buyer is None:
        raise ValueError("The ticket attendee is not registered in this in-memory store.")
    if ticket.price.amount < 0:
        raise InvalidTicketPriceError("Ticket price cannot be negative.")
    if ticket.ticket_id is not None:
        existing_ticket = _find_by_id(store.tickets, "ticket_id", ticket.ticket_id)
        if existing_ticket is not None and existing_ticket is not ticket:
            raise ValueError(f"Ticket with ID {ticket.ticket_id} already exists.")
    canonical_event.sell_ticket(ticket, attendee=buyer)
    _append(store.tickets, ticket, "ticket_id")
    return canonical_event


class _InMemoryService:
    def __init__(self, store: InMemoryStore | None = None) -> None:
        self.store = store if store is not None else InMemoryStore()


class VenueService(_InMemoryService, IVenueService):
    def get_venue_by_id(self, venue_id: int) -> Venue | None:
        return _find_by_id(self.store.venues, "venue_id", venue_id)

    def get_all_venues(self) -> list[Venue]:
        return list(self.store.venues)

    def add_venue(self, venue_data: Venue) -> Venue:
        return _append(self.store.venues, venue_data, "venue_id")

    def update_venue(self, venue_data: Venue) -> bool:
        if venue_data.venue_id is None:
            return False
        current = self.get_venue_by_id(venue_data.venue_id)
        if current is None:
            return False
        for event in self.store.events:
            if (
                event.venue is not None
                and event.venue.venue_id == venue_data.venue_id
                and event.tickets_sold > venue_data.capacity
            ):
                raise ValueError("Venue capacity cannot be less than tickets already sold.")
        _copy_fields(current, venue_data, ("venue_name", "city", "capacity"))
        return True

    def delete_venue(self, venue_id: int) -> bool:
        if any(
            event.venue is not None and event.venue.venue_id == venue_id
            for event in self.store.events
        ):
            raise ValueError("A venue referenced by an event cannot be deleted.")
        return _remove(self.store.venues, "venue_id", venue_id) is not None

    def has_available_capacity(
        self,
        venue: Venue,
        requested: int,
        already_sold: int,
    ) -> bool:
        return venue.has_available_capacity(requested, already_sold)


class EventService(_InMemoryService, IEventService):
    def get_event_by_id(self, event_id: int) -> Event:
        event = _find_by_id(self.store.events, "event_id", event_id)
        if event is None:
            raise EventNotFoundError(f"Event with ID {event_id} was not found.")
        return event

    def get_all_events(self) -> list[Event]:
        return list(self.store.events)

    def add_event(self, event_data: Event) -> Event:
        event_data.venue = _require_venue(self.store, event_data)
        return _append(self.store.events, event_data, "event_id")

    def update_event(self, event_data: Event) -> bool:
        if event_data.event_id is None:
            return False
        current = self._get_event_if_present(event_data.event_id)
        if current is None:
            return False
        event_data.venue = _require_venue(self.store, event_data)
        _copy_fields(
            current,
            event_data,
            ("event_name", "venue", "event_date", "tickets_sold", "status"),
        )
        return True

    def _get_event_if_present(self, event_id: int) -> Event | None:
        return _find_by_id(self.store.events, "event_id", event_id)

    def delete_event(self, event_id: int) -> bool:
        if self._get_event_if_present(event_id) is None:
            return False
        if any(
            ticket.event is not None and ticket.event.event_id == event_id
            for ticket in self.store.tickets
        ) or any(
            booking.event is not None and booking.event.event_id == event_id
            for booking in self.store.vendor_bookings
        ):
            raise ValueError("An event referenced by a ticket or booking cannot be deleted.")
        return _remove(self.store.events, "event_id", event_id) is not None

    def sell_ticket(self, event: Event, ticket: Ticket) -> Event:
        return _sell_ticket(self.store, event, ticket)

    def cancel_event(self, event: Event) -> Event:
        canonical = _require_event(self.store, event)
        canonical.cancel()
        return canonical

    def get_remaining_capacity(self, event: Event) -> int:
        return _require_event(self.store, event).get_remaining_capacity()


class AttendeeService(_InMemoryService, IAttendeeService):
    def get_attendee_by_id(self, attendee_id: int) -> Attendee | None:
        return _find_by_id(self.store.attendees, "attendee_id", attendee_id)

    def get_all_attendees(self) -> list[Attendee]:
        return list(self.store.attendees)

    def add_attendee(self, attendee_data: Attendee) -> Attendee:
        duplicate = next(
            (
                attendee
                for attendee in self.store.attendees
                if attendee.email.casefold() == attendee_data.email.casefold()
            ),
            None,
        )
        if duplicate is not None:
            raise DuplicateAttendeeError(
                f"An attendee with email '{attendee_data.email}' is already registered."
            )
        return _append(self.store.attendees, attendee_data, "attendee_id")

    def update_attendee(self, attendee_data: Attendee) -> bool:
        if attendee_data.attendee_id is None:
            return False
        current = self.get_attendee_by_id(attendee_data.attendee_id)
        if current is None:
            return False
        duplicate = next(
            (
                attendee
                for attendee in self.store.attendees
                if attendee.attendee_id != attendee_data.attendee_id
                and attendee.email.casefold() == attendee_data.email.casefold()
            ),
            None,
        )
        if duplicate is not None:
            raise DuplicateAttendeeError(
                f"An attendee with email '{attendee_data.email}' is already registered."
            )
        _copy_fields(current, attendee_data, ("first_name", "last_name", "email"))
        return True

    def delete_attendee(self, attendee_id: int) -> bool:
        if any(
            ticket.attendee is not None and ticket.attendee.attendee_id == attendee_id
            for ticket in self.store.tickets
        ):
            raise ValueError("An attendee referenced by a ticket cannot be deleted.")
        return _remove(self.store.attendees, "attendee_id", attendee_id) is not None

    def purchase_ticket(self, attendee: Attendee, ticket: Ticket) -> Attendee:
        canonical = _find_entity(self.store.attendees, "attendee_id", attendee)
        if canonical is None:
            raise ValueError(f"Attendee with ID {attendee.attendee_id} was not found.")
        if ticket.attendee is not None and ticket.attendee.attendee_id != canonical.attendee_id:
            raise ValueError("The ticket belongs to a different attendee.")
        if ticket.event is None:
            raise ValueError("The ticket must be associated with an event before purchase.")
        _sell_ticket(self.store, ticket.event, ticket, attendee=canonical)
        return canonical


class TicketService(_InMemoryService, ITicketService):
    def get_ticket_by_id(self, ticket_id: int) -> Ticket | None:
        return _find_by_id(self.store.tickets, "ticket_id", ticket_id)

    def get_all_tickets(self) -> list[Ticket]:
        return list(self.store.tickets)

    def _validate_relations(self, ticket: Ticket) -> tuple[Event, Attendee]:
        if ticket.price.amount < 0:
            raise InvalidTicketPriceError("Ticket price cannot be negative.")
        if ticket.event is None:
            raise ValueError("A ticket must be associated with an event.")
        if ticket.attendee is None:
            raise ValueError("A ticket must be associated with an attendee.")
        event = _require_event(self.store, ticket.event)
        attendee = _find_entity(self.store.attendees, "attendee_id", ticket.attendee)
        if attendee is None:
            raise ValueError(f"Attendee with ID {ticket.attendee.attendee_id} was not found.")
        ticket.event = event
        ticket.attendee = attendee
        return event, attendee

    def add_ticket(self, ticket_data: Ticket) -> Ticket:
        return self.issue_ticket(ticket_data)

    def update_ticket(self, ticket_data: Ticket) -> bool:
        if ticket_data.ticket_id is None:
            return False
        current = self.get_ticket_by_id(ticket_data.ticket_id)
        if current is None:
            return False
        self._validate_relations(ticket_data)
        _copy_fields(current, ticket_data, ("event", "attendee", "price", "purchase_date"))
        return True

    def delete_ticket(self, ticket_id: int) -> bool:
        ticket = self.get_ticket_by_id(ticket_id)
        if ticket is None:
            return False
        if ticket.is_issued:
            self.refund_ticket(ticket)
        return _remove(self.store.tickets, "ticket_id", ticket_id) is not None

    def issue_ticket(self, ticket: Ticket) -> Ticket:
        if ticket.is_issued:
            raise ValueError("The ticket has already been issued.")
        event, _ = self._validate_relations(ticket)
        _sell_ticket(self.store, event, ticket)
        return ticket

    def refund_ticket(self, ticket: Ticket) -> Ticket:
        with self.store.lock:
            stored = _find_entity(self.store.tickets, "ticket_id", ticket)
            if stored is None:
                cause = LookupError(f"Ticket with ID {ticket.ticket_id} was not found.")
                raise RefundProcessingError(str(cause)) from cause
            try:
                stored.refund()
            except Exception as cause:
                raise RefundProcessingError(
                    f"Refund failed for ticket {stored.ticket_id}: {cause}"
                ) from cause
            return stored


class VendorService(_InMemoryService, IVendorService):
    def get_vendor_by_id(self, vendor_id: int) -> Vendor | None:
        return _find_by_id(self.store.vendors, "vendor_id", vendor_id)

    def get_all_vendors(self) -> list[Vendor]:
        return list(self.store.vendors)

    def add_vendor(self, vendor_data: Vendor) -> Vendor:
        return _append(self.store.vendors, vendor_data, "vendor_id")

    def update_vendor(self, vendor_data: Vendor) -> bool:
        if vendor_data.vendor_id is None:
            return False
        current = self.get_vendor_by_id(vendor_data.vendor_id)
        if current is None:
            return False
        _copy_fields(current, vendor_data, ("vendor_name", "service_type"))
        return True

    def delete_vendor(self, vendor_id: int) -> bool:
        if any(
            booking.vendor is not None and booking.vendor.vendor_id == vendor_id
            for booking in self.store.vendor_bookings
        ):
            raise ValueError("A vendor referenced by a booking cannot be deleted.")
        return _remove(self.store.vendors, "vendor_id", vendor_id) is not None

    def is_available(self, vendor: Vendor, requested_date: date | datetime) -> bool:
        canonical = _find_entity(self.store.vendors, "vendor_id", vendor)
        if canonical is None:
            raise ValueError(f"Vendor with ID {vendor.vendor_id} was not found.")
        return canonical.is_available(requested_date)


class VendorBookingService(_InMemoryService, IVendorBookingService):
    @staticmethod
    def _booking_date(booking: VendorBooking) -> date | None:
        if booking.event is not None and booking.event.event_date is not None:
            return booking.event.event_date.date()
        return booking.booking_date

    def _prepare_booking(self, booking: VendorBooking) -> tuple[Event, Vendor]:
        if booking.event is None:
            raise ValueError("A vendor booking must reference an event.")
        event = _require_event(self.store, booking.event)
        if booking.vendor is None:
            raise ValueError("A vendor booking must reference a vendor.")
        vendor = _find_entity(self.store.vendors, "vendor_id", booking.vendor)
        if vendor is None:
            raise ValueError(f"Vendor with ID {booking.vendor.vendor_id} was not found.")
        booking.event = event
        booking.vendor = vendor
        if booking.cost.amount < 0:
            raise ValueError("Vendor booking cost cannot be negative.")
        if event.event_date is None:
            raise ValueError("The event must have a date before confirming a vendor booking.")
        return event, vendor

    def _raise_if_double_booked(
        self,
        booking: VendorBooking,
        vendor: Vendor,
    ) -> None:
        requested_date = self._booking_date(booking)
        for existing in vendor.bookings:
            if existing is booking:
                continue
            if self._booking_date(existing) == requested_date:
                conflicting_name = (
                    existing.event.event_name
                    if existing.event is not None
                    else "another event"
                )
                raise VendorDoubleBookingError(
                    f"Vendor '{vendor.vendor_name}' is already booked for "
                    f"'{conflicting_name}' on {requested_date}."
                )

    def get_vendor_booking_by_id(self, booking_id: int) -> VendorBooking | None:
        return _find_by_id(self.store.vendor_bookings, "booking_id", booking_id)

    def get_all_vendor_bookings(self) -> list[VendorBooking]:
        return list(self.store.vendor_bookings)

    def _confirm_and_store(self, booking: VendorBooking) -> VendorBooking:
        existing = (
            _find_by_id(self.store.vendor_bookings, "booking_id", booking.booking_id)
            if booking.booking_id is not None
            else None
        )
        if existing is not None and existing is not booking:
            raise ValueError(f"Booking with ID {booking.booking_id} already exists.")
        event, vendor = self._prepare_booking(booking)
        self._raise_if_double_booked(booking, vendor)
        _ensure_id(self.store.vendor_bookings, booking, "booking_id")
        try:
            booking.confirm()
        except ValueError as cause:
            conflicting = next(
                (
                    item
                    for item in vendor.bookings
                    if item is not booking
                    and self._booking_date(item) == self._booking_date(booking)
                ),
                None,
            )
            if conflicting is not None:
                name = conflicting.event.event_name if conflicting.event else "another event"
                raise VendorDoubleBookingError(
                    f"Vendor '{vendor.vendor_name}' is already booked for '{name}'."
                ) from cause
            raise
        return _append(self.store.vendor_bookings, booking, "booking_id")

    def add_vendor_booking(self, booking_data: VendorBooking) -> VendorBooking:
        return self._confirm_and_store(booking_data)

    def update_vendor_booking(self, booking_data: VendorBooking) -> bool:
        if booking_data.booking_id is None:
            return False
        index = next(
            (
                i
                for i, current in enumerate(self.store.vendor_bookings)
                if current.booking_id == booking_data.booking_id
            ),
            None,
        )
        if index is None:
            return False
        previous = self.store.vendor_bookings[index]
        previous_vendor = previous.vendor
        previous_fields = (
            previous.event,
            previous.vendor,
            previous.booking_date,
            previous.cost,
        )
        if previous_vendor is not None:
            previous_vendor.bookings = [
                item for item in previous_vendor.bookings if item is not previous
            ]
        try:
            booking_data.booking_id = previous.booking_id
            event, vendor = self._prepare_booking(booking_data)
            self._raise_if_double_booked(booking_data, vendor)
            booking_data.confirm()
        except Exception:
            current_vendor = booking_data.vendor
            if current_vendor is not None:
                current_vendor.bookings = [
                    item for item in current_vendor.bookings if item is not booking_data
                ]
            previous.event, previous.vendor, previous.booking_date, previous.cost = previous_fields
            if previous_vendor is not None and previous not in previous_vendor.bookings:
                previous_vendor.bookings = [*previous_vendor.bookings, previous]
            raise
        _copy_fields(previous, booking_data, ("event", "vendor", "booking_date", "cost"))
        vendor.bookings = [
            previous if item is booking_data else item
            for item in vendor.bookings
        ]
        return True

    def delete_vendor_booking(self, booking_id: int) -> bool:
        booking = _remove(self.store.vendor_bookings, "booking_id", booking_id)
        if booking is None:
            return False
        if booking.vendor is not None:
            booking.vendor.bookings = [
                item for item in booking.vendor.bookings if item is not booking
            ]
        return True

    def confirm_booking(self, booking: VendorBooking) -> VendorBooking:
        existing = (
            _find_by_id(self.store.vendor_bookings, "booking_id", booking.booking_id)
            if booking.booking_id is not None
            else None
        )
        if existing is booking:
            booking.confirm()
            return booking
        return self._confirm_and_store(booking)