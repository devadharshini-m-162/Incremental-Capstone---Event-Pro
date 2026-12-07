from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from entity.vendor_booking import VendorBooking


class Vendor:
    def __init__(
        self,
        vendor_id: int | None = None,
        vendor_name: str = "",
        service_type: str = "",
        bookings: list[VendorBooking] | None = None,
    ) -> None:
        self._vendor_id = vendor_id
        self._vendor_name = vendor_name
        self._service_type = service_type
        self._bookings = list(bookings) if bookings is not None else []

    @property
    def vendor_id(self) -> int | None:
        return self._vendor_id

    @vendor_id.setter
    def vendor_id(self, value: int | None) -> None:
        self._vendor_id = value

    @property
    def vendor_name(self) -> str:
        return self._vendor_name

    @vendor_name.setter
    def vendor_name(self, value: str) -> None:
        self._vendor_name = value

    @property
    def service_type(self) -> str:
        return self._service_type

    @service_type.setter
    def service_type(self, value: str) -> None:
        self._service_type = value

    @property
    def bookings(self) -> list[VendorBooking]:
        return self._bookings

    @bookings.setter
    def bookings(self, value: list[VendorBooking]) -> None:
        self._bookings = list(value)

    def is_available(self, requested_date: date | datetime) -> bool:
        if not isinstance(requested_date, (date, datetime)):
            raise TypeError("Requested booking date must be a date or datetime.")
        requested_day = requested_date.date() if isinstance(requested_date, datetime) else requested_date

        for booking in self._bookings:
            if booking.event is not None and booking.event.event_date is not None:
                booked_date = booking.event.event_date.date()
            else:
                booked_date = booking.booking_date
            if booked_date == requested_day:
                return False
        return True