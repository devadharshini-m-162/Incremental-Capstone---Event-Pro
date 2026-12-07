from exception.domain_errors import (
	DuplicateAttendeeError,
	EventCancellationError,
	EventNotFoundError,
	InvalidTicketPriceError,
	RefundProcessingError,
	VendorDoubleBookingError,
	VenueCapacityExceededError,
)

__all__ = [
	"DuplicateAttendeeError",
	"EventCancellationError",
	"EventNotFoundError",
	"InvalidTicketPriceError",
	"RefundProcessingError",
	"VendorDoubleBookingError",
	"VenueCapacityExceededError",
]
"""EventPro domain exceptions."""