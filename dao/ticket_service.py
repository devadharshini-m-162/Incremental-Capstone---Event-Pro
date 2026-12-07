from abc import ABC, abstractmethod

from entity.ticket import Ticket


class ITicketService(ABC):
    @abstractmethod
    def get_ticket_by_id(self, ticket_id: int) -> Ticket | None:
        raise NotImplementedError

    @abstractmethod
    def get_all_tickets(self) -> list[Ticket]:
        raise NotImplementedError

    @abstractmethod
    def add_ticket(self, ticket_data: Ticket) -> Ticket:
        raise NotImplementedError

    @abstractmethod
    def update_ticket(self, ticket_data: Ticket) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete_ticket(self, ticket_id: int) -> bool:
        raise NotImplementedError

    @abstractmethod
    def issue_ticket(self, ticket: Ticket) -> Ticket:
        raise NotImplementedError

    @abstractmethod
    def refund_ticket(self, ticket: Ticket) -> Ticket:
        raise NotImplementedError