from abc import ABC, abstractmethod

from entity.event import Event
from entity.ticket import Ticket


class IEventService(ABC):
    @abstractmethod
    def get_event_by_id(self, event_id: int) -> Event | None:
        raise NotImplementedError

    @abstractmethod
    def get_all_events(self) -> list[Event]:
        raise NotImplementedError

    @abstractmethod
    def add_event(self, event_data: Event) -> Event:
        raise NotImplementedError

    @abstractmethod
    def update_event(self, event_data: Event) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete_event(self, event_id: int) -> bool:
        raise NotImplementedError

    @abstractmethod
    def sell_ticket(self, event: Event, ticket: Ticket) -> Event:
        raise NotImplementedError

    @abstractmethod
    def cancel_event(self, event: Event) -> Event:
        raise NotImplementedError

    @abstractmethod
    def get_remaining_capacity(self, event: Event) -> int:
        raise NotImplementedError