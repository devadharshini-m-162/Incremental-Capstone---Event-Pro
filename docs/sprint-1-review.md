# Sprint 1 Review

Date: 2026-12-07

## Demo Evidence

- Created the `EventProDB` schema in SQL Server and confirmed the database context.
- Confirmed table counts: 10 venues, 20 events, 10 attendees, 200 tickets, 10 vendors, and 10 vendor bookings.
- Ran the S1-T5 verification script; it returned 20 test results without a failure error.

## Retrospective

- Keep: separate the schema, seed data, and constraint verification into focused SQL scripts.
- Improve: run each edited SQL script against SQL Server before relying on its output; the first count summary used a reserved alias and needed correction.

## Schema Decision

The DDL uses `NOT NULL` for the defined fields, including required foreign keys and fields governed by checks or defaults. This is stricter than some column definitions explicitly state in the case study, but is retained as the required-field policy for this implementation.