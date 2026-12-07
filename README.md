# EventPro

EventPro is a Python 3.13 console application backed by Microsoft SQL Server. It models venues, events, attendees, tickets, vendors, and vendor bookings, with reports and concurrency demonstrations.

## Prerequisites

Use **Windows PowerShell** for the commands in this guide. Install:

- Python 3.13
- [uv](https://docs.astral.sh/uv/getting-started/installation/) for Python and virtual-environment management
- Docker Desktop for Windows, configured to run Linux containers
- Microsoft ODBC Driver 18 for SQL Server, x64

After installing the ODBC driver, open **ODBC Data Sources (64-bit)** from the Start menu, select **Drivers**, and confirm that `ODBC Driver 18 for SQL Server` is listed. Restart PowerShell after installing tools so their commands are available.

## Python Setup

From PowerShell in the project directory:

```powershell
uv python install 3.13
uv venv --python 3.13 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

The repository pins the interpreter family in [.python-version](.python-version). The ODBC driver is a Windows system dependency; `pyodbc` is installed in the virtual environment.

## Start SQL Server

Start Docker Desktop first. Skip this step if the `sqlserver` container is already running. For a new local Developer container, replace the placeholder with a strong password that meets SQL Server's complexity rules (uppercase, lowercase, digit, and symbol):

```powershell
docker run --name sqlserver `
  -e ACCEPT_EULA=Y `
  -e MSSQL_PID=Developer `
  -e "MSSQL_SA_PASSWORD=<YourStrong!Passw0rd>" `
  -p 1433:1433 `
  -v eventpro_sqlserver_data:/var/opt/mssql `
  -d mcr.microsoft.com/mssql/server:2022-latest
```

Check that it is ready:

```powershell
docker ps --filter name=sqlserver
docker logs sqlserver
```

Do not commit, screenshot, or share the password. If the container exits, run `docker logs sqlserver` to see whether the password failed SQL Server's complexity requirements.

## Configure the Connection

Create the local settings file if it does not already exist:

```powershell
Copy-Item config.ini.example config.ini
```

Edit `config.ini` locally. Set the password to the same `sa` password used for the container. `config.ini` is excluded from Git; never commit it or share the password. The example uses `TrustServerCertificate = yes` for the self-signed certificate in a local Docker setup. Use a properly trusted certificate and stricter certificate verification outside local development.

The connection uses `localhost:1433`, database `EventProDB`, and `ODBC Driver 18 for SQL Server` by default. Change the hostname, database, username, port, or driver in the local file if your setup differs.

## Create and Verify the Database

Run the scripts in order. `sqlcmd` prompts for the `sa` password:

```powershell
docker cp sql/01_create_schema.sql sqlserver:/tmp/01_create_schema.sql
docker exec -it sqlserver /opt/mssql-tools18/bin/sqlcmd `
  -S localhost -U sa -C -b -i /tmp/01_create_schema.sql

docker cp sql/02_seed_data.sql sqlserver:/tmp/02_seed_data.sql
docker exec -it sqlserver /opt/mssql-tools18/bin/sqlcmd `
  -S localhost -U sa -C -b -i /tmp/02_seed_data.sql

docker cp sql/03_verify_constraints.sql sqlserver:/tmp/03_verify_constraints.sql
docker exec -it sqlserver /opt/mssql-tools18/bin/sqlcmd `
  -S localhost -U sa -C -b -i /tmp/03_verify_constraints.sql
```

The seed script inserts 10 venues, 20 events, 10 attendees, 200 tickets, 10 vendors, and 10 vendor bookings. It expects empty tables and is intended to run once; do not rerun it against an already seeded database. The verification script runs constraint probes in a transaction and rolls them back.

## Run the Application

Start the database-backed menu:

```powershell
.venv\Scripts\python.exe -m main.main_module
```

The menu provides Venue, Event, Attendee, Ticket, Vendor, and Vendor Booking operations; domain operations; six reports; and concurrency scenarios. Enter `0` to exit. Invalid menu input and service/domain errors are reported in the console, and the menu continues.

Run the Sprint 3 domain, service, report, and concurrency review demonstrations separately with:

```powershell
.venv\Scripts\python.exe -m main.sprint3_review
.venv\Scripts\python.exe -m main.concurrency_demo
```

## Run Tests

```powershell
.venv\Scripts\python.exe -m compileall -q entity dao exception util main tests
.venv\Scripts\python.exe -m unittest discover -s tests -p 'test_*.py' -v
```

The suite covers custom errors, service behavior, report boundaries, concurrent sales/refunds, connection-string settings, database transaction handling, and menu input/error handling. It also includes an opt-in SQL Server integration smoke test that cleans up its temporary row.

### Run the SQL Server Integration Test

After running the schema and seed scripts, run the opt-in integration smoke test against the SQL Server configured in `config.ini`. It creates one temporary venue and removes it before finishing:

```powershell
$env:EVENTPRO_RUN_SQL_INTEGRATION = "1"
.venv\Scripts\python.exe -m unittest tests.test_sql_server_integration -v
Remove-Item Env:EVENTPRO_RUN_SQL_INTEGRATION
```

The normal test command skips this test, so it never changes a database unintentionally.

## Project Layout

- `entity/`: domain entities, ticket hierarchy, and immutable `Money` value
- `dao/`: Python service contracts, in-memory services, and SQL-backed services
- `exception/`: custom domain errors
- `util/`: property reader, connection/context helpers, reports, and concurrency scenarios
- `main/`: console application and demonstration entry points
- `sql/`: SQL Server schema, seed, and constraint verification scripts
- `tests/`: unittest coverage
- `docs/`: ER diagram and sprint review notes

## Sample Console Captures

![EventPro menu and database-backed venue list](docs/screenshots/main-menu.png)

![Concurrency and report demonstration output](docs/screenshots/concurreny-and-reports.png)
