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
from exception import RefundProcessingError
from util.concurrency_scenarios import ConcurrencyScenarios


class FailingTicketService:
    def __init__(self, delegate: TicketService, failing_ticket: GeneralAdmissionTicket) -> None:
        self._delegate = delegate
        self._failing_ticket = failing_ticket

    def refund_ticket(self, ticket: GeneralAdmissionTicket) -> GeneralAdmissionTicket:
        if ticket is self._failing_ticket:
            raise RefundProcessingError("Simulated persistent refund failure.")
        return self._delegate.refund_ticket(ticket)


class ConcurrencyScenarioTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = InMemoryStore()
        self.venues = VenueService(self.store)
        self.events = EventService(self.store)
        self.attendees = AttendeeService(self.store)
        self.tickets = TicketService(self.store)
        self.vendors = VendorService(self.store)
        self.bookings = VendorBookingService(self.store)
        self.event_date = datetime.now() + timedelta(days=5)
        self.venue = self.venues.add_venue(
            Venue(venue_name="Civic Hall", city="Portland", capacity=10)
        )
        self.event = self.events.add_event(
            Event(
                event_name="Concurrency Forum",
                venue=self.venue,
                event_date=self.event_date,
            )
        )

    def make_tickets(self, count: int) -> list[GeneralAdmissionTicket]:
        tickets = []
        for index in range(count):
            attendee = self.attendees.add_attendee(
                Attendee(email=f"person{index}@example.com")
            )
            tickets.append(
                GeneralAdmissionTicket(
                    event=self.event,
                    attendee=attendee,
                    price=Money(Decimal("15.00")),
                )
            )
        return tickets

    def test_parallel_ticket_sales_never_oversell(self) -> None:
        self.venue.capacity = 3
        tickets = self.make_tickets(20)
        result = ConcurrencyScenarios.parallel_ticket_sales(
            self.event,
            tickets,
            self.events,
            max_workers=8,
        )

        self.assertEqual(result.successful_sales, 3)
        self.assertEqual(result.rejected_sales, 17)
        self.assertEqual(result.remaining_capacity, 0)
        self.assertLessEqual(result.started_at, result.finished_at)
        self.assertEqual(len(self.store.tickets), 3)

    def test_bulk_refunds_retry_and_aggregate_failures(self) -> None:
        tickets = self.make_tickets(3)
        for ticket in tickets:
            self.tickets.add_ticket(ticket)
        self.event.cancel()
        unsold_ticket = GeneralAdmissionTicket(event=self.event)

        result = ConcurrencyScenarios.bulk_refund_cancelled_event(
            self.event,
            [*tickets, unsold_ticket],
            FailingTicketService(self.tickets, tickets[1]),
            max_workers=3,
            max_retries=1,
        )

        self.assertEqual(result.successful_refunds, 2)
        self.assertEqual(len(result.failures), 1)
        self.assertEqual(result.failures[0].ticket_id, tickets[1].ticket_id)
        self.assertEqual(self.event.tickets_sold, 1)

        retry = ConcurrencyScenarios.bulk_refund_cancelled_event(
            self.event,
            [tickets[1]],
            self.tickets,
            max_workers=1,
        )
        self.assertEqual(retry.successful_refunds, 1)
        self.assertEqual(self.event.tickets_sold, 0)

    def test_vendor_availability_sweep_is_concurrent_and_complete(self) -> None:
        booked_vendor = self.vendors.add_vendor(
            Vendor(vendor_name="Booked Vendor", service_type="Catering")
        )
        available_vendor = self.vendors.add_vendor(
            Vendor(vendor_name="Available Vendor", service_type="Audio")
        )
        self.bookings.add_vendor_booking(
            VendorBooking(
                event=self.event,
                vendor=booked_vendor,
                booking_date=self.event_date.date(),
            )
        )

        results = ConcurrencyScenarios.vendor_availability_sweep(
            [booked_vendor, available_vendor],
            self.event_date,
            self.vendors,
            max_workers=2,
        )
        self.assertEqual(results, ((booked_vendor, False), (available_vendor, True)))

    def test_dashboard_load_aggregates_concurrent_views(self) -> None:
        tickets = self.make_tickets(2)
        tickets[0].price = Money(Decimal("5.00"))
        tickets[1].price = Money(Decimal("7.00"))
        for ticket in tickets:
            self.tickets.add_ticket(ticket)
        vendor = self.vendors.add_vendor(
            Vendor(vendor_name="Catering", service_type="Food")
        )
        available_vendor = self.vendors.add_vendor(
            Vendor(vendor_name="Audio", service_type="Sound")
        )
        self.bookings.add_vendor_booking(
            VendorBooking(
                event=self.event,
                vendor=vendor,
                booking_date=self.event_date.date(),
                cost=Money(Decimal("20.00")),
            )
        )

        dashboard = ConcurrencyScenarios.load_dashboard(
            self.event,
            self.store.tickets,
            [vendor, available_vendor],
            self.store.vendor_bookings,
            self.events,
            self.vendors,
            self.event_date,
            max_workers=4,
        )

        self.assertEqual(dashboard.ticket_revenue.amount, Decimal("12.00"))
        self.assertEqual(dashboard.remaining_capacity, 8)
        self.assertEqual(
            dashboard.vendor_availability,
            ((vendor, False), (available_vendor, True)),
        )
        self.assertEqual(dashboard.profitability.amount, Decimal("-8.00"))


if __name__ == "__main__":
    unittest.main()