# BUSLANE Week 6 Queries

## Part 2: Staff dashboard join (N+1 fix)
- **Requirement:** FR-03, FR-05
- **Dataset:** `service_id = 2` (`Air Con | Regular Trip`), 7 waiting/called tickets across 6 distinct passengers.
- **SELECT statements before (2a, N+1):** **12** (1 `SELECT tickets` + 6 separate `SELECT passengers` queries from lazy-loading `t.passenger.name`, plus 5 page/filter queries).
- **SELECT statements after (2d, 1 JOIN query):** **6** (1 multi-table `JOIN` query in `queries.py` fetching tickets, passengers, services, and origin/destination locations in one round trip, plus the same 5 page/filter queries — 0 per-ticket queries).
- **Row-count check:** `SELECT count(*) FROM tickets WHERE service_id = 2 AND status IN ('waiting', 'called');` returned **7**, matching the **7** rows displayed on `/staff`.

## Part 4: Expected vs. Actual hand check

| Query | Expected (by hand) | Actual | Match? |
| --- | --- | --- | --- |
| Daily summary (2026-12-11) | joined 6, boarded 1, no-show 0, left 0, 16.7% | joined 6, boarded 1, no-show 0, left 0, 16.7% | Yes |
| Daily summary (2026-12-10) | joined 1, boarded 0, no-show 0, left 0, 0.0% | joined 1, boarded 0, no-show 0, left 0, 0.0% | Yes |
| Today by bus service (2026-12-11) | Air Con \| Regular Trip: 6; Air Con \| Non-Stop: 0; Non-Aircon \| Regular Trip: 0; Non-Aircon \| 5 Stops: 0 | Air Con \| Regular Trip: 6 (26 min avg wait); Air Con \| Non-Stop: 0 (—); Non-Aircon \| 5 Stops: 0 (—); Non-Aircon \| Regular Trip: 0 (—) | Yes |
| Bus seat utilization (2026-12-11) | Air Con \| Regular Trip: 1 / 45 boarded, 0 no-show, 0 left, 2.2% | Air Con \| Regular Trip: 1 / 45 boarded, 0 no-show, 0 left, 2.2% | Yes |
| Bus seat utilization (2026-12-10) | Air Con \| Regular Trip: 0 / 45 boarded, 0 no-show, 0 left, 0.0% | Air Con \| Regular Trip: 0 / 45 boarded, 0 no-show, 0 left, 0.0% | Yes |


## SQL queries used (Parts 2–4)

### 1. Staff dashboard join + waiting-long scalar subquery (`WAITING_LIST`)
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

### 2. Window function: position in line (`POSITION`)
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

### 3. Daily summary: GROUP BY, FILTER, and CTE (`DAILY_SUMMARY`)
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

### 4. Today by bus service: LEFT JOIN + interval average (`SERVICES_TODAY`)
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

### 5. Christian Gomes's custom report: Bus seat utilization & drop-offs (`BUS_UTILIZATION`)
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
