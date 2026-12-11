# BUSLANE Week 6 report

## 1. Title details
- **App:** BUSLANE
- **Setting:** Bus terminal queue during peak travel seasons (school breaks, long weekends)
- **Name:** Juniezsa Cassandra C. Bacus
- **Student ID:** 2024-0291
- **Section:** CS2A
- **Date:** December 11, 2026
- **Pull request:** [\[PR link\]](https://github.com/Juniezsa/CCC181-BUSLANEapp/pull/7)

## 2. Plan
Before writing SQL or API routes, I documented 6 database questions (covering joins, window functions, aggregates/CTE, `LEFT JOIN`, scalar subquery, and Christian Gomes's custom seat-utilization report) and 10 `/api/v1` endpoints, including BUSLANE's setting-specific `boarding-schedules` resource.

- Query & endpoint plan: [docs/week6/plan.md](plan.md)
- Live API documentation: [docs/api.md](../api.md)

## 3. Queries

### 3a. Staff dashboard join + waiting-long scalar subquery (FR-03, FR-05)
Replaced N+1 lazy-loading on `/staff` (12 `SELECT` statements → 6 `SELECT` statements; 0 per-ticket queries) with one multi-table `JOIN` and a scalar subquery flagging waiting passengers older than the average call time:

```sql
SELECT t.id,
       p.name  AS person,
       s.bus_type || ' | ' || s.trips AS service,
       o.name  AS origin,
       d.name  AS destination,
       t.passenger_type,
       (t.passenger_type IN ('Senior Citizen', 'PWD')) AS is_priority,
       t.status,
       t.created_at,
       t.notified_at,
       (
           t.status = 'waiting'
           AND t.created_at < now() - (
               SELECT AVG(called_at - created_at)
               FROM tickets
               WHERE called_at IS NOT NULL
           )
       ) AS waiting_long
FROM tickets t
JOIN passengers p ON p.id = t.passenger_id
JOIN services s   ON s.id = t.service_id
JOIN locations o  ON o.id = t.origin_id
JOIN locations d  ON d.id = t.destination_id
WHERE (
          (:view = 'boarded' AND t.status = 'on-board')
       OR (:view = 'waiting' AND t.status = 'waiting')
       OR (:view = 'queue'   AND t.status IN ('waiting', 'called'))
      )
  AND (CAST(:service_id AS integer) IS NULL OR t.service_id = :service_id)
  AND (CAST(:origin AS text) IS NULL OR o.name = :origin)
  AND (CAST(:destination AS text) IS NULL OR d.name = :destination)
  AND (
          CAST(:q_like AS text) IS NULL
       OR p.name ILIKE :q_like
       OR (CAST(:q_id AS integer) IS NOT NULL AND t.id = :q_id)
      )
ORDER BY
    CASE WHEN :view = 'boarded' THEN 0 WHEN t.status = 'called' THEN 0 ELSE 1 END,
    CASE WHEN :view = 'boarded' THEN 0 WHEN t.passenger_type IN ('Senior Citizen', 'PWD') THEN 0 ELSE 1 END,
    t.created_at,
    t.id;
```

![Staff dashboard with join and waiting-long badge](screenshots/staff-dashboard.png)

### 3b. Window function: position in line (FR-02, FR-07)
Computes *"You are number X of Y in line"* per bus service, keeping Senior Citizens & PWDs first with `id` as a deterministic tiebreaker:

```sql
WITH line AS (
    SELECT id,
           ROW_NUMBER() OVER (
               PARTITION BY service_id
               ORDER BY CASE WHEN passenger_type IN ('Senior Citizen', 'PWD') THEN 0 ELSE 1 END,
                        created_at,
                        id
           ) AS position,
           COUNT(*) OVER (PARTITION BY service_id) AS in_line
    FROM tickets
    WHERE status = 'waiting'
)
SELECT position, in_line FROM line WHERE id = :ticket_id;
```

![My place showing window-function position](screenshots/my-place-position.png)

### 3c. Reports page: daily summary, today by bus service, and Christian Gomes's seat utilization report (FR-08, FR-18 ★)

**Daily summary (GROUP BY, FILTER, CTE):**
```sql
WITH daily AS (
    SELECT (created_at AT TIME ZONE 'Asia/Manila')::date AS day,
           COUNT(*)                                      AS joined,
           COUNT(*) FILTER (WHERE status IN ('on-board', 'in route', 'arrived')) AS boarded,
           COUNT(*) FILTER (WHERE status = 'no-show')    AS no_show,
           COUNT(*) FILTER (WHERE status = 'left')       AS left_queue
    FROM tickets
    GROUP BY 1
)
SELECT day, joined, boarded, no_show, left_queue,
       ROUND(100.0 * boarded / joined, 1) AS boarded_pct
FROM daily
ORDER BY day DESC
LIMIT 7;
```

**Today by bus service (LEFT JOIN keeping zero-ticket services + interval average):**
```sql
SELECT s.id,
       s.bus_type || ' | ' || s.trips AS service,
       s.capacity,
       COUNT(t.id)                    AS tickets,
       AVG(t.called_at - t.created_at) AS avg_wait
FROM services s
LEFT JOIN tickets t
       ON t.service_id = s.id
      AND (t.created_at AT TIME ZONE 'Asia/Manila')::date
          = (now() AT TIME ZONE 'Asia/Manila')::date
GROUP BY s.id, s.bus_type, s.trips, s.capacity
ORDER BY tickets DESC, service;
```

**Christian Gomes's custom report — Bus seat utilization & drop-offs per bus per day (JOIN + CTE + FILTER):**
```sql
WITH per_bus_day AS (
    SELECT (t.created_at AT TIME ZONE 'Asia/Manila')::date AS day,
           s.bus_type || ' | ' || s.trips                  AS service,
           s.capacity,
           COUNT(*) FILTER (WHERE t.status IN ('on-board', 'in route', 'arrived')) AS boarded,
           COUNT(*) FILTER (WHERE t.status = 'no-show')    AS no_show,
           COUNT(*) FILTER (WHERE t.status = 'left')       AS left_queue
    FROM tickets t
    JOIN services s ON s.id = t.service_id
    GROUP BY 1, s.id, s.bus_type, s.trips, s.capacity
)
SELECT day, service, capacity, boarded, no_show, left_queue,
       ROUND(100.0 * boarded / capacity, 1) AS seat_fill_pct
FROM per_bus_day
ORDER BY day DESC, service
LIMIT 14;
```

![Staff reports page](screenshots/reports.png)

## 4. Correctness
Expected-versus-actual hand check from [docs/week6/queries.md](queries.md):

| Query | Expected (by hand) | Actual | Match? |
| --- | --- | --- | --- |
| Daily summary (2026-12-11) | joined 6, boarded 1, no-show 0, left 0, 16.7% | joined 6, boarded 1, no-show 0, left 0, 16.7% | Yes |
| Daily summary (2026-12-10) | joined 1, boarded 0, no-show 0, left 0, 0.0% | joined 1, boarded 0, no-show 0, left 0, 0.0% | Yes |
| Today by bus service (2026-12-11) | Air Con \| Regular Trip: 6; Air Con \| Non-Stop: 0; Non-Aircon \| Regular Trip: 0; Non-Aircon \| 5 Stops: 0 | Air Con \| Regular Trip: 6 (26 min avg wait); Air Con \| Non-Stop: 0 (—); Non-Aircon \| 5 Stops: 0 (—); Non-Aircon \| Regular Trip: 0 (—) | Yes |
| Bus seat utilization (2026-12-11) | Air Con \| Regular Trip: 1 / 45 boarded, 0 no-show, 0 left, 2.2% | Air Con \| Regular Trip: 1 / 45 boarded, 0 no-show, 0 left, 2.2% | Yes |
| Bus seat utilization (2026-12-10) | Air Con \| Regular Trip: 0 / 45 boarded, 0 no-show, 0 left, 0.0% | Air Con \| Regular Trip: 0 / 45 boarded, 0 no-show, 0 left, 0.0% | Yes |

## 5. Concurrency
Full details in [docs/week6/concurrency.md](concurrency.md).

Two simultaneous PostgreSQL sessions ran the priority-ordered `Call Next` query on `service_id = 2`:

```text
=== TEST 1: FOR UPDATE (Session 2 waits until Session 1 commits) ===
[Session 1] BEGIN; locked ticket id = 1 (holding lock for 1.5s)...
[Session 1] COMMIT;
[Session 2] Blocked for 1.52s waiting on Session 1, then got ticket id = 1; COMMIT;

=== TEST 2: FOR UPDATE SKIP LOCKED (Session 2 skips locked row immediately) ===
[Session 1] BEGIN; locked ticket id = 1
[Session 2] Did NOT wait (0.0033s) -> skipped #1 and locked ticket id = 3
```

- **BUSLANE race conditions prevented:**
  1. Two conductors pressing **Call Next** at once → prevented by `with_for_update(skip_locked=True)` in `queries.call_next()`, shared by both `/staff/call-next` and `POST /api/v1/services/{id}/call-next`.
  2. A passenger double-tapping **Join Queue** on slow terminal mobile data → prevented by the partial unique index `uq_tickets_one_open_per_trip` (`409 Conflict`).

## 6. Performance
Full details in [docs/week6/performance.md](performance.md). Tested on **192,700 tickets** (5,000 test passengers, 90 days) before and after migration `c8fac74715f6_add_ticket_indexes.py` (`ix_tickets_passenger_id`, `ix_tickets_waiting`, `ix_tickets_created_at`):

**Before (`8.926 ms`, cost `2928.37..2936.53`):**
```text
 Sort  (cost=2928.37..2936.53 rows=3263 width=12) (actual time=8.457..8.599 rows=3129 loops=1)
   Sort Key: created_at, id
   Sort Method: quicksort  Memory: 194kB
   ->  Bitmap Heap Scan on tickets  (cost=390.75..2737.94 rows=3263 width=12) (actual time=1.673..7.501 rows=3129 loops=1)
         Recheck Cond: ((service_id = 2) AND ((status)::text = ANY ('{waiting,called}'::text[])))
         Filter: ((status)::text = 'waiting'::text)
         Heap Blocks: exact=1622
         ->  Bitmap Index Scan on uq_tickets_one_open_per_trip  (cost=0.00..389.94 rows=3263 width=0) (actual time=1.465..1.466 rows=3129 loops=1)
               Index Cond: (service_id = 2)
 Planning Time: 0.879 ms
 Execution Time: 8.926 ms
```

**After (`0.881 ms`, cost `0.29..128.06` — ~10× faster):**
```text
 Index Only Scan using ix_tickets_waiting on tickets  (cost=0.29..128.06 rows=3187 width=12) (actual time=0.079..0.744 rows=3129 loops=1)
   Index Cond: (service_id = 2)
   Heap Fetches: 6
 Planning Time: 0.572 ms
 Execution Time: 0.881 ms
```

Adding the partial composite index `ix_tickets_waiting (service_id, created_at, id) WHERE status = 'waiting'` eliminated both the 1,622-block heap scan and the in-memory quicksort. After measuring, the development database was cleanly rebuilt from scratch (`docker compose down -v`, `up -d`, `db upgrade`, `seed`).

## 7. API
Full documentation: [docs/api.md](../api.md).

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/services` | List active bus services | 200 | | FR-01, FR-10, FR-19 |
| `GET /api/v1/locations` | List terminal locations | 200 | | FR-01, FR-19 |
| `GET /api/v1/tickets` | List tickets, filtered and paged | 200 | 400 | FR-03, FR-17, FR-19 |
| `POST /api/v1/tickets` | Join the queue | 201 | 400, 409, 422 | FR-01, FR-07, FR-10, FR-19 |
| `GET /api/v1/tickets/{id}` | Get one ticket with queue position | 200 | 404 | FR-02, FR-11, FR-19 |
| `PATCH /api/v1/tickets/{id}` | Change ticket status (state machine) | 200 | 400, 404, 409, 422 | FR-03, FR-09, FR-14, FR-19 |
| `DELETE /api/v1/tickets/{id}` | Remove a mistaken ticket | 204 | 404 | FR-12, FR-19 |
| `POST /api/v1/services/{id}/call-next` | Call next waiting passenger safely | 200 | 404, 409 | FR-05, FR-07, FR-19 |
| `GET /api/v1/boarding-schedules` | List boarding schedules | 200 | 400 | FR-11 ★, FR-06 ★, FR-19 |
| `POST /api/v1/boarding-schedules` | Create or update a boarding schedule | 201 | 400, 422 | FR-11 ★, FR-06 ★, FR-19 |

**Success response:**
![API success response](screenshots/api-success.png)

**Error response (consistent JSON format):**
![API error response](screenshots/api-error.png)

## 8. Tests
Exported Postman collection: [docs/week6/buslane.postman_collection.json](buslane.postman_collection.json) (20 requests covering success and failure for every endpoint). Full automated test log: [docs/week6/test-output.txt](test-output.txt).

![Postman Collection Runner results](screenshots/postman-runner.png)

## 9. Reflection
- **What was hardest:** Designing queries that stayed true to BUSLANE's domain rules — especially keeping priority passengers (`Senior Citizen`, `PWD`) ahead of regular passengers inside both the `ROW_NUMBER()` window function and the `FOR UPDATE SKIP LOCKED` transaction, and generating 200,000 test rows that satisfied `CHECK (destination_id <> origin_id)` and the partial unique index `uq_tickets_one_open_per_trip`.
- **One thing to improve in the API before Flutter starts using it:** Add **authentication and privacy-safe ticket lookup** — protect staff-only endpoints (`PATCH`, `DELETE`, `call-next`, `POST /boarding-schedules`) behind staff auth (Week 11), and give passengers a private ticket lookup code/token instead of relying on mobile-number lookup, while continuing to keep phone numbers out of `ticket_json` responses.

## 10. Declaration
- Used an AI coding assistant (Antigravity) for step-by-step guidance, reviewing SQL queries and Alembic index migrations, running concurrency, `EXPLAIN ANALYZE`, and live API tests, and formatting API documentation and the Postman collection. All setting-specific design decisions, testing, screenshots, and final verification are my own.
