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
from util.concurrency_scenarios import ConcurrencyScenarios


def run_demo() -> None:
    store = InMemoryStore()
    venue_service = VenueService(store)
    event_service = EventService(store)
    attendee_service = AttendeeService(store)
    ticket_service = TicketService(store)
    vendor_service = VendorService(store)
    booking_service = VendorBookingService(store)

    event_date = datetime.now() + timedelta(days=7)
    venue = venue_service.add_venue(
        Venue(venue_name="Civic Hall", city="Portland", capacity=4)
    )
    event = event_service.add_event(
        Event(
            event_name="Concurrency Forum",
            venue=venue,
            event_date=event_date,
        )
    )
    tickets = []
    for index in range(6):
        attendee = attendee_service.add_attendee(
            Attendee(
                first_name=f"Guest{index + 1}",
                last_name="Example",
                email=f"guest{index + 1}@example.com",
            )
        )
        tickets.append(
            GeneralAdmissionTicket(
                event=event,
                attendee=attendee,
                price=Money(Decimal("40.00")),
            )
        )

    sales = ConcurrencyScenarios.parallel_ticket_sales(
        event,
        tickets,
        event_service,
        max_workers=4,
    )
    print("Parallel ticket sale")
    print(f"Started:   {sales.started_at.isoformat()}")
    print(f"Finished:  {sales.finished_at.isoformat()}")
    print(
        f"Accepted: {sales.successful_sales}; rejected: {sales.rejected_sales}; "
        f"remaining capacity: {sales.remaining_capacity}"
    )

    caterer = vendor_service.add_vendor(
        Vendor(vendor_name="Northline Catering", service_type="Catering")
    )
    sound_vendor = vendor_service.add_vendor(
        Vendor(vendor_name="ClearTone Audio", service_type="Audio")
    )
    booking_service.add_vendor_booking(
        VendorBooking(
            event=event,
            vendor=caterer,
            booking_date=event_date.date(),
            cost=Decimal("250.00"),
        )
    )
    availability = ConcurrencyScenarios.vendor_availability_sweep(
        [caterer, sound_vendor],
        event_date,
        vendor_service,
        max_workers=2,
    )
    print(
        "Vendor availability: "
        + ", ".join(
            f"{vendor.vendor_name}={'available' if available else 'booked'}"
            for vendor, available in availability
        )
    )

    dashboard = ConcurrencyScenarios.load_dashboard(
        event,
        list(store.tickets),
        [caterer, sound_vendor],
        list(store.vendor_bookings),
        event_service,
        vendor_service,
        event_date,
        max_workers=4,
    )
    print(
        f"Dashboard: revenue {dashboard.ticket_revenue.amount} "
        f"{dashboard.ticket_revenue.currency}; remaining capacity "
        f"{dashboard.remaining_capacity}; profitability "
        f"{dashboard.profitability.amount} {dashboard.profitability.currency}."
    )

    event.cancel()
    refunds = ConcurrencyScenarios.bulk_refund_cancelled_event(
        event,
        list(store.tickets),
        ticket_service,
        max_workers=4,
        max_retries=1,
    )
    print(
        f"Bulk refunds: {refunds.successful_refunds} succeeded; "
        f"{len(refunds.failures)} failed."
    )


if __name__ == "__main__":
    run_demo()