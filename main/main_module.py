from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Callable

from dao.attendee_ticket_services import AttendeeService, TicketService
from dao.database_services import EventService, VenueService
from dao.vendor_database_services import VendorBookingService, VendorService
from entity.attendee import Attendee
from entity.event import Event
from entity.general_admission_ticket import GeneralAdmissionTicket
from entity.money import Money
from entity.ticket import Ticket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue
from entity.vip_ticket import VipTicket
from util.concurrency_scenarios import ConcurrencyScenarios
from util.database_context import DatabaseContext
from util.db_connection import DBConnection
from util.report_generator import ReportGenerator

InputFunction = Callable[[str], str]
OutputFunction = Callable[[str], None]


@dataclass(slots=True)
class ServiceBundle:
    venues: VenueService
    events: EventService
    attendees: AttendeeService
    tickets: TicketService
    vendors: VendorService
    bookings: VendorBookingService


class MainModule:
    def __init__(
        self,
        input_function: InputFunction | None = None,
        output_function: OutputFunction | None = None,
        services: ServiceBundle | None = None,
    ) -> None:
        self._input = input_function or input
        self._output = output_function or print
        self._services = services

    @staticmethod
    def main() -> None:
        MainModule().run()

    def run(self) -> None:
        actions = {
            "1": self._venue_menu,
            "2": self._event_menu,
            "3": self._attendee_menu,
            "4": self._ticket_menu,
            "5": self._vendor_menu,
            "6": self._vendor_booking_menu,
            "7": self._domain_menu,
            "8": self._report_menu,
            "9": self._concurrency_menu,
        }
        try:
            while True:
                self._show_main_menu()
                try:
                    choice = self._input("Select an option: ").strip()
                except EOFError:
                    self._output("Input closed. Exiting EventPro.")
                    return
                if choice == "0":
                    self._output("Exiting EventPro.")
                    return
                action = actions.get(choice)
                if action is None:
                    self._output("Invalid option. Enter a number from 0 to 9.")
                    continue
                try:
                    action()
                except Exception as error:
                    self._report_error(error)
        finally:
            DBConnection.close_connection()

    def _show_main_menu(self) -> None:
        self._output("\nEventPro Main Menu")
        self._output("1. Venue operations")
        self._output("2. Event operations")
        self._output("3. Attendee operations")
        self._output("4. Ticket operations")
        self._output("5. Vendor operations")
        self._output("6. Vendor booking operations")
        self._output("7. Domain operations")
        self._output("8. Reports")
        self._output("9. Concurrency demo")
        self._output("0. Exit")

    def _get_services(self) -> ServiceBundle:
        if self._services is None:
            database_context = DatabaseContext()
            events = EventService(database_context)
            self._services = ServiceBundle(
                venues=VenueService(database_context),
                events=events,
                attendees=AttendeeService(database_context, event_service=events),
                tickets=TicketService(database_context, event_service=events),
                vendors=VendorService(database_context),
                bookings=VendorBookingService(database_context),
            )
        return self._services

    def _read_text(self, prompt: str) -> str:
        while True:
            try:
                value = self._input(prompt).strip()
            except EOFError:
                raise
            if value:
                return value
            self._output("A value is required.")

    def _read_int(
        self,
        prompt: str,
        minimum: int | None = None,
        maximum: int | None = None,
    ) -> int:
        while True:
            value = self._read_text(prompt)
            try:
                parsed = int(value)
            except ValueError:
                self._output("Enter a whole number.")
                continue
            if minimum is not None and parsed < minimum:
                self._output(f"Enter a number no smaller than {minimum}.")
                continue
            if maximum is not None and parsed > maximum:
                self._output(f"Enter a number no greater than {maximum}.")
                continue
            return parsed

    def _read_money(self, prompt: str) -> Decimal:
        while True:
            value = self._read_text(prompt)
            try:
                amount = Decimal(value)
            except InvalidOperation:
                self._output("Enter a valid monetary amount, for example 25.00.")
                continue
            if not amount.is_finite():
                self._output("The amount must be finite.")
                continue
            if amount < 0:
                self._output("The amount cannot be negative.")
                continue
            return amount

    def _read_datetime(self, prompt: str) -> datetime:
        while True:
            value = self._read_text(prompt)
            try:
                parsed = datetime.fromisoformat(value)
            except ValueError:
                self._output("Enter a date as YYYY-MM-DD or an ISO datetime.")
                continue
            if parsed.tzinfo is not None:
                self._output("Enter a local datetime without a timezone suffix.")
                continue
            return parsed

    def _read_date(self, prompt: str) -> date:
        return self._read_datetime(prompt).date()

    def _run_submenu(
        self,
        title: str,
        actions: dict[str, tuple[str, Callable[[], object]]],
    ) -> None:
        while True:
            self._output(f"\n{title}")
            for key, (label, _) in actions.items():
                self._output(f"{key}. {label}")
            self._output("0. Back")
            try:
                choice = self._input("Select an option: ").strip()
            except EOFError:
                return
            if choice == "0":
                return
            action = actions.get(choice)
            if action is None:
                self._output("Invalid option. Choose one of the listed numbers.")
                continue
            try:
                self._display(action[1]())
            except Exception as error:
                self._report_error(error)

    def _display(self, value: object) -> None:
        if value is None:
            self._output("No matching record was found.")
            return
        if isinstance(value, bool):
            self._output("Success." if value else "No record was changed.")
            return
        if isinstance(value, list | tuple):
            if not value:
                self._output("No records found.")
                return
            for item in value:
                self._output(self._format_record(item))
            return
        self._output(self._format_record(value))

    def _format_record(self, value: object) -> str:
        if isinstance(value, Venue):
            return (
                f"Venue {value.venue_id}: {value.venue_name}, {value.city}; "
                f"capacity {value.capacity}"
            )
        if isinstance(value, Event):
            venue_name = value.venue.venue_name if value.venue is not None else "unassigned"
            return (
                f"Event {value.event_id}: {value.event_name} at {venue_name}; "
                f"date {value.event_date}; sold {value.tickets_sold}; status {value.status}"
            )
        if isinstance(value, Attendee):
            return (
                f"Attendee {value.attendee_id}: {value.first_name} {value.last_name}; "
                f"{value.email}"
            )
        if isinstance(value, Ticket):
            return (
                f"Ticket {value.ticket_id}: {value.ticket_type}; event "
                f"{value.event.event_id if value.event else 'none'}; attendee "
                f"{value.attendee.attendee_id if value.attendee else 'none'}; "
                f"{value.price.amount} {value.price.currency}"
            )
        if isinstance(value, Vendor):
            return f"Vendor {value.vendor_id}: {value.vendor_name}; {value.service_type}"
        if isinstance(value, VendorBooking):
            return (
                f"Booking {value.booking_id}: event "
                f"{value.event.event_id if value.event else 'none'}, vendor "
                f"{value.vendor.vendor_id if value.vendor else 'none'}; "
                f"{value.booking_date}; {value.cost.amount} {value.cost.currency}"
            )
        return str(value)

    def _report_error(self, error: Exception) -> None:
        self._output(f"Operation could not be completed: {error}")

    def _venue_menu(self) -> None:
        services = self._get_services()
        self._run_submenu(
            "Venue Operations",
            {
                "1": ("Get venue by ID", lambda: services.venues.get_venue_by_id(self._read_int("Venue ID: ", 1))),
                "2": ("Get all venues", services.venues.get_all_venues),
                "3": ("Add venue", lambda: services.venues.add_venue(self._prompt_venue())),
                "4": ("Update venue", lambda: self._update_venue(services)),
                "5": ("Delete venue", lambda: services.venues.delete_venue(self._read_int("Venue ID: ", 1))),
            },
        )

    def _prompt_venue(self, venue_id: int | None = None) -> Venue:
        return Venue(
            venue_id,
            self._read_text("Venue name: "),
            self._read_text("City: "),
            self._read_int("Capacity: ", 1),
        )

    def _update_venue(self, services: ServiceBundle) -> bool:
        venue_id = self._read_int("Venue ID: ", 1)
        if services.venues.get_venue_by_id(venue_id) is None:
            self._output("Venue not found.")
            return False
        return services.venues.update_venue(self._prompt_venue(venue_id))

    def _event_menu(self) -> None:
        services = self._get_services()
        self._run_submenu(
            "Event Operations",
            {
                "1": ("Get event by ID", lambda: services.events.get_event_by_id(self._read_int("Event ID: ", 1))),
                "2": ("Get all events", services.events.get_all_events),
                "3": ("Add event", lambda: services.events.add_event(self._prompt_event(services))),
                "4": ("Update event", lambda: self._update_event(services)),
                "5": ("Delete event", lambda: services.events.delete_event(self._read_int("Event ID: ", 1))),
            },
        )

    def _prompt_event(self, services: ServiceBundle, event_id: int | None = None) -> Event:
        venue_id = self._read_int("Venue ID: ", 1)
        venue = services.venues.get_venue_by_id(venue_id)
        if venue is None:
            raise ValueError(f"Venue with ID {venue_id} was not found.")
        return Event(
            event_id,
            self._read_text("Event name: "),
            venue,
            self._read_datetime("Event date/time (ISO): "),
            self._read_int("Tickets sold: ", 0),
            self._read_text("Status: "),
        )

    def _update_event(self, services: ServiceBundle) -> bool:
        event_id = self._read_int("Event ID: ", 1)
        if services.events.get_event_by_id(event_id) is None:
            self._output("Event not found.")
            return False
        return services.events.update_event(self._prompt_event(services, event_id))

    def _attendee_menu(self) -> None:
        services = self._get_services()
        self._run_submenu(
            "Attendee Operations",
            {
                "1": ("Get attendee by ID", lambda: services.attendees.get_attendee_by_id(self._read_int("Attendee ID: ", 1))),
                "2": ("Get all attendees", services.attendees.get_all_attendees),
                "3": ("Add attendee", lambda: services.attendees.add_attendee(self._prompt_attendee())),
                "4": ("Update attendee", lambda: self._update_attendee(services)),
                "5": ("Delete attendee", lambda: services.attendees.delete_attendee(self._read_int("Attendee ID: ", 1))),
            },
        )

    def _prompt_attendee(self, attendee_id: int | None = None) -> Attendee:
        return Attendee(
            attendee_id,
            self._read_text("First name: "),
            self._read_text("Last name: "),
            self._read_text("Email: "),
        )

    def _update_attendee(self, services: ServiceBundle) -> bool:
        attendee_id = self._read_int("Attendee ID: ", 1)
        if services.attendees.get_attendee_by_id(attendee_id) is None:
            self._output("Attendee not found.")
            return False
        return services.attendees.update_attendee(self._prompt_attendee(attendee_id))

    def _ticket_menu(self) -> None:
        services = self._get_services()
        self._run_submenu(
            "Ticket Operations",
            {
                "1": ("Get ticket by ID", lambda: services.tickets.get_ticket_by_id(self._read_int("Ticket ID: ", 1))),
                "2": ("Get all tickets", services.tickets.get_all_tickets),
                "3": ("Add/issue ticket", lambda: services.tickets.add_ticket(self._prompt_ticket(services))),
                "4": ("Update ticket", lambda: self._update_ticket(services)),
                "5": ("Delete/refund ticket", lambda: services.tickets.delete_ticket(self._read_int("Ticket ID: ", 1))),
            },
        )

    def _prompt_ticket(self, services: ServiceBundle, ticket_id: int | None = None) -> Ticket:
        event_id = self._read_int("Event ID: ", 1)
        event = services.events.get_event_by_id(event_id)
        attendee_id = self._read_int("Attendee ID: ", 1)
        attendee = services.attendees.get_attendee_by_id(attendee_id)
        if attendee is None:
            raise ValueError(f"Attendee with ID {attendee_id} was not found.")
        ticket_kind = self._read_choice("Ticket type (1 General Admission, 2 VIP): ", {"1", "2"})
        price = Money(self._read_money("Price: "))
        purchase_date = datetime.now()
        if ticket_kind == "2":
            perks = [item.strip() for item in self._read_text("VIP perks (comma-separated): ").split(",") if item.strip()]
            return VipTicket(ticket_id, event, attendee, price, purchase_date, perks)
        return GeneralAdmissionTicket(ticket_id, event, attendee, price, purchase_date)

    def _update_ticket(self, services: ServiceBundle) -> bool:
        ticket_id = self._read_int("Ticket ID: ", 1)
        if services.tickets.get_ticket_by_id(ticket_id) is None:
            self._output("Ticket not found.")
            return False
        updated = self._prompt_ticket(services, ticket_id)
        return services.tickets.update_ticket(updated)

    def _vendor_menu(self) -> None:
        services = self._get_services()
        self._run_submenu(
            "Vendor Operations",
            {
                "1": ("Get vendor by ID", lambda: services.vendors.get_vendor_by_id(self._read_int("Vendor ID: ", 1))),
                "2": ("Get all vendors", services.vendors.get_all_vendors),
                "3": ("Add vendor", lambda: services.vendors.add_vendor(self._prompt_vendor())),
                "4": ("Update vendor", lambda: self._update_vendor(services)),
                "5": ("Delete vendor", lambda: services.vendors.delete_vendor(self._read_int("Vendor ID: ", 1))),
            },
        )

    def _prompt_vendor(self, vendor_id: int | None = None) -> Vendor:
        return Vendor(
            vendor_id,
            self._read_text("Vendor name: "),
            self._read_text("Service type: "),
        )

    def _update_vendor(self, services: ServiceBundle) -> bool:
        vendor_id = self._read_int("Vendor ID: ", 1)
        if services.vendors.get_vendor_by_id(vendor_id) is None:
            self._output("Vendor not found.")
            return False
        return services.vendors.update_vendor(self._prompt_vendor(vendor_id))

    def _vendor_booking_menu(self) -> None:
        services = self._get_services()
        self._run_submenu(
            "Vendor Booking Operations",
            {
                "1": ("Get booking by ID", lambda: services.bookings.get_vendor_booking_by_id(self._read_int("Booking ID: ", 1))),
                "2": ("Get all bookings", services.bookings.get_all_vendor_bookings),
                "3": ("Add/confirm booking", lambda: services.bookings.add_vendor_booking(self._prompt_booking(services))),
                "4": ("Update booking", lambda: self._update_booking(services)),
                "5": ("Delete booking", lambda: services.bookings.delete_vendor_booking(self._read_int("Booking ID: ", 1))),
            },
        )

    def _prompt_booking(self, services: ServiceBundle, booking_id: int | None = None) -> VendorBooking:
        event_id = self._read_int("Event ID: ", 1)
        event = services.events.get_event_by_id(event_id)
        vendor_id = self._read_int("Vendor ID: ", 1)
        vendor = services.vendors.get_vendor_by_id(vendor_id)
        if vendor is None:
            raise ValueError(f"Vendor with ID {vendor_id} was not found.")
        booking_date = self._read_date("Booking date (YYYY-MM-DD): ")
        cost = Money(self._read_money("Cost: "))
        return VendorBooking(booking_id, event, vendor, booking_date, cost)

    def _update_booking(self, services: ServiceBundle) -> bool:
        booking_id = self._read_int("Booking ID: ", 1)
        if services.bookings.get_vendor_booking_by_id(booking_id) is None:
            self._output("Booking not found.")
            return False
        return services.bookings.update_vendor_booking(self._prompt_booking(services, booking_id))

    def _domain_menu(self) -> None:
        services = self._get_services()
        self._run_submenu(
            "Domain Operations",
            {
                "1": ("Check venue capacity", lambda: self._check_venue_capacity(services)),
                "2": ("Purchase/sell ticket", lambda: self._purchase_ticket(services)),
                "3": ("Cancel event", lambda: services.events.cancel_event(services.events.get_event_by_id(self._read_int("Event ID: ", 1)))),
                "4": ("Get event remaining capacity", lambda: services.events.get_remaining_capacity(services.events.get_event_by_id(self._read_int("Event ID: ", 1)))),
                "5": ("Issue ticket", lambda: services.tickets.issue_ticket(self._prompt_ticket(services))),
                "6": ("Refund ticket", lambda: services.tickets.refund_ticket(self._get_ticket(services))),
                "7": ("Check vendor availability", lambda: self._check_vendor_availability(services)),
                "8": ("Confirm vendor booking", lambda: services.bookings.confirm_booking(self._get_booking(services))),
            },
        )

    def _check_venue_capacity(self, services: ServiceBundle) -> bool:
        venue_id = self._read_int("Venue ID: ", 1)
        venue = services.venues.get_venue_by_id(venue_id)
        if venue is None:
            raise ValueError(f"Venue with ID {venue_id} was not found.")
        return services.venues.has_available_capacity(
            venue,
            self._read_int("Requested tickets: ", 0),
            self._read_int("Already sold: ", 0),
        )

    def _purchase_ticket(self, services: ServiceBundle) -> Attendee:
        ticket = self._prompt_ticket(services)
        return services.attendees.purchase_ticket(ticket.attendee, ticket)

    def _check_vendor_availability(self, services: ServiceBundle) -> bool:
        vendor_id = self._read_int("Vendor ID: ", 1)
        vendor = services.vendors.get_vendor_by_id(vendor_id)
        if vendor is None:
            raise ValueError(f"Vendor with ID {vendor_id} was not found.")
        return services.vendors.is_available(
            vendor,
            self._read_date("Proposed date (YYYY-MM-DD): "),
        )

    def _get_ticket(self, services: ServiceBundle) -> Ticket:
        ticket_id = self._read_int("Ticket ID: ", 1)
        ticket = services.tickets.get_ticket_by_id(ticket_id)
        if ticket is None:
            raise ValueError(f"Ticket with ID {ticket_id} was not found.")
        return ticket

    def _get_booking(self, services: ServiceBundle) -> VendorBooking:
        booking_id = self._read_int("Booking ID: ", 1)
        booking = services.bookings.get_vendor_booking_by_id(booking_id)
        if booking is None:
            raise ValueError(f"Booking with ID {booking_id} was not found.")
        return booking

    def _report_menu(self) -> None:
        services = self._get_services()
        self._run_submenu(
            "Reports",
            {
                "1": ("Top grossing events", lambda: ReportGenerator.get_top_grossing_events(services.tickets.get_all_tickets(), self._read_int("Top N: ", 1))),
                "2": ("Venues near capacity", lambda: ReportGenerator.get_venues_near_capacity(services.events.get_all_events(), self._read_int("Threshold percent (0-100): ", 0, 100))),
                "3": ("Vendor utilization", lambda: ReportGenerator.get_vendor_utilization(services.bookings.get_all_vendor_bookings())),
                "4": ("Monthly ticket sales", lambda: ReportGenerator.get_monthly_ticket_sales(services.tickets.get_all_tickets())),
                "5": ("Event profitability", lambda: ReportGenerator.get_event_profitability(services.events.get_all_events(), services.tickets.get_all_tickets(), services.bookings.get_all_vendor_bookings())),
                "6": ("Repeat attendees", lambda: ReportGenerator.get_repeat_attendees(services.tickets.get_all_tickets(), self._read_int("Minimum distinct events (more than): ", 0))),
            },
        )

    def _concurrency_menu(self) -> None:
        self._run_submenu(
            "Concurrency Scenarios",
            {
                "1": ("Run all four concurrency scenarios", self._run_concurrency_demo),
            },
        )

    @staticmethod
    def _run_concurrency_demo() -> None:
        from main.concurrency_demo import run_demo

        run_demo()

    def _read_choice(self, prompt: str, valid_choices: set[str]) -> str:
        while True:
            choice = self._input(prompt).strip()
            if choice in valid_choices:
                return choice
            self._output(f"Choose one of: {', '.join(sorted(valid_choices))}.")


if __name__ == "__main__":
    MainModule.main()
