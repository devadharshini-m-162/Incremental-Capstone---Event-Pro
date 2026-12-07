from abc import ABC, abstractmethod
from datetime import date, datetime

from entity.vendor import Vendor


class IVendorService(ABC):
    @abstractmethod
    def get_vendor_by_id(self, vendor_id: int) -> Vendor | None:
        raise NotImplementedError

    @abstractmethod
    def get_all_vendors(self) -> list[Vendor]:
        raise NotImplementedError

    @abstractmethod
    def add_vendor(self, vendor_data: Vendor) -> Vendor:
        raise NotImplementedError

    @abstractmethod
    def update_vendor(self, vendor_data: Vendor) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete_vendor(self, vendor_id: int) -> bool:
        raise NotImplementedError

    @abstractmethod
    def is_available(self, vendor: Vendor, requested_date: date | datetime) -> bool:
        raise NotImplementedError