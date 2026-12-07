import unittest
from datetime import datetime
from decimal import Decimal

from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.money import Money
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from util.report_generator import ReportGenerator


class ReportGeneratorTests(unittest.TestCase):
    def make_event(
        self,
        event_id: int,
        name: str,
        tickets_sold: int = 0,
        capacity: int = 100,
    ) -> Event:
        venue = Venue(event_id, f"Venue {event_id}", "Portland", capacity)
        return Event(
            event_id,
            name,
            venue,
            datetime(2027, 1, event_id),
            tickets_sold,
        )

    def make_ticket(
        self,
        ticket_id: int,
        event: Event,
        attendee: Attendee,
        price: str,
        purchase_date: datetime | None,
    ) -> GeneralAdmissionTicket:
        return GeneralAdmissionTicket(
            ticket_id,
            event,
            attendee,
            Money(Decimal(price)),
            purchase_date,
        )

    def test_top_grossing_events_groups_and_sorts(self) -> None:
        lower = self.make_event(1, "Lower")
        higher = self.make_event(2, "Higher")
        attendee = Attendee(1, "A", "One", "a@example.com")
        tickets = [
            self.make_ticket(1, lower, attendee, "20.00", datetime(2027, 1, 1)),
            self.make_ticket(2, lower, attendee, "10.00", datetime(2027, 1, 2)),
            self.make_ticket(3, higher, attendee, "50.00", datetime(2027, 1, 3)),
        ]

        self.assertEqual(
            ReportGenerator.get_top_grossing_events(tickets, 1),
            [(higher, Money(Decimal("50.00")))],
        )
        self.assertEqual(ReportGenerator.get_top_grossing_events([], 3), [])
        self.assertEqual(ReportGenerator.get_top_grossing_events(tickets, 0), [])

    def test_top_grossing_rejects_invalid_limit_and_mixed_currencies(self) -> None:
        event_one = self.make_event(1, "USD Event")
        event_two = self.make_event(2, "EUR Event")
        attendee = Attendee(1, "A", "One", "a@example.com")
        tickets = [
            self.make_ticket(1, event_one, attendee, "10.00", datetime(2027, 1, 1)),
            GeneralAdmissionTicket(
                2,
                event_two,
                attendee,
                Money(Decimal("10.00"), "EUR"),
                datetime(2027, 1, 2),
            ),
        ]

        with self.assertRaises(ValueError):
            ReportGenerator.get_top_grossing_events(tickets, 1.5)
        with self.assertRaises(ValueError):
            ReportGenerator.get_top_grossing_events(tickets, 2)

    def test_near_capacity_uses_strict_threshold(self) -> None:
        below = self.make_event(1, "Below", 79)
        at_threshold = self.make_event(2, "At", 80)
        above = self.make_event(3, "Above", 81)

        for event, qualifies in (
            (below, False),
            (at_threshold, False),
            (above, True),
        ):
            with self.subTest(event=event.event_name):
                result = ReportGenerator.get_venues_near_capacity([event], 80)
                self.assertEqual(result, [event] if qualifies else [])
        self.assertEqual(ReportGenerator.get_venues_near_capacity([], 80), [])
        for invalid_threshold in (True, -1, 101, float("nan"), float("inf")):
            with self.subTest(threshold=invalid_threshold):
                with self.assertRaises(ValueError):
                    ReportGenerator.get_venues_near_capacity([], invalid_threshold)

    def test_vendor_utilization_counts_and_sorts(self) -> None:
        event = self.make_event(1, "Event")
        alpha = Vendor(1, "Alpha", "Catering")
        beta = Vendor(2, "Beta", "Audio")
        bookings = [
            VendorBooking(1, event, beta, event.event_date.date(), Decimal("10.00")),
            VendorBooking(2, event, alpha, event.event_date.date(), Decimal("10.00")),
            VendorBooking(3, event, alpha, event.event_date.date(), Decimal("20.00")),
        ]

        self.assertEqual(
            ReportGenerator.get_vendor_utilization(bookings),
            [(alpha, 2), (beta, 1)],
        )
        self.assertEqual(ReportGenerator.get_vendor_utilization([]), [])

    def test_monthly_ticket_sales_groups_and_ignores_refunded(self) -> None:
        event = self.make_event(1, "Event")
        attendee = Attendee(1, "A", "One", "a@example.com")
        january = self.make_ticket(1, event, attendee, "10.00", datetime(2027, 1, 5))
        february = self.make_ticket(2, event, attendee, "10.00", datetime(2027, 2, 5))
        refunded = self.make_ticket(3, event, attendee, "10.00", datetime(2027, 2, 8))
        refunded.issue()
        refunded.refund()
        no_date = self.make_ticket(4, event, attendee, "10.00", None)

        self.assertEqual(
            ReportGenerator.get_monthly_ticket_sales([january, february, refunded, no_date]),
            [("2027-01", 1), ("2027-02", 1)],
        )
        self.assertEqual(ReportGenerator.get_monthly_ticket_sales([]), [])

    def test_profitability_includes_losses_and_cost_only_events(self) -> None:
        profitable = self.make_event(1, "Profit")
        loss = self.make_event(2, "Loss")
        attendee = Attendee(1, "A", "One", "a@example.com")
        tickets = [
            self.make_ticket(1, profitable, attendee, "100.00", datetime(2027, 1, 1)),
            self.make_ticket(2, loss, attendee, "10.00", datetime(2027, 1, 2)),
        ]
        vendor = Vendor(1, "Vendor", "Service")
        bookings = [
            VendorBooking(1, profitable, vendor, profitable.event_date.date(), Decimal("40.00")),
            VendorBooking(2, loss, vendor, loss.event_date.date(), Decimal("25.00")),
        ]

        self.assertEqual(
            ReportGenerator.get_event_profitability([profitable, loss], tickets, bookings),
            [
                (profitable, Money(Decimal("60.00"))),
                (loss, Money(Decimal("-15.00"))),
            ],
        )
        cost_only = VendorBooking(
            3,
            profitable,
            vendor,
            profitable.event_date.date(),
            Money(Decimal("5.00"), "EUR"),
        )
        self.assertEqual(
            ReportGenerator.get_event_profitability([profitable], [], [cost_only]),
            [(profitable, Money(Decimal("-5.00"), "EUR"))],
        )
        self.assertEqual(ReportGenerator.get_event_profitability([], tickets, bookings), [])

    def test_profitability_rejects_mixed_currency_totals(self) -> None:
        event = self.make_event(1, "Mixed Currency")
        attendee = Attendee(1, "A", "One", "a@example.com")
        ticket = self.make_ticket(
            1, event, attendee, "10.00", datetime(2027, 1, 1)
        )
        vendor = Vendor(1, "Vendor", "Service")
        booking = VendorBooking(
            1,
            event,
            vendor,
            event.event_date.date(),
            Money(Decimal("5.00"), "EUR"),
        )

        with self.assertRaises(ValueError):
            ReportGenerator.get_event_profitability([event], [ticket], [booking])

    def test_repeat_attendees_counts_distinct_events(self) -> None:
        first_event = self.make_event(1, "First")
        second_event = self.make_event(2, "Second")
        attendee = Attendee(1, "A", "One", "a@example.com")
        tickets = [
            self.make_ticket(1, first_event, attendee, "10.00", datetime(2027, 1, 1)),
            self.make_ticket(2, first_event, attendee, "10.00", datetime(2027, 1, 2)),
            self.make_ticket(3, second_event, attendee, "10.00", datetime(2027, 1, 3)),
        ]

        self.assertEqual(
            ReportGenerator.get_repeat_attendees(tickets, 1),
            [(attendee, 2)],
        )
        self.assertEqual(ReportGenerator.get_repeat_attendees(tickets, 2), [])
        self.assertEqual(ReportGenerator.get_repeat_attendees([], 0), [])

    def test_repeat_attendees_rejects_negative_threshold(self) -> None:
        with self.assertRaises(ValueError):
            ReportGenerator.get_repeat_attendees([], -1)


if __name__ == "__main__":
    unittest.main()