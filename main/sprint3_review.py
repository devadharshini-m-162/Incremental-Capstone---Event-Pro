from datetime import datetime
from decimal import Decimal

from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.money import Money
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from main.concurrency_demo import run_demo as run_concurrency_demo
from main.domain_demo import run_demo as run_domain_demo
from util.report_generator import ReportGenerator


def run_report_demo() -> None:
    venue = Venue(1, "Riverside Hall", "Portland", 100)
    event_one = Event(1, "Design Forum", venue, datetime(2027, 5, 10), 85)
    event_two = Event(2, "Music Showcase", venue, datetime(2027, 5, 20), 60)
    attendee_one = Attendee(1, "Alex", "Morgan", "alex@example.com")
    attendee_two = Attendee(2, "Jordan", "Lee", "jordan@example.com")
    vendor_one = Vendor(1, "Northline Catering", "Catering")
    vendor_two = Vendor(2, "ClearTone Audio", "Audio")

    tickets = [
        GeneralAdmissionTicket(
            1, event_one, attendee_one, Money(Decimal("80.00")), datetime(2027, 4, 1)
        ),
        GeneralAdmissionTicket(
            2, event_one, attendee_two, Money(Decimal("70.00")), datetime(2027, 4, 2)
        ),
        GeneralAdmissionTicket(
            3, event_two, attendee_one, Money(Decimal("50.00")), datetime(2027, 5, 1)
        ),
    ]
    bookings = [
        VendorBooking(1, event_one, vendor_one, datetime(2027, 5, 10).date(), Decimal("180.00")),
        VendorBooking(2, event_one, vendor_two, datetime(2027, 5, 10).date(), Decimal("30.00")),
        VendorBooking(3, event_two, vendor_one, datetime(2027, 5, 20).date(), Decimal("90.00")),
    ]

    print("\nReportGenerator")
    print(
        "Top grossing:",
        [
            (event.event_name, str(total.amount), total.currency)
            for event, total in ReportGenerator.get_top_grossing_events(tickets, 2)
        ],
    )
    print(
        "Near capacity:",
        [event.event_name for event in ReportGenerator.get_venues_near_capacity([event_one, event_two], 80)],
    )
    print(
        "Vendor utilization:",
        [(vendor.vendor_name, count) for vendor, count in ReportGenerator.get_vendor_utilization(bookings)],
    )
    print("Monthly ticket sales:", ReportGenerator.get_monthly_ticket_sales(tickets))
    print(
        "Event profitability:",
        [
            (event.event_name, str(profit.amount), profit.currency)
            for event, profit in ReportGenerator.get_event_profitability(
                [event_one, event_two], tickets, bookings
            )
        ],
    )
    print(
        "Repeat attendees:",
        [
            (attendee.email, event_count)
            for attendee, event_count in ReportGenerator.get_repeat_attendees(tickets, 1)
        ],
    )


def run_review() -> None:
    print("Sprint 3 domain and exception demo")
    run_domain_demo()
    print("\nSprint 3 concurrency and service demo")
    run_concurrency_demo()
    run_report_demo()


if __name__ == "__main__":
    run_review()