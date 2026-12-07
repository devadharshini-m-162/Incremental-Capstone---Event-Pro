from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal

from dao.event_service import IEventService
from dao.ticket_service import ITicketService
from dao.vendor_service import IVendorService
from entity.event import Event
from entity.money import Money
from entity.ticket import Ticket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from exception.domain_errors import RefundProcessingError, VenueCapacityExceededError
from util.report_generator import ReportGenerator

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TicketSaleBatchResult:
    successful_sales: int
    rejected_sales: int
    remaining_capacity: int
    started_at: datetime
    finished_at: datetime


@dataclass(frozen=True, slots=True)
class RefundFailure:
    ticket_id: int | None
    message: str


@dataclass(frozen=True, slots=True)
class RefundBatchResult:
    successful_refunds: int
    failures: tuple[RefundFailure, ...]


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:
    event: Event
    ticket_revenue: Money
    remaining_capacity: int
    vendor_availability: tuple[tuple[Vendor, bool], ...]
    profitability: Money


def _validate_workers(max_workers: int | None) -> None:
    if max_workers is not None and (
        isinstance(max_workers, bool) or not isinstance(max_workers, int) or max_workers < 1
    ):
        raise ValueError("max_workers must be a positive integer.")


def _same_event(left: Event | None, right: Event) -> bool:
    if left is right:
        return True
    return (
        left is not None
        and left.event_id is not None
        and left.event_id == right.event_id
    )


class ConcurrencyScenarios:
    @staticmethod
    def parallel_ticket_sales(
        event: Event,
        tickets: list[Ticket],
        event_service: IEventService,
        max_workers: int | None = None,
    ) -> TicketSaleBatchResult:
        _validate_workers(max_workers)
        started_at = datetime.now(timezone.utc)
        successful_sales = 0
        rejected_sales = 0

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(event_service.sell_ticket, event, ticket)
                for ticket in tickets
            ]
            for future in as_completed(futures):
                try:
                    future.result()
                    successful_sales += 1
                except VenueCapacityExceededError:
                    rejected_sales += 1

        finished_at = datetime.now(timezone.utc)
        return TicketSaleBatchResult(
            successful_sales=successful_sales,
            rejected_sales=rejected_sales,
            remaining_capacity=event_service.get_remaining_capacity(event),
            started_at=started_at,
            finished_at=finished_at,
        )

    @staticmethod
    def bulk_refund_cancelled_event(
        event: Event,
        tickets: list[Ticket],
        ticket_service: ITicketService,
        max_workers: int | None = None,
        max_retries: int = 1,
    ) -> RefundBatchResult:
        _validate_workers(max_workers)
        if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
            raise ValueError("max_retries must be a non-negative integer.")
        if event.status.casefold() != "cancelled":
            raise ValueError("Bulk refunds require a cancelled event.")

        event_tickets = [
            ticket
            for ticket in tickets
            if _same_event(ticket.event, event)
            and ticket.is_issued
            and not ticket.is_refunded
        ]

        def refund_with_retries(ticket: Ticket) -> RefundFailure | None:
            last_error: RefundProcessingError | None = None
            for attempt in range(max_retries + 1):
                try:
                    ticket_service.refund_ticket(ticket)
                    return None
                except RefundProcessingError as error:
                    last_error = error
                    if attempt < max_retries:
                        continue
            assert last_error is not None
            return RefundFailure(ticket.ticket_id, str(last_error))

        failures_by_index: dict[int, RefundFailure] = {}
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(refund_with_retries, ticket): index
                for index, ticket in enumerate(event_tickets)
            }
            for future in as_completed(futures):
                index = futures[future]
                failure = future.result()
                if failure is not None:
                    failures_by_index[index] = failure

        failures = tuple(failures_by_index[index] for index in sorted(failures_by_index))
        for failure in failures:
            logger.warning(
                "Refund failed for ticket %s after retries: %s",
                failure.ticket_id,
                failure.message,
            )
        return RefundBatchResult(
            successful_refunds=len(event_tickets) - len(failures),
            failures=failures,
        )

    @staticmethod
    def vendor_availability_sweep(
        vendors: list[Vendor],
        requested_date: date | datetime,
        vendor_service: IVendorService,
        max_workers: int | None = None,
    ) -> tuple[tuple[Vendor, bool], ...]:
        _validate_workers(max_workers)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            availability = executor.map(
                lambda vendor: (vendor, vendor_service.is_available(vendor, requested_date)),
                vendors,
            )
            return tuple(availability)

    @staticmethod
    def load_dashboard(
        event: Event,
        tickets: list[Ticket],
        vendors: list[Vendor],
        bookings: list[VendorBooking],
        event_service: IEventService,
        vendor_service: IVendorService,
        requested_date: date | datetime,
        max_workers: int = 4,
    ) -> DashboardSnapshot:
        _validate_workers(max_workers)
        event_tickets = [
            ticket
            for ticket in tickets
            if _same_event(ticket.event, event) and not ticket.is_refunded
        ]

        def ticket_revenue() -> Money:
            top = ReportGenerator.get_top_grossing_events(event_tickets, 1)
            return top[0][1] if top else Money(Decimal("0.00"))

        def event_profitability() -> Money:
            report = ReportGenerator.get_event_profitability([event], tickets, bookings)
            return report[0][1] if report else Money(Decimal("0.00"))

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            revenue_future = executor.submit(ticket_revenue)
            capacity_future = executor.submit(event_service.get_remaining_capacity, event)
            vendors_future = executor.submit(
                ConcurrencyScenarios.vendor_availability_sweep,
                vendors,
                requested_date,
                vendor_service,
                max_workers,
            )
            profitability_future = executor.submit(event_profitability)
            return DashboardSnapshot(
                event=event,
                ticket_revenue=revenue_future.result(),
                remaining_capacity=capacity_future.result(),
                vendor_availability=vendors_future.result(),
                profitability=profitability_future.result(),
            )