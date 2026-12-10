# BUSLANE Week 6 Plan: Queries and REST API

## 1a. Questions the app asks the database

| Question | Who asks | Requirement | Kind of query |
| --- | --- | --- | --- |
| Who is waiting or called for a bus, with their name, route, and bus service? | Staff (Christian Gomes) | FR-03, FR-05 | JOIN across `tickets`, `passengers`, `services`, and `locations` (origin & destination) |
| What number am I in line, out of how many waiting for this bus (priority first)? | Passenger (Oberin Dallas) | FR-02, FR-07 | Window function (`ROW_NUMBER()` and `COUNT(*) OVER (PARTITION BY service_id ...)`) in a CTE |
| How many passengers joined, boarded, were no-shows, or left each day (last 7 days)? | Staff (Christian Gomes) | FR-18 ★ | Aggregate with `COUNT(*) FILTER (WHERE ...)` in a CTE |
| Which bus services had tickets today — including services with zero tickets — and what is the average wait time? | Staff (Christian Gomes) | FR-08, FR-18 ★ | `LEFT JOIN` with `GROUP BY` and `AVG(called_at - created_at)` |
| Which waiting passengers have waited longer than the average wait time? | Staff (Christian Gomes) | FR-03, FR-05 | Scalar subquery inside the dashboard `SELECT` |
| How many passengers boarded, left, or were no-shows per bus service per day, and what percentage of seats were filled? *(Staff persona report from Week 4 reflection)* | Staff (Christian Gomes) | FR-08, FR-18 ★ | Multi-table `JOIN` + `GROUP BY (day, service)` + `FILTER` + seat-fill percentage in a CTE |

## 1b. REST API endpoints (`/api/v1`)

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/services` | List active bus services (`bus_type`, `trips`, `capacity`) | 200 | | FR-01, FR-10, FR-19 |
| `GET /api/v1/locations` | List terminal locations (for origin/destination pickers) | 200 | | FR-01, FR-19 |
| `GET /api/v1/tickets` | List tickets, filtered (`status`, `service_id`) and paged (`limit`, `offset`) | 200 | 400 | FR-03, FR-17, FR-19 |
| `POST /api/v1/tickets` | Join the queue and create a ticket | 201 | 400, 409, 422 | FR-01, FR-07, FR-10, FR-19 |
| `GET /api/v1/tickets/{id}` | Get one ticket with its window-function position, route, and schedule | 200 | 404 | FR-02, FR-11, FR-19 |
| `PATCH /api/v1/tickets/{id}` | Change ticket status (`called`, `on-board`, `no-show`, `left`, `waiting`) following allowed transitions | 200 | 400, 404, 409, 422 | FR-03, FR-09, FR-14, FR-19 |
| `DELETE /api/v1/tickets/{id}` | Permanently remove a mistaken ticket | 204 | 404 | FR-12, FR-19 |
| `POST /api/v1/services/{id}/call-next` | Call the next waiting passenger for a bus (priority first, `FOR UPDATE SKIP LOCKED`) | 200 | 404, 409 | FR-05, FR-07, FR-19 |
| `GET /api/v1/boarding-schedules` | List boarding schedules *(BUSLANE setting-specific resource)* | 200 | 400 | FR-11 ★, FR-06 ★, FR-19 |
| `POST /api/v1/boarding-schedules` | Create or update a boarding schedule (`boarding_time`, `departure_time`, `bus_status`) *(BUSLANE setting-specific resource)* | 201 | 400, 422 | FR-11 ★, FR-06 ★, FR-19 |