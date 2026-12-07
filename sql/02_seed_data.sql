USE EventProDB;
GO

SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (SELECT 1 FROM dbo.Venue)
        OR EXISTS (SELECT 1 FROM dbo.[Event])
        OR EXISTS (SELECT 1 FROM dbo.Attendee)
        OR EXISTS (SELECT 1 FROM dbo.Ticket)
        OR EXISTS (SELECT 1 FROM dbo.Vendor)
        OR EXISTS (SELECT 1 FROM dbo.VendorBooking)
    BEGIN
        THROW 51000, N'Seed script expects all EventProDB tables to be empty.', 1;
    END;

    INSERT INTO dbo.Venue (VenueName, City, Capacity)
    VALUES
        (N'Harbor Convention Hall', N'Seattle', 500),
        (N'Northstar Arena', N'Minneapolis', 1200),
        (N'Willow Creek Pavilion', N'Austin', 350),
        (N'Grand Meridian Center', N'Chicago', 900),
        (N'Cedar Grove Theater', N'Portland', 280),
        (N'Riverside Exhibition Hall', N'Denver', 650),
        (N'Brighton Events Center', N'Boston', 420),
        (N'Lakeview Performance Hall', N'Madison', 300),
        (N'Foundry Arts Venue', N'Pittsburgh', 240),
        (N'Summit Conference Hall', N'Phoenix', 800);

    INSERT INTO dbo.[Event] (EventName, VenueID, EventDate, TicketsSold)
    VALUES
        (N'Winter Design Forum', 1, '2027-01-01T18:00:00', 10),
        (N'Indie Music Showcase', 1, '2027-01-02T19:00:00', 10),
        (N'Community Food Festival', 2, '2027-01-03T11:00:00', 10),
        (N'Product Leaders Summit', 2, '2027-01-04T09:00:00', 10),
        (N'Film and Story Weekend', 3, '2027-01-05T17:00:00', 10),
        (N'Urban Garden Expo', 3, '2027-01-06T10:00:00', 10),
        (N'Future of Learning', 4, '2027-01-07T09:00:00', 10),
        (N'Jazz at the Meridian', 4, '2027-01-08T20:00:00', 10),
        (N'Open Source Day', 5, '2027-01-09T10:00:00', 10),
        (N'Local Makers Market', 5, '2027-01-10T12:00:00', 10),
        (N'Climate Action Workshop', 6, '2027-01-11T09:30:00', 10),
        (N'Classical Evening', 6, '2027-01-12T19:30:00', 10),
        (N'Creative Technology Fair', 7, '2027-01-13T10:00:00', 10),
        (N'Neighborhood Arts Night', 7, '2027-01-14T18:00:00', 10),
        (N'Data for Good Conference', 8, '2027-01-15T09:00:00', 10),
        (N'Acoustic Sessions', 8, '2027-01-16T19:00:00', 10),
        (N'Independent Publishing Fair', 9, '2027-01-17T11:00:00', 10),
        (N'Game Creators Meetup', 9, '2027-01-18T16:00:00', 10),
        (N'Sustainable Cities Forum', 10, '2027-01-19T09:00:00', 10),
        (N'Winter Lights Celebration', 10, '2027-01-20T18:00:00', 10);

    INSERT INTO dbo.Attendee (FirstName, LastName, Email)
    VALUES
        (N'Alex', N'Morgan', N'alex.morgan@example.com'),
        (N'Jordan', N'Lee', N'jordan.lee@example.com'),
        (N'Taylor', N'Patel', N'taylor.patel@example.com'),
        (N'Casey', N'Nguyen', N'casey.nguyen@example.com'),
        (N'Riley', N'Brooks', N'riley.brooks@example.com'),
        (N'Jamie', N'Rivera', N'jamie.rivera@example.com'),
        (N'Quinn', N'Foster', N'quinn.foster@example.com'),
        (N'Avery', N'Kim', N'avery.kim@example.com'),
        (N'Drew', N'Bennett', N'drew.bennett@example.com'),
        (N'Sam', N'Okafor', N'sam.okafor@example.com');

    INSERT INTO dbo.Vendor (VendorName, ServiceType)
    VALUES
        (N'Northline Catering', N'Catering'),
        (N'ClearTone Audio', N'Audio'),
        (N'Bluebird Security', N'Security'),
        (N'BrightFrame Media', N'Photography'),
        (N'Gather Rentals', N'Furniture Rental'),
        (N'GreenRoute Transport', N'Transportation'),
        (N'Petal and Pine', N'Florist'),
        (N'SignalWorks', N'Lighting'),
        (N'Paper Lantern Print', N'Printing'),
        (N'Fresh Press Coffee', N'Beverage Service');

    INSERT INTO dbo.VendorBooking (EventID, VendorID, BookingDate, Cost)
    VALUES
        (1, 1, '2027-01-01', 1800.00),
        (2, 2, '2027-01-02', 950.00),
        (3, 3, '2027-01-03', 700.00),
        (4, 4, '2027-01-04', 500.00),
        (5, 5, '2027-01-05', 1100.00),
        (6, 6, '2027-01-06', 850.00),
        (7, 7, '2027-01-07', 600.00),
        (8, 8, '2027-01-08', 1250.00),
        (9, 9, '2027-01-09', 450.00),
        (10, 10, '2027-01-10', 400.00);

    ;WITH TicketNumbers AS (
        SELECT 1 AS TicketNumber
        UNION ALL
        SELECT TicketNumber + 1
        FROM TicketNumbers
        WHERE TicketNumber < 200
    )
    INSERT INTO dbo.Ticket (EventID, AttendeeID, TicketType, Price, PurchaseDate)
    SELECT
        ((TicketNumber - 1) / 10) + 1,
        ((TicketNumber - 1) % 10) + 1,
        CASE
            WHEN TicketNumber % 10 = 0 THEN N'VIP'
            WHEN TicketNumber % 5 = 0 THEN N'Early Bird'
            ELSE N'General Admission'
        END,
        CASE
            WHEN TicketNumber % 10 = 0 THEN 120.00
            WHEN TicketNumber % 5 = 0 THEN 75.00
            ELSE 50.00
        END,
        DATEADD(MINUTE, TicketNumber, CONVERT(DATETIME2, '2026-12-01T10:00:00'))
    FROM TicketNumbers
    OPTION (MAXRECURSION 200);

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO

SELECT N'Venue' AS TableName, COUNT_BIG(*) AS RowsInTable FROM dbo.Venue
UNION ALL SELECT N'Event', COUNT_BIG(*) FROM dbo.[Event]
UNION ALL SELECT N'Attendee', COUNT_BIG(*) FROM dbo.Attendee
UNION ALL SELECT N'Ticket', COUNT_BIG(*) FROM dbo.Ticket
UNION ALL SELECT N'Vendor', COUNT_BIG(*) FROM dbo.Vendor
UNION ALL SELECT N'VendorBooking', COUNT_BIG(*) FROM dbo.VendorBooking;
GO