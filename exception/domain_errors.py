class EventProError(Exception):
    """Base class for errors that can be safely shown by the console application."""


class DatabaseOperationError(EventProError):
    """Wraps a database-driver failure while preserving its original cause."""


class VenueCapacityExceededError(EventProError):
    pass


class VendorDoubleBookingError(EventProError):
    pass


class EventCancellationError(EventProError):
    pass


class InvalidTicketPriceError(EventProError):
    pass


class RefundProcessingError(EventProError):
    pass


class EventNotFoundError(EventProError):
    pass


class DuplicateAttendeeError(EventProError):
    pass
