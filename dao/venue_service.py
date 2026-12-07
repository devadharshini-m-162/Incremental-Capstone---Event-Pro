from abc import ABC, abstractmethod

from entity.venue import Venue


class IVenueService(ABC):
    @abstractmethod
    def get_venue_by_id(self, venue_id: int) -> Venue | None:
        raise NotImplementedError

    @abstractmethod
    def get_all_venues(self) -> list[Venue]:
        raise NotImplementedError

    @abstractmethod
    def add_venue(self, venue_data: Venue) -> Venue:
        raise NotImplementedError

    @abstractmethod
    def update_venue(self, venue_data: Venue) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete_venue(self, venue_id: int) -> bool:
        raise NotImplementedError

    @abstractmethod
    def has_available_capacity(
        self,
        venue: Venue,
        requested: int,
        already_sold: int,
    ) -> bool:
        raise NotImplementedError