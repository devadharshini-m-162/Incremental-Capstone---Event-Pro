USE EventProDB;
GO

SET XACT_ABORT OFF;

DECLARE @TestResults TABLE (
    TestName NVARCHAR(100) NOT NULL,
    Result NVARCHAR(4) NOT NULL,
    Details NVARCHAR(4000) NULL
);

BEGIN TRY
    BEGIN TRANSACTION;

    IF NOT EXISTS (SELECT 1 FROM dbo.Venue WHERE VenueID = 1)
        OR NOT EXISTS (SELECT 1 FROM dbo.Attendee WHERE AttendeeID = 1)
        OR NOT EXISTS (SELECT 1 FROM dbo.Vendor WHERE VendorID = 1)
        OR NOT EXISTS (SELECT 1 FROM dbo.[Event] WHERE EventID = 1)
    BEGIN
        THROW 51000, N'Expected S1-T4 sample data is missing from EventProDB.', 1;
    END;

    INSERT INTO dbo.Venue (VenueName, City, Capacity)
    VALUES (N'S1-T5 Valid Capacity', N'Test City', 1);
    INSERT INTO @TestResults VALUES
        (N'Capacity check accepts positive capacity', N'PASS', N'Capacity 1 was accepted.');

    BEGIN TRY
        INSERT INTO dbo.Venue (VenueName, City, Capacity)
        VALUES (N'S1-T5 Invalid Capacity', N'Test City', 0);
        INSERT INTO @TestResults VALUES
            (N'Capacity check rejects zero', N'FAIL', N'Capacity 0 was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'Capacity check rejects zero',
             CASE WHEN ERROR_NUMBER() = 547 AND ERROR_MESSAGE() LIKE N'%CK_Venue_Capacity%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    INSERT INTO dbo.Attendee (FirstName, LastName, Email)
    VALUES (N'S1-T5', N'Unique Valid', N's1t5.valid@example.com');
    INSERT INTO @TestResults VALUES
        (N'Email unique constraint accepts a new email', N'PASS', N'A distinct email was accepted.');

    BEGIN TRY
        INSERT INTO dbo.Attendee (FirstName, LastName, Email)
        VALUES (N'S1-T5', N'Unique Invalid', N'alex.morgan@example.com');
        INSERT INTO @TestResults VALUES
            (N'Email unique constraint rejects a duplicate', N'FAIL', N'A duplicate email was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'Email unique constraint rejects a duplicate',
             CASE WHEN ERROR_NUMBER() IN (2601, 2627)
                       AND ERROR_MESSAGE() LIKE N'%UQ_Attendee_Email%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    INSERT INTO dbo.Ticket (EventID, AttendeeID, TicketType, Price, PurchaseDate)
    VALUES (1, 1, N'S1-T5 Valid Price', 0.00, '2026-12-01T10:00:00');
    INSERT INTO @TestResults VALUES
        (N'Price check accepts zero', N'PASS', N'Price 0.00 was accepted.'),
        (N'Ticket Event foreign key accepts an existing event', N'PASS', N'EventID 1 was accepted.'),
        (N'Ticket Attendee foreign key accepts an existing attendee', N'PASS', N'AttendeeID 1 was accepted.');

    BEGIN TRY
        INSERT INTO dbo.Ticket (EventID, AttendeeID, TicketType, Price, PurchaseDate)
        VALUES (1, 1, N'S1-T5 Invalid Price', -1.00, '2026-12-01T10:00:00');
        INSERT INTO @TestResults VALUES
            (N'Price check rejects a negative price', N'FAIL', N'Price -1.00 was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'Price check rejects a negative price',
             CASE WHEN ERROR_NUMBER() = 547 AND ERROR_MESSAGE() LIKE N'%CK_Ticket_Price%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    BEGIN TRY
        INSERT INTO dbo.Ticket (EventID, AttendeeID, TicketType, Price, PurchaseDate)
        VALUES (2147483647, 1, N'S1-T5 Invalid Event FK', 10.00, '2026-12-01T10:00:00');
        INSERT INTO @TestResults VALUES
            (N'Ticket Event foreign key rejects a missing event', N'FAIL', N'An unknown EventID was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'Ticket Event foreign key rejects a missing event',
             CASE WHEN ERROR_NUMBER() = 547 AND ERROR_MESSAGE() LIKE N'%FK_Ticket_Event%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    BEGIN TRY
        INSERT INTO dbo.Ticket (EventID, AttendeeID, TicketType, Price, PurchaseDate)
        VALUES (1, 2147483647, N'S1-T5 Invalid Attendee FK', 10.00, '2026-12-01T10:00:00');
        INSERT INTO @TestResults VALUES
            (N'Ticket Attendee foreign key rejects a missing attendee', N'FAIL', N'An unknown AttendeeID was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'Ticket Attendee foreign key rejects a missing attendee',
             CASE WHEN ERROR_NUMBER() = 547 AND ERROR_MESSAGE() LIKE N'%FK_Ticket_Attendee%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    INSERT INTO dbo.[Event] (EventName, VenueID, EventDate, TicketsSold, [Status])
    VALUES (N'S1-T5 Valid Venue FK', 1, '2027-02-01T18:00:00', 0, N'Scheduled');
    INSERT INTO @TestResults VALUES
        (N'Event Venue foreign key accepts an existing venue', N'PASS', N'VenueID 1 was accepted.');

    BEGIN TRY
        INSERT INTO dbo.[Event] (EventName, VenueID, EventDate, TicketsSold, [Status])
        VALUES (N'S1-T5 Invalid Venue FK', 2147483647, '2027-02-02T18:00:00', 0, N'Scheduled');
        INSERT INTO @TestResults VALUES
            (N'Event Venue foreign key rejects a missing venue', N'FAIL', N'An unknown VenueID was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'Event Venue foreign key rejects a missing venue',
             CASE WHEN ERROR_NUMBER() = 547 AND ERROR_MESSAGE() LIKE N'%FK_Event_Venue%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    INSERT INTO dbo.VendorBooking (EventID, VendorID, BookingDate, Cost)
    VALUES (1, 1, '2027-02-01', 100.00);
    INSERT INTO @TestResults VALUES
        (N'VendorBooking Event foreign key accepts an existing event', N'PASS', N'EventID 1 was accepted.'),
        (N'VendorBooking Vendor foreign key accepts an existing vendor', N'PASS', N'VendorID 1 was accepted.');

    BEGIN TRY
        INSERT INTO dbo.VendorBooking (EventID, VendorID, BookingDate, Cost)
        VALUES (2147483647, 1, '2027-02-01', 100.00);
        INSERT INTO @TestResults VALUES
            (N'VendorBooking Event foreign key rejects a missing event', N'FAIL', N'An unknown EventID was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'VendorBooking Event foreign key rejects a missing event',
             CASE WHEN ERROR_NUMBER() = 547 AND ERROR_MESSAGE() LIKE N'%FK_VendorBooking_Event%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    BEGIN TRY
        INSERT INTO dbo.VendorBooking (EventID, VendorID, BookingDate, Cost)
        VALUES (1, 2147483647, '2027-02-01', 100.00);
        INSERT INTO @TestResults VALUES
            (N'VendorBooking Vendor foreign key rejects a missing vendor', N'FAIL', N'An unknown VendorID was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'VendorBooking Vendor foreign key rejects a missing vendor',
             CASE WHEN ERROR_NUMBER() = 547 AND ERROR_MESSAGE() LIKE N'%FK_VendorBooking_Vendor%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    INSERT INTO dbo.[Event] (EventName, VenueID, EventDate, [Status])
    VALUES (N'S1-T5 TicketsSold Default', 1, '2027-02-03T18:00:00', N'Confirmed');
    INSERT INTO @TestResults
    SELECT N'TicketsSold default applies when omitted',
           CASE WHEN TicketsSold = 0 THEN N'PASS' ELSE N'FAIL' END,
           CONCAT(N'Observed TicketsSold = ', TicketsSold, N'.')
    FROM dbo.[Event]
    WHERE EventName = N'S1-T5 TicketsSold Default';

    BEGIN TRY
        INSERT INTO dbo.[Event] (EventName, VenueID, EventDate, TicketsSold, [Status])
        VALUES (N'S1-T5 Null TicketsSold', 1, '2027-02-04T18:00:00', NULL, N'Scheduled');
        INSERT INTO @TestResults VALUES
            (N'TicketsSold explicit NULL rejected by NOT NULL', N'FAIL', N'An explicit NULL was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'TicketsSold explicit NULL rejected by NOT NULL',
             CASE WHEN ERROR_NUMBER() = 515 AND ERROR_MESSAGE() LIKE N'%TicketsSold%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    INSERT INTO dbo.[Event] (EventName, VenueID, EventDate, TicketsSold)
    VALUES (N'S1-T5 Status Default', 1, '2027-02-05T18:00:00', 0);
    INSERT INTO @TestResults
    SELECT N'Status default applies when omitted',
           CASE WHEN [Status] = N'Scheduled' THEN N'PASS' ELSE N'FAIL' END,
           CONCAT(N'Observed Status = ', [Status], N'.')
    FROM dbo.[Event]
    WHERE EventName = N'S1-T5 Status Default';

    BEGIN TRY
        INSERT INTO dbo.[Event] (EventName, VenueID, EventDate, TicketsSold, [Status])
        VALUES (N'S1-T5 Null Status', 1, '2027-02-06T18:00:00', 0, NULL);
        INSERT INTO @TestResults VALUES
            (N'Status explicit NULL rejected by NOT NULL', N'FAIL', N'An explicit NULL was accepted.');
    END TRY
    BEGIN CATCH
        INSERT INTO @TestResults VALUES
            (N'Status explicit NULL rejected by NOT NULL',
             CASE WHEN ERROR_NUMBER() = 515 AND ERROR_MESSAGE() LIKE N'%Status%'
                  THEN N'PASS' ELSE N'FAIL' END,
             ERROR_MESSAGE());
    END CATCH;

    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;

SELECT TestName, Result, Details
FROM @TestResults
ORDER BY TestName;

IF EXISTS (SELECT 1 FROM @TestResults WHERE Result = N'FAIL')
BEGIN
    THROW 51001, N'One or more S1-T5 constraint verification tests failed.', 1;
END;
GO