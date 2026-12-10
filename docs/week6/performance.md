# BUSLANE Index & Performance Test (Part 6)

## Dataset
Inserted 5,000 test passengers and 192,700 tickets spread across 90 days (12,710 waiting), then ran `ANALYZE tickets;`.

## Query tested
```sql
EXPLAIN ANALYZE
SELECT id FROM tickets
WHERE service_id = 2 AND status = 'waiting'
ORDER BY created_at, id;
```

## Before adding indexes
```text
                                                                    QUERY PLAN
---------------------------------------------------------------------------------------------------------------------------------------------------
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
(11 rows)
```

## After adding indexes
Added `ix_tickets_passenger_id`, `ix_tickets_waiting` (`(service_id, created_at, id) WHERE status = 'waiting'`), and `ix_tickets_created_at` via migration `c8fac74715f6_add_ticket_indexes.py`, ran `flask --app app db upgrade` and `VACUUM ANALYZE tickets;`, and re-ran the exact same query:

```text
                                                                QUERY PLAN
------------------------------------------------------------------------------------------------------------------------------------------
 Index Only Scan using ix_tickets_waiting on tickets  (cost=0.29..128.06 rows=3187 width=12) (actual time=0.079..0.744 rows=3129 loops=1)
   Index Cond: (service_id = 2)
   Heap Fetches: 6
 Planning Time: 0.572 ms
 Execution Time: 0.881 ms
(5 rows)
```

## Comparison
- **Plan change:** Before the migration, PostgreSQL had to run a `Bitmap Index Scan` on `uq_tickets_one_open_per_trip`, read **1,622 heap blocks** with a `Bitmap Heap Scan`, and sort 3,129 rows in memory (`quicksort`, `194 kB`). After adding `ix_tickets_waiting`, PostgreSQL switched to an **`Index Only Scan using ix_tickets_waiting`** with **no Sort step** and only 6 heap fetches, because the partial composite index already filters `status = 'waiting'` and stores `(service_id, created_at, id)` in the exact `ORDER BY` order.
- **Cost & speed:** Estimated total cost dropped from **2936.53** to **128.06** (~23× lower), and actual execution time dropped from **8.926 ms** to **0.881 ms** (~10× faster) across 192,700 tickets.
- **Rebuild check (6e):** After measuring, the development database was reset with `docker compose down -v`, `docker compose up -d`, `flask --app app db upgrade` (applying all three migrations cleanly), and `flask --app app seed`.
