from datetime import datetime, timedelta
from decimal import Decimal
from typing import Callable

from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.money import Money
from entity.ticket import Ticket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from entity.vip_ticket import VipTicket
from exception import InvalidTicketPriceError, VenueCapacityExceededError


def show_rejection(label: str, action: Callable[[], object]) -> None:
    try:
        action()
    except (ValueError, InvalidTicketPriceError, VenueCapacityExceededError) as error:
        print(f"Rejected {label}: {error}")
    else:
        raise AssertionError(f"Expected {label} to be rejected.")


def run_demo() -> None:
    event_date = datetime.now() + timedelta(days=7)
    venue = Venue(venue_id=1, venue_name="Riverside Hall", city="Portland", capacity=2)
    event = Event(
        event_id=1,
        event_name="Community Arts Night",
        venue=venue,
        event_date=event_date,
    )
    attendees = [
        Attendee(1, "Alex", "Morgan", "alex@example.com"),
        Attendee(2, "Jordan", "Lee", "jordan@example.com"),
    ]
    tickets: list[Ticket] = [
        GeneralAdmissionTicket(
            1, event, attendees[0], Money(Decimal("35.00"))
        ),
        VipTicket(
            2,
            event,
            attendees[1],
            Money(Decimal("80.00")),
            perks=["Reserved seating", "Meet and greet"],
        ),
    ]

    print("EventPro domain demo")
    print(f"Event: {event.event_name} at {event.venue.venue_name}")

    for ticket in tickets:
        attendees[ticket.attendee.attendee_id - 1].purchase_ticket(ticket)
        print(
            f"Sold {ticket.ticket_type} ticket for {ticket.price.amount} "
            f"{ticket.price.currency}; remaining capacity: {event.get_remaining_capacity()}"
        )

    show_rejection(
        "ticket sale at venue capacity",
        lambda: event.sell_ticket(
            GeneralAdmissionTicket(event=event, attendee=Attendee())
        ),
    )
    show_rejection(
        "negative ticket price",
        lambda: GeneralAdmissionTicket(price=Money(Decimal("-1.00"))),
    )

    print(tickets[0].refund())
    print(f"Remaining capacity after refund: {event.get_remaining_capacity()}")

    vendor = Vendor(1, "Northline Catering", "Catering")
    first_booking = VendorBooking(1, event, vendor, event_date.date(), Money(Decimal("500.00")))
    print(f"Vendor available before booking: {vendor.is_available(event_date)}")
    first_booking.confirm()
    print(f"Confirmed {vendor.vendor_name} booking; available afterward: "
          f"{vendor.is_available(event_date)}")

    conflicting_event = Event(
        2,
        "Evening Workshop",
        venue,
        event_date,
    )
    conflicting_booking = VendorBooking(
        2,
        conflicting_event,
        vendor,
        event_date.date(),
        Money(Decimal("250.00")),
    )
    show_rejection("vendor double booking on the same date", conflicting_booking.confirm)

    event.cancel()
    print(f"Event status after cancellation: {event.status}")


if __name__ == "__main__":
    run_demo()