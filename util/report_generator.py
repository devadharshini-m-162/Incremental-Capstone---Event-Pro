from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from math import isfinite
from typing import TypeVar

from entity.attendee import Attendee
from entity.event import Event
from entity.money import Money
from entity.ticket import Ticket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking

EntityType = TypeVar("EntityType")


class ReportGenerator:
    @staticmethod
    def _entity_key(entity: EntityType, id_attribute: str) -> tuple[str, int]:
        entity_id = getattr(entity, id_attribute)
        return ("database", entity_id) if entity_id is not None else ("memory", id(entity))

    @staticmethod
    def _add_money(total: Money | None, amount: Money) -> Money:
        if total is None:
            return amount
        if total.currency != amount.currency:
            raise ValueError("Cannot aggregate money values with different currencies.")
        return Money(total.amount + amount.amount, total.currency)

    @staticmethod
    def _subtract_money(revenue: Money, cost: Money) -> Money:
        if revenue.currency != cost.currency:
            raise ValueError("Cannot calculate profit across different currencies.")
        return Money(revenue.amount - cost.amount, revenue.currency)

    @staticmethod
    def _calculate_profit(revenue: Money | None, cost: Money | None) -> Money:
        if revenue is None:
            if cost is None:
                return Money(Decimal("0.00"))
            return Money(-cost.amount, cost.currency)
        if cost is None:
            return revenue
        return ReportGenerator._subtract_money(revenue, cost)

    @staticmethod
    def get_top_grossing_events(
        tickets: list[Ticket],
        top_n: int,
    ) -> list[tuple[Event, Money]]:
        if isinstance(top_n, bool) or not isinstance(top_n, int):
            raise ValueError("top_n must be an integer.")
        if top_n <= 0 or not tickets:
            return []

        totals: dict[tuple[str, int], Money] = {}
        events: dict[tuple[str, int], Event] = {}
        for ticket in tickets:
            event = ticket.event
            if event is None or ticket.is_refunded:
                continue
            key = ReportGenerator._entity_key(event, "event_id")
            events.setdefault(key, event)
            totals[key] = ReportGenerator._add_money(
                totals.get(key), ticket.price
            )

        ranked = [(events[key], total) for key, total in totals.items()]
        if len({total.currency for _, total in ranked}) > 1:
            raise ValueError("Cannot rank event revenue across multiple currencies.")
        ranked.sort(key=lambda result: result[1].amount, reverse=True)
        return ranked[:top_n]

    @staticmethod
    def get_venues_near_capacity(
        events: list[Event],
        threshold_percent: float,
    ) -> list[Event]:
        if (
            isinstance(threshold_percent, bool)
            or not isinstance(threshold_percent, (int, float))
            or not isfinite(threshold_percent)
            or not 0 <= threshold_percent <= 100
        ):
            raise ValueError("threshold_percent must be between 0 and 100.")

        threshold = threshold_percent / 100
        return [
            event
            for event in events
            if event.venue is not None
            and event.venue.capacity > 0
            and event.tickets_sold / event.venue.capacity > threshold
        ]

    @staticmethod
    def get_vendor_utilization(
        bookings: list[VendorBooking],
    ) -> list[tuple[Vendor, int]]:
        counts: dict[tuple[str, int], int] = defaultdict(int)
        vendors: dict[tuple[str, int], Vendor] = {}
        for booking in bookings:
            vendor = booking.vendor
            if vendor is None:
                continue
            key = ReportGenerator._entity_key(vendor, "vendor_id")
            vendors.setdefault(key, vendor)
            counts[key] += 1

        ranked = [(vendors[key], count) for key, count in counts.items()]
        ranked.sort(key=lambda result: (-result[1], result[0].vendor_name.casefold()))
        return ranked

    @staticmethod
    def get_monthly_ticket_sales(tickets: list[Ticket]) -> list[tuple[str, int]]:
        monthly_counts: dict[str, int] = defaultdict(int)
        for ticket in tickets:
            if ticket.purchase_date is None or ticket.is_refunded:
                continue
            month = ticket.purchase_date.strftime("%Y-%m")
            monthly_counts[month] += 1
        return sorted(monthly_counts.items())

    @staticmethod
    def get_event_profitability(
        events: list[Event],
        tickets: list[Ticket],
        bookings: list[VendorBooking],
    ) -> list[tuple[Event, Money]]:
        if not events:
            return []

        event_by_key: dict[tuple[str, int], Event] = {}
        revenues: dict[tuple[str, int], Money] = {}
        costs: dict[tuple[str, int], Money] = {}
        for event in events:
            event_by_key.setdefault(
                ReportGenerator._entity_key(event, "event_id"), event
            )

        for ticket in tickets:
            if ticket.event is None or ticket.is_refunded:
                continue
            key = ReportGenerator._entity_key(ticket.event, "event_id")
            if key in event_by_key:
                revenues[key] = ReportGenerator._add_money(
                    revenues.get(key), ticket.price
                )

        for booking in bookings:
            if booking.event is None:
                continue
            key = ReportGenerator._entity_key(booking.event, "event_id")
            if key in event_by_key:
                costs[key] = ReportGenerator._add_money(
                    costs.get(key), booking.cost
                )

        return [
            (
                event,
                ReportGenerator._calculate_profit(revenues.get(key), costs.get(key)),
            )
            for key, event in event_by_key.items()
        ]

    @staticmethod
    def get_repeat_attendees(
        tickets: list[Ticket],
        min_events: int,
    ) -> list[tuple[Attendee, int]]:
        if isinstance(min_events, bool) or not isinstance(min_events, int) or min_events < 0:
            raise ValueError("min_events must be a non-negative integer.")

        events_by_attendee: dict[tuple[str, int], set[tuple[str, int]]] = defaultdict(set)
        attendees: dict[tuple[str, int], Attendee] = {}
        for ticket in tickets:
            attendee = ticket.attendee
            event = ticket.event
            if attendee is None or event is None or ticket.is_refunded:
                continue
            attendee_key = ReportGenerator._entity_key(attendee, "attendee_id")
            attendees.setdefault(attendee_key, attendee)
            events_by_attendee[attendee_key].add(
                ReportGenerator._entity_key(event, "event_id")
            )

        return [
            (attendees[key], len(event_keys))
            for key, event_keys in events_by_attendee.items()
            if len(event_keys) > min_events
        ]