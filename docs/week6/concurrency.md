# BUSLANE Concurrency & Transaction Safety (Part 5)

## 5a. Two-session locking test

Tested against PostgreSQL 17 (`buslane-db`) on `service_id = 2` (`Air Con | Regular Trip`) with two simultaneous database transactions running the priority-ordered `Call Next` query:

```sql
BEGIN;
SELECT id FROM tickets
WHERE service_id = 2 AND status = 'waiting'
ORDER BY CASE WHEN passenger_type IN ('Senior Citizen', 'PWD') THEN 0 ELSE 1 END,
         created_at, id
LIMIT 1
FOR UPDATE;
```

### Observed output
```text
=== TEST 1: FOR UPDATE (Session 2 waits until Session 1 commits) ===
[Session 1] BEGIN; locked ticket id = 1 (holding lock for 1.5s)...
[Session 1] COMMIT;
[Session 2] Blocked for 1.52s waiting on Session 1, then got ticket id = 1; COMMIT;

=== TEST 2: FOR UPDATE SKIP LOCKED (Session 2 skips locked row immediately) ===
[Session 1] BEGIN; locked ticket id = 1
[Session 2] Did NOT wait (0.0033s) -> skipped #1 and locked ticket id = 3
```

### What happened
- **`FOR UPDATE`:** Session 1 locked Ticket `#1`. Session 2 ran the same query and **blocked for 1.52s** until Session 1 ran `COMMIT;`.
- **`FOR UPDATE SKIP LOCKED`:** Session 1 locked Ticket `#1`. Session 2 did **not wait** (`0.0033s`): PostgreSQL skipped the locked row `#1` and immediately returned the next waiting ticket in priority order (`#3`).
- In BUSLANE, `call_next()` uses `.with_for_update(skip_locked=True)` inside a short transaction that updates `status = 'called'`, `called_at = func.now()`, and `updated_at = func.now()`, then commits right away to release the lock.

## 5b. Race conditions in BUSLANE and how they are prevented

1. **Two conductors tapping Call Next at the exact same moment:**
   - *Risk:* Without a lock, both conductors read the same oldest waiting ticket (`#1`) and call the same passenger, while the next passenger (`#3`) is skipped.
   - *Protection:* **Row lock (`FOR UPDATE SKIP LOCKED`)** inside `call_next()`. The first conductor locks and calls `#1`; the second skips `#1` and immediately gets `#3`.

2. **A passenger double-tapping "Get Ticket" on slow terminal mobile data (Oberin Dallas's persona):**
   - *Risk:* Two `POST /join` or `POST /api/v1/tickets` requests arrive at the same instant for the same passenger, bus, and route. Both pass Python checks before either commits.
   - *Protection:* **Partial `UNIQUE` index (`uq_tickets_one_open_per_trip`)** on `tickets (passenger_id, service_id, origin_id, destination_id) WHERE status IN ('waiting', 'called')`, plus `UNIQUE` on `passengers.phone`. Only one insert can commit; the second raises `IntegrityError`, rolls back cleanly, and returns `409 Conflict`.
