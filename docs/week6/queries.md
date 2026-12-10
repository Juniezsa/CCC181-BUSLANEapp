# BUSLANE Week 6 Queries

## Part 2: Staff dashboard join (N+1 fix)
- **Requirement:** FR-03, FR-05
- **Dataset:** `service_id = 2` (`Air Con | Regular Trip`), 7 waiting/called tickets across 6 distinct passengers.
- **SELECT statements before (2a, N+1):** **12** (1 `SELECT tickets` + 6 separate `SELECT passengers` queries from lazy-loading `t.passenger.name`, plus 5 page/filter queries).
- **SELECT statements after (2d, 1 JOIN query):** **6** (1 multi-table `JOIN` query in `queries.py` fetching tickets, passengers, services, and origin/destination locations in one round trip, plus the same 5 page/filter queries — 0 per-ticket queries).
- **Row-count check:** `SELECT count(*) FROM tickets WHERE service_id = 2 AND status IN ('waiting', 'called');` returned **7**, matching the **7** rows displayed on `/staff`.