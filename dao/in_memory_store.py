from dataclasses import dataclass, field
from threading import RLock
from typing import Any

from entity.attendee import Attendee
from entity.event import Event
from entity.ticket import Ticket
from entity.vendor import Vendor
from entity.vendor_booking import VendorBooking
from entity.venue import Venue


@dataclass(slots=True)
class InMemoryStore:
    venues: list[Venue] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    attendees: list[Attendee] = field(default_factory=list)
    tickets: list[Ticket] = field(default_factory=list)
    vendors: list[Vendor] = field(default_factory=list)
    vendor_bookings: list[VendorBooking] = field(default_factory=list)
    lock: Any = field(default_factory=RLock, repr=False, compare=False)