from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, ClassVar

from dao.vendor_booking_service import IVendorBookingService
from dao.vendor_service import IVendorService
from entity.event import Event
from entity.money import Money
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from exception.domain_errors import EventNotFoundError, VendorDoubleBookingError
from util.database_context import DatabaseContext


_BOOKING_SELECT = """
    SELECT b.BookingID, e.EventID, e.EventName, v.VenueID, v.VenueName, v.City,
           v.Capacity, e.EventDate, e.TicketsSold, e.[Status],
           vendor.VendorID, vendor.VendorName, vendor.ServiceType,
           b.BookingDate, b.Cost
    FROM dbo.VendorBooking AS b
    INNER JOIN dbo.[Event] AS e ON e.EventID = b.EventID
    INNER JOIN dbo.Venue AS v ON v.VenueID = e.VenueID
    INNER JOIN dbo.Vendor AS vendor ON vendor.VendorID = b.VendorID
"""


def _event_from_booking_row(row: Any) -> Event:
    venue = Venue(row[3], row[4], row[5], row[6])
    return Event(row[1], row[2], venue, row[7], row[8], row[9])


def _vendor_from_booking_row(row: Any) -> Vendor:
    return Vendor(row[10], row[11], row[12])


def _booking_from_row(row: Any) -> VendorBooking:
    return VendorBooking(
        row[0],
        _event_from_booking_row(row),
        _vendor_from_booking_row(row),
        row[13],
        Money(Decimal(row[14])),
    )


def _as_date(value: date | datetime) -> date:
    return value.date() if isinstance(value, datetime) else value


class VendorService(IVendorService):
    connection: ClassVar[Any | None] = None

    def __init__(self, database_context: DatabaseContext | None = None) -> None:
        self.database_context = database_context or DatabaseContext()
        type(self).connection = self.database_context.connection

    def get_vendor_by_id(self, vendor_id: int) -> Vendor | None:
        with self.database_context.cursor() as cursor:
            cursor.execute(
                "SELECT VendorID, VendorName, ServiceType "
                "FROM dbo.Vendor WHERE VendorID = ?",
                (vendor_id,),
            )
            row = cursor.fetchone()
        return Vendor(*row) if row is not None else None

    def get_all_vendors(self) -> list[Vendor]:
        with self.database_context.cursor() as cursor:
            cursor.execute(
                "SELECT VendorID, VendorName, ServiceType "
                "FROM dbo.Vendor ORDER BY VendorID"
            )
            rows = cursor.fetchall()
        return [Vendor(*row) for row in rows]

    def add_vendor(self, vendor_data: Vendor) -> Vendor:
        with self.database_context.transaction() as cursor:
            cursor.execute(
                "INSERT INTO dbo.Vendor (VendorName, ServiceType) "
                "OUTPUT INSERTED.VendorID VALUES (?, ?)",
                (vendor_data.vendor_name, vendor_data.service_type),
            )
            vendor_data.vendor_id = cursor.fetchone()[0]
        return vendor_data

    def update_vendor(self, vendor_data: Vendor) -> bool:
        if vendor_data.vendor_id is None:
            return False
        with self.database_context.transaction() as cursor:
            cursor.execute(
                "UPDATE dbo.Vendor SET VendorName = ?, ServiceType = ? "
                "WHERE VendorID = ?",
                (vendor_data.vendor_name, vendor_data.service_type, vendor_data.vendor_id),
            )
            return cursor.rowcount > 0

    def delete_vendor(self, vendor_id: int) -> bool:
        with self.database_context.transaction() as cursor:
            cursor.execute("DELETE FROM dbo.Vendor WHERE VendorID = ?", (vendor_id,))
            return cursor.rowcount > 0

    def is_available(self, vendor: Vendor, requested_date: date | datetime) -> bool:
        if vendor.vendor_id is None:
            raise ValueError("A saved vendor is required for an availability check.")
        with self.database_context.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT_BIG(*) FROM dbo.VendorBooking "
                "WHERE VendorID = ? AND BookingDate = ?",
                (vendor.vendor_id, _as_date(requested_date)),
            )
            row = cursor.fetchone()
        return row[0] == 0


