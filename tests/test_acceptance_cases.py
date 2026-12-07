import unittest
from unittest.mock import Mock

from dao.attendee_ticket_services import AttendeeService
from dao.event_service import IEventService
from dao.in_memory_services import EventService as InMemoryEventService
from dao.in_memory_store import InMemoryStore
from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from exception import EventNotFoundError
from util.database_context import DatabaseContext


class AssignmentAcceptanceTests(unittest.TestCase):
    def test_tc07_missing_event_error_has_expected_type_and_message(self) -> None:
        event_service = InMemoryEventService(InMemoryStore())

        with self.assertRaises(EventNotFoundError) as raised:
            event_service.get_event_by_id(987654)

        self.assertEqual(
            str(raised.exception),
            "Event with ID 987654 was not found.",
        )

    def test_tc10_attendee_purchase_delegates_once_to_mocked_event_interface(self) -> None:
        event_service = Mock(spec=IEventService)
        database_context = DatabaseContext(Mock())
        attendee_service = AttendeeService(database_context, event_service)
        attendee = Attendee(42, "Casey", "Example", "casey@example.com")
        event = Event(event_id=81, event_name="Mocked Sale")
        ticket = GeneralAdmissionTicket(event=event, attendee=attendee)

        result = attendee_service.purchase_ticket(attendee, ticket)

        self.assertIs(result, attendee)
        event_service.sell_ticket.assert_called_once_with(event, ticket)


if __name__ == "__main__":
    unittest.main()