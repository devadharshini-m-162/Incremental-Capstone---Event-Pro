import unittest
from datetime import datetime, timedelta
from decimal import Decimal

from dao.in_memory_services import (
    AttendeeService,
    EventService,
    TicketService,
    VendorBookingService,
    VendorService,
    VenueService,
)
from dao.in_memory_store import InMemoryStore
from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.money import Money
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from exception import (
    DuplicateAttendeeError,
    EventCancellationError,
    EventNotFoundError,
    InvalidTicketPriceError,
    RefundProcessingError,
    VendorDoubleBookingError,
    VenueCapacityExceededError,
)


class InMemoryServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = InMemoryStore()
        self.venues = VenueService(self.store)
        self.events = EventService(self.store)
        self.attendees = AttendeeService(self.store)
        self.tickets = TicketService(self.store)
        self.vendors = VendorService(self.store)
        self.bookings = VendorBookingService(self.store)

    def add_venue(self, capacity: int = 5) -> Venue:
        return self.venues.add_venue(
            Venue(venue_name="Civic Hall", city="Portland", capacity=capacity)
        )

    def add_event(
        self,
        venue: Venue,
        name: str = "Community Forum",
        event_date: datetime | None = None,
        tickets_sold: int = 0,
    ) -> Event:
        return self.events.add_event(
            Event(
                event_name=name,
                venue=venue,
                event_date=event_date or datetime.now() + timedelta(days=2),
                tickets_sold=tickets_sold,
            )
        )

    def test_venue_crud_capacity_and_composition(self) -> None:
        venue = self.add_venue(capacity=10)
        event = self.add_event(venue)
        updated = Venue(venue_id=venue.venue_id, venue_name="Updated Hall", city="Portland", capacity=8)

        self.assertTrue(self.venues.has_available_capacity(venue, 2, 8))
        self.assertFalse(self.venues.has_available_capacity(venue, 1, 10))
        self.assertTrue(self.venues.update_venue(updated))
        self.assertIs(event.venue, venue)
        self.assertEqual(event.venue.venue_name, "Updated Hall")
        self.assertTrue(self.events.delete_event(event.event_id))
        self.assertTrue(self.venues.delete_venue(venue.venue_id))
        self.assertFalse(self.venues.delete_venue(venue.venue_id))

    def test_event_crud_and_missing_event_error(self) -> None:
        venue = self.add_venue()
        event = self.add_event(venue)
        self.assertIs(self.events.get_event_by_id(event.event_id), event)
        self.assertEqual(self.events.get_all_events(), [event])
        with self.assertRaises(EventNotFoundError):
            self.events.get_event_by_id(999)

        updated = Event(
            event_id=event.event_id,
            event_name="Updated Forum",
            venue=venue,
            event_date=event.event_date,
        )
        self.assertTrue(self.events.update_event(updated))
        self.assertIs(self.events.get_event_by_id(event.event_id), event)
        self.assertEqual(event.event_name, "Updated Forum")
        self.assertTrue(self.events.delete_event(event.event_id))

    def test_attendee_crud_and_duplicate_email_error(self) -> None:
        attendee = self.attendees.add_attendee(
            Attendee(first_name="Ari", last_name="Shah", email="ari@example.com")
        )
        self.assertIs(self.attendees.get_attendee_by_id(attendee.attendee_id), attendee)
        self.assertEqual(self.attendees.get_all_attendees(), [attendee])
        with self.assertRaises(DuplicateAttendeeError):
            self.attendees.add_attendee(
                Attendee(email="ARI@example.com")
            )

        updated = Attendee(attendee_id=attendee.attendee_id, email="new@example.com")
        self.assertTrue(self.attendees.update_attendee(updated))
        self.assertEqual(attendee.email, "new@example.com")
        self.assertTrue(self.attendees.delete_attendee(attendee.attendee_id))

    def test_ticket_sale_capacity_refund_and_invalid_price_errors(self) -> None:
        venue = self.add_venue(capacity=1)
        event = self.add_event(venue)
        attendee = self.attendees.add_attendee(Attendee(email="buyer@example.com"))
        ticket = GeneralAdmissionTicket(
            event=event,
            attendee=attendee,
            price=Money(Decimal("25.00")),
        )

        self.assertIs(self.attendees.purchase_ticket(attendee, ticket), attendee)
        self.assertEqual(event.tickets_sold, 1)
        self.assertIs(self.tickets.get_ticket_by_id(ticket.ticket_id), ticket)
        rejected_ticket = GeneralAdmissionTicket(event=event)
        with self.assertRaises(VenueCapacityExceededError):
            self.attendees.purchase_ticket(attendee, rejected_ticket)
        self.assertIsNone(rejected_ticket.attendee)
        self.assertFalse(rejected_ticket.is_issued)
        self.assertEqual(event.tickets_sold, 1)

        with self.assertRaises(ValueError):
            self.events.sell_ticket(event, GeneralAdmissionTicket(event=event))

        updated_ticket = GeneralAdmissionTicket(
            ticket_id=ticket.ticket_id,
            event=event,
            attendee=attendee,
            price=Money(Decimal("30.00")),
        )
        self.assertTrue(self.tickets.update_ticket(updated_ticket))
        self.assertIs(self.tickets.get_ticket_by_id(ticket.ticket_id), ticket)
        self.assertEqual(ticket.price.amount, Decimal("30.00"))

        with self.assertRaises(InvalidTicketPriceError):
            GeneralAdmissionTicket(price=Decimal("-0.01"))
        self.assertEqual(GeneralAdmissionTicket(price=Decimal("0.00")).price.amount, Decimal("0.00"))
        self.assertIs(self.tickets.refund_ticket(ticket), ticket)
        self.assertEqual(event.tickets_sold, 0)
        self.assertTrue(self.tickets.delete_ticket(ticket.ticket_id))

    def test_refund_error_preserves_cause(self) -> None:
        unsaved_ticket = GeneralAdmissionTicket()
        with self.assertRaises(RefundProcessingError) as raised:
            self.tickets.refund_ticket(unsaved_ticket)
        self.assertIsInstance(raised.exception.__cause__, LookupError)

    def test_event_cancellation_error_and_valid_cancellation(self) -> None:
        venue = self.add_venue()
        past_event = self.add_event(
            venue,
            name="Past Event",
            event_date=datetime.now() - timedelta(days=1),
        )
        with self.assertRaises(EventCancellationError):
            self.events.cancel_event(past_event)

        future_event = self.add_event(venue)
        self.assertEqual(self.events.cancel_event(future_event).status, "Cancelled")
        with self.assertRaises(EventCancellationError) as raised:
            self.events.cancel_event(future_event)
        self.assertIn("Cancelled", str(raised.exception))

    def test_vendor_and_booking_crud_and_double_booking_error(self) -> None:
        venue = self.add_venue()
        event_date = datetime.now() + timedelta(days=3)
        first_event = self.add_event(venue, "First Event", event_date)
        second_event = self.add_event(venue, "Second Event", event_date)
        vendor = self.vendors.add_vendor(
            Vendor(vendor_name="Northline Catering", service_type="Catering")
        )
        other_vendor = self.vendors.add_vendor(
            Vendor(vendor_name="ClearTone Audio", service_type="Audio")
        )
        first_booking = self.bookings.add_vendor_booking(
            VendorBooking(
                event=first_event,
                vendor=vendor,
                booking_date=event_date.date(),
                cost=Decimal("500.00"),
            )
        )
        self.assertTrue(self.vendors.is_available(other_vendor, event_date))
        self.assertFalse(self.vendors.is_available(vendor, event_date))
        self.assertIs(
            self.bookings.get_vendor_booking_by_id(first_booking.booking_id),
            first_booking,
        )

        with self.assertRaises(VendorDoubleBookingError) as raised:
            self.bookings.add_vendor_booking(
                VendorBooking(
                    event=second_event,
                    vendor=vendor,
                    booking_date=event_date.date(),
                )
            )
        self.assertIn("First Event", str(raised.exception))

        second_booking = self.bookings.confirm_booking(
            VendorBooking(
                event=second_event,
                vendor=other_vendor,
                booking_date=event_date.date(),
            )
        )
        update = VendorBooking(
            booking_id=second_booking.booking_id,
            event=second_event,
            vendor=other_vendor,
            booking_date=event_date.date(),
            cost=Decimal("200.00"),
        )
        self.assertTrue(self.bookings.update_vendor_booking(update))
        self.assertIs(
            self.bookings.get_vendor_booking_by_id(second_booking.booking_id),
            second_booking,
        )
        self.assertEqual(second_booking.cost.amount, Decimal("200.00"))
        self.assertTrue(self.bookings.delete_vendor_booking(second_booking.booking_id))
        self.assertTrue(self.vendors.update_vendor(
            Vendor(vendor_id=other_vendor.vendor_id, vendor_name="Updated Audio", service_type="Audio")
        ))
        self.assertEqual(other_vendor.vendor_name, "Updated Audio")
        with self.assertRaises(ValueError):
            self.vendors.delete_vendor(vendor.vendor_id)
        self.assertTrue(self.bookings.delete_vendor_booking(first_booking.booking_id))
        self.assertTrue(self.vendors.delete_vendor(vendor.vendor_id))


if __name__ == "__main__":
    unittest.main()