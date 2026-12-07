from abc import ABC, abstractmethod

from entity.vendor_booking import VendorBooking


class IVendorBookingService(ABC):
    @abstractmethod
    def get_vendor_booking_by_id(self, booking_id: int) -> VendorBooking | None:
        raise NotImplementedError

    @abstractmethod
    def get_all_vendor_bookings(self) -> list[VendorBooking]:
        raise NotImplementedError

    @abstractmethod
    def add_vendor_booking(self, booking_data: VendorBooking) -> VendorBooking:
        raise NotImplementedError

    @abstractmethod
    def update_vendor_booking(self, booking_data: VendorBooking) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete_vendor_booking(self, booking_id: int) -> bool:
        raise NotImplementedError

    @abstractmethod
    def confirm_booking(self, booking: VendorBooking) -> VendorBooking:
        raise NotImplementedError