class VendorBookingService(IVendorBookingService):
    connection: ClassVar[Any | None] = None

    def __init__(self, database_context: DatabaseContext | None = None) -> None:
        self.database_context = database_context or DatabaseContext()
        type(self).connection = self.database_context.connection

    def _resolve_booking(self, cursor: Any, booking: VendorBooking) -> tuple[Event, Vendor, date]:
        if booking.event is None or booking.event.event_id is None:
            raise ValueError("A vendor booking must reference a saved event.")
        if booking.vendor is None or booking.vendor.vendor_id is None:
            raise ValueError("A vendor booking must reference a saved vendor.")
        if booking.cost.amount < 0:
            raise ValueError("Vendor booking cost cannot be negative.")

        cursor.execute(
            "SELECT e.EventID, e.EventName, v.VenueID, v.VenueName, v.City, v.Capacity, "
            "e.EventDate, e.TicketsSold, e.[Status] "
            "FROM dbo.[Event] AS e INNER JOIN dbo.Venue AS v ON v.VenueID = e.VenueID "
            "WHERE e.EventID = ?",
            (booking.event.event_id,),
        )
        event_row = cursor.fetchone()
        if event_row is None:
            raise EventNotFoundError(
                f"Event with ID {booking.event.event_id} was not found."
            )
        event = Event(
            event_row[0],
            event_row[1],
            Venue(event_row[2], event_row[3], event_row[4], event_row[5]),
            event_row[6],
            event_row[7],
            event_row[8],
        )

        cursor.execute(
            "SELECT VendorID, VendorName, ServiceType FROM dbo.Vendor WHERE VendorID = ?",
            (booking.vendor.vendor_id,),
        )
        vendor_row = cursor.fetchone()
        if vendor_row is None:
            raise ValueError(f"Vendor with ID {booking.vendor.vendor_id} was not found.")
        vendor = Vendor(*vendor_row)
        booking_date = booking.booking_date or (
            event.event_date.date() if event.event_date is not None else None
        )
        if booking_date is None:
            raise ValueError("A booking date is required.")
        return event, vendor, _as_date(booking_date)

    @staticmethod
    def _check_vendor_date(
        cursor: Any,
        vendor: Vendor,
        booking_date: date,
        exclude_booking_id: int | None = None,
    ) -> None:
        query = (
            "SELECT TOP (1) b.BookingID, e.EventName "
            "FROM dbo.VendorBooking AS b WITH (UPDLOCK, HOLDLOCK) "
            "INNER JOIN dbo.[Event] AS e ON e.EventID = b.EventID "
            "WHERE b.VendorID = ? AND b.BookingDate = ?"
        )
        parameters: tuple[Any, ...] = (vendor.vendor_id, booking_date)
        if exclude_booking_id is not None:
            query += " AND b.BookingID <> ?"
            parameters += (exclude_booking_id,)
        cursor.execute(query, parameters)
        conflict = cursor.fetchone()
        if conflict is not None:
            raise VendorDoubleBookingError(
                f"Vendor '{vendor.vendor_name}' is already booked for "
                f"'{conflict[1]}' on {booking_date}."
            )

    def get_vendor_booking_by_id(self, booking_id: int) -> VendorBooking | None:
        with self.database_context.cursor() as cursor:
            cursor.execute(_BOOKING_SELECT + " WHERE b.BookingID = ?", (booking_id,))
            row = cursor.fetchone()
        return _booking_from_row(row) if row is not None else None

    def get_all_vendor_bookings(self) -> list[VendorBooking]:
        with self.database_context.cursor() as cursor:
            cursor.execute(_BOOKING_SELECT + " ORDER BY b.BookingID")
            rows = cursor.fetchall()
        return [_booking_from_row(row) for row in rows]

    def add_vendor_booking(self, booking_data: VendorBooking) -> VendorBooking:
        return self.confirm_booking(booking_data)

    def update_vendor_booking(self, booking_data: VendorBooking) -> bool:
        if booking_data.booking_id is None:
            return False
        with self.database_context.cursor() as cursor:
            cursor.execute(
                "SELECT BookingID FROM dbo.VendorBooking WHERE BookingID = ?",
                (booking_data.booking_id,),
            )
            if cursor.fetchone() is None:
                return False
        if booking_data.event is None or booking_data.event.event_id is None:
            raise ValueError("A vendor booking must reference a saved event.")
        if booking_data.vendor is None or booking_data.vendor.vendor_id is None:
            raise ValueError("A vendor booking must reference a saved vendor.")
        if booking_data.cost.amount < 0:
            raise ValueError("Vendor booking cost cannot be negative.")

        with self.database_context.transaction() as cursor:
            event, vendor, booking_date = self._resolve_booking(cursor, booking_data)
            self._check_vendor_date(
                cursor,
                vendor,
                booking_date,
                exclude_booking_id=booking_data.booking_id,
            )
            cursor.execute(
                "UPDATE dbo.VendorBooking SET EventID = ?, VendorID = ?, "
                "BookingDate = ?, Cost = ? WHERE BookingID = ?",
                (
                    event.event_id,
                    vendor.vendor_id,
                    booking_date,
                    booking_data.cost.amount,
                    booking_data.booking_id,
                ),
            )
            updated = cursor.rowcount > 0
        if updated:
            booking_data.event = event
            booking_data.vendor = vendor
            booking_data.booking_date = booking_date
        return updated

    def delete_vendor_booking(self, booking_id: int) -> bool:
        with self.database_context.transaction() as cursor:
            cursor.execute("DELETE FROM dbo.VendorBooking WHERE BookingID = ?", (booking_id,))
            return cursor.rowcount > 0

    def confirm_booking(self, booking: VendorBooking) -> VendorBooking:
        if booking.booking_id is not None:
            if not self.update_vendor_booking(booking):
                raise LookupError(
                    f"Vendor booking with ID {booking.booking_id} was not found."
                )
            return booking

        original_event = booking.event
        original_vendor = booking.vendor
        original_booking_date = booking.booking_date
        try:
            with self.database_context.transaction() as cursor:
                event, vendor, booking_date = self._resolve_booking(cursor, booking)
                self._check_vendor_date(cursor, vendor, booking_date)
                booking.vendor = vendor
                booking.event = event
                booking.booking_date = booking_date
                booking.confirm()
                cursor.execute(
                    "INSERT INTO dbo.VendorBooking (EventID, VendorID, BookingDate, Cost) "
                    "OUTPUT INSERTED.BookingID VALUES (?, ?, ?, ?)",
                    (event.event_id, vendor.vendor_id, booking_date, booking.cost.amount),
                )
                booking.booking_id = cursor.fetchone()[0]
        except Exception:
            if booking.vendor is not None and booking in booking.vendor.bookings:
                booking.vendor.bookings = [
                    item for item in booking.vendor.bookings if item is not booking
                ]
            booking.event = original_event
            booking.vendor = original_vendor
            booking.booking_date = original_booking_date
            booking.booking_id = None
            raise
        return booking