class Venue:
    def __init__(
        self,
        venue_id: int | None = None,
        venue_name: str = "",
        city: str = "",
        capacity: int = 1,
    ) -> None:
        self._venue_id = venue_id
        self._venue_name = venue_name
        self._city = city
        self.capacity = capacity

    @property
    def venue_id(self) -> int | None:
        return self._venue_id

    @venue_id.setter
    def venue_id(self, value: int | None) -> None:
        self._venue_id = value

    @property
    def venue_name(self) -> str:
        return self._venue_name

    @venue_name.setter
    def venue_name(self, value: str) -> None:
        self._venue_name = value

    @property
    def city(self) -> str:
        return self._city

    @city.setter
    def city(self, value: str) -> None:
        self._city = value

    @property
    def capacity(self) -> int:
        return self._capacity

    @capacity.setter
    def capacity(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError("Venue capacity must be a positive integer.")
        self._capacity = value

    def has_available_capacity(self, requested: int, already_sold: int) -> bool:
        if isinstance(requested, bool) or not isinstance(requested, int) or requested < 0:
            raise ValueError("Requested capacity must be a non-negative integer.")
        if isinstance(already_sold, bool) or not isinstance(already_sold, int) or already_sold < 0:
            raise ValueError("Tickets sold must be a non-negative integer.")
        return requested + already_sold <= self._capacity