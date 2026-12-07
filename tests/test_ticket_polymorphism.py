import unittest

from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.ticket import Ticket
from entity.vip_ticket import VipTicket


class TicketPolymorphismTests(unittest.TestCase):
    def test_issue_dispatches_to_each_ticket_subclass(self) -> None:
        tickets: list[Ticket] = [
            GeneralAdmissionTicket(),
            VipTicket(perks=["Reserved seating"]),
        ]

        messages = [ticket.issue() for ticket in tickets]

        self.assertEqual(messages[0], "General Admission ticket issued.")
        self.assertEqual(messages[1], "VIP ticket issued. VIP perks: Reserved seating.")
        self.assertTrue(all(ticket.is_issued for ticket in tickets))
