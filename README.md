# BUSLANE

A queue management system designed for Bus Passenger and Staff. It manages passenger queue, priority seats, seat and passenger counts, and it shows if the bus is still waiting for passengers, especially during peak seasons. This eliminates long waits for the next bus, crowding at the entrance, and safety risks for passengers by letting passengers prebook their seats, track their place in the line, and see which bus they can board. The Terminal Staff (Ticket Clerk, Conductor, Dispatcher) can manage the passengers efficiently during peak hours.They can check whether each passenger meant to board is already on-board and whether any passenger has left their seats, and manage no-shows and priority passengers to keep boarding fast and orderly. 


## Setting
- **Setting:** Bus terminal, especially peak seasons (holidays, long weekends, school breaks)
- **Problem Solved:** Long waits, Line-cutting, Entrance crowding, and safety risks caused by manual queue system with no way to track seats, passengers, or boarding order.

## Documentation
- [Requirements](docs/requirements.md): what BUSLANE must do, with IDs and priorities
- [REST API Reference](docs/api.md): `/api/v1` endpoints, request/response examples, and error format
- [Personas](docs/week3/personas.md): the passenger and the conductor
- [Week 3 report](docs/week3/report.md): first interface, self-review and usability test
- [Week 4 report](docs/week4/report.md): PostgreSQL persistence, schema, migrations and validation
- [Week 6 report](docs/week6/report.md): advanced SQL queries, concurrency, indexes and `/api/v1` REST API

## How to run BUSLANE

### 1. Configure environment variables
Copy `.env.example` to `.env` and set your PostgreSQL password in both `POSTGRES_PASSWORD` and `DATABASE_URL`:

```bash
# Windows (PowerShell)
Copy-Item .env.example .env

# macOS/Linux
cp .env.example .env
```

### 2. Start PostgreSQL with Docker Compose
```bash
docker compose up -d
docker compose ps
```
Wait until `buslane-db` shows as **healthy**.

### 3. Create and activate a virtual environment
```bash
# create
python -m venv .venv

# activate
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
```

### 4. Install the required packages
```bash
pip install -r requirements.txt
```

### 5. Apply database migrations and seed starting data
```bash
flask --app app db upgrade
flask --app app seed
```

### 6. Run the app in debug mode
```bash
flask --app app run --debug
```

### 7. Open in your browser
```
http://127.0.0.1:5000
```

## Known Limitations
- **Open staff routes:** The staff pages (`/staff` and `/staff/services`) and their actions are currently accessible without a login. Staff authentication and route protection are tracked in the `Protect staff routes (Week 11)` issue and will be added in Week 11.