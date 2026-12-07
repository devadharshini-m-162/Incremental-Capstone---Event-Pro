# EventPro ER Diagram

```mermaid
erDiagram
    Venue ||--o{ Event : hosts
    Event ||--o{ Ticket : has
    Attendee ||--o{ Ticket : purchases
    Event ||--o{ VendorBooking : has
    Vendor ||--o{ VendorBooking : provides

    Venue {
        int VenueID PK
        nvarchar VenueName "NVARCHAR(100)"
        nvarchar City "NVARCHAR(50)"
        int Capacity
    }

    Event {
        int EventID PK
        nvarchar EventName "NVARCHAR(150)"
        int VenueID FK
        datetime2 EventDate
        int TicketsSold
        nvarchar Status "NVARCHAR(20)"
    }

    Attendee {
        int AttendeeID PK
        nvarchar FirstName "NVARCHAR(50)"
        nvarchar LastName "NVARCHAR(50)"
        nvarchar Email "NVARCHAR(100)"
    }

    Ticket {
        int TicketID PK
        int EventID FK
        int AttendeeID FK
        nvarchar TicketType "NVARCHAR(30)"
        decimal Price "DECIMAL(10,2)"
        datetime2 PurchaseDate
    }

    Vendor {
        int VendorID PK
        nvarchar VendorName "NVARCHAR(100)"
        nvarchar ServiceType "NVARCHAR(50)"
    }

    VendorBooking {
        int BookingID PK
        int EventID FK
        int VendorID FK
        date BookingDate
        decimal Cost "DECIMAL(10,2)"
    }
```