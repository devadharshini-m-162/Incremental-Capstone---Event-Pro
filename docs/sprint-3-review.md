# Sprint 3 Review

## Review Demo

Run the complete domain, service, exception, concurrency, and report demonstration with:

```bash
.venv-3.13/bin/python -m main.sprint3_review
```

## Evidence

- Six service ABCs define the CRUD contracts and their domain operations.
- Seven Python domain errors are exported from the exception package and raised by the relevant domain or service paths.
- The in-memory services implement CRUD and domain behavior against a shared store.
- `ReportGenerator` provides all six collection-based reports, with empty-input, threshold, refund, currency, and loss cases covered.
- The four concurrency scenarios cover parallel ticket sales, cancellation refunds, vendor availability, and dashboard loading. Ticket sales and refunds synchronize shared state.
- The review demo prints timestamps for the parallel sale scenario and exercises domain errors and all six reports.
- The Python 3.13 unittest suite has 20 passing test methods.

## Verification

```bash
.venv-3.13/bin/python -m compileall -q entity dao exception util main tests
.venv-3.13/bin/python -m unittest discover -s tests -p 'test_*.py' -v
.venv-3.13/bin/python -m main.sprint3_review
```

## Remaining Project Work

Sprint 4 is still outstanding: SQL Server connection settings and utilities, database-backed service implementations, the menu-driven `MainModule`, database integration and mocked-DAO tests, README/setup instructions, and final integration demo. Sprint 3 completion does not mean the overall capstone is finished.