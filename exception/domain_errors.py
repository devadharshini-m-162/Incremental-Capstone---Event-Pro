class VenueCapacityExceededError(Exception):
    pass


class VendorDoubleBookingError(Exception):
    pass


class EventCancellationError(Exception):
    pass


class InvalidTicketPriceError(Exception):
    pass


class RefundProcessingError(Exception):
    pass


class EventNotFoundError(Exception):
    pass


class DuplicateAttendeeError(Exception):
    pass