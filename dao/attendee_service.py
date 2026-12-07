from abc import ABC, abstractmethod

from entity.attendee import Attendee
from entity.ticket import Ticket


class IAttendeeService(ABC):
    @abstractmethod
    def get_attendee_by_id(self, attendee_id: int) -> Attendee | None:
        raise NotImplementedError

    @abstractmethod
    def get_all_attendees(self) -> list[Attendee]:
        raise NotImplementedError

    @abstractmethod
    def add_attendee(self, attendee_data: Attendee) -> Attendee:
        raise NotImplementedError

    @abstractmethod
    def update_attendee(self, attendee_data: Attendee) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete_attendee(self, attendee_id: int) -> bool:
        raise NotImplementedError

    @abstractmethod
    def purchase_ticket(self, attendee: Attendee, ticket: Ticket) -> Attendee:
        raise NotImplementedError