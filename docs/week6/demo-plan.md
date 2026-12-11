# BUSLANE Initial Presentation Plan (7 Minutes)

## Run of show

| Time | Part | What I will show |
| --- | --- | --- |
| 1 min | **Problem** | Bus terminal crowding during peak travel seasons; personas (**Oberin Dallas**, commuting student, and **Christian Gomes**, ticket conductor); problem statement and MVP (`docs/requirements.md`). |
| 2 min | **User flow** | On a 375 px phone-width screen: open BUSLANE → join the queue for `Air Con \| Non-Stop` (CDO → Iligan) → view **My place** (*"You are number X of Y in line"* + auto-refresh) → switch to **Staff Dashboard** → **CALL Next**, mark **Boarded**, and show priority passengers moving first. |
| 1 min | **Data** | Show `docs/week4/ERD.png` (5 related tables), run `SELECT id, status, service_id, created_at FROM tickets ORDER BY id;` in `psql`, and open `/staff/reports` (Daily Summary, Today by Bus Service with 0-ticket buses, and Bus Seat Utilization). |
| 2 min | **API** | Open Postman, run the **BUSLANE** collection in Collection Runner (all 20 requests passing), then send one request that fails on purpose (`POST /api/v1/tickets` returning `422` field errors or `PATCH` returning `409 Conflict`). |
| 1 min | **Code** | Walk through `call_next()` and `WAITING_LIST` in `queries.py` (showing `FOR UPDATE SKIP LOCKED`, named bound parameters, and the `waiting_long` subquery) and `update_ticket()` in `api.py` (state machine). |

*(For the final demonstration on December 16, add 2–3 minutes for the Flutter mobile app consuming `/api/v1` and any fixes from initial presentation feedback.)*

## Failure plan
- Start Docker Desktop, run `docker compose up -d`, verify `docker compose ps` is **healthy**, seed data (`flask --app app seed`), and start Flask **10 minutes before my turn**.
- Keep Postman already open with the `BUSLANE` collection loaded and `base_url = http://127.0.0.1:5000`.
- Keep all screenshots in `docs/week4/screenshots/` and `docs/week6/screenshots/` ready in case Docker, Wi-Fi, or the projector fails.

## Practised Q&A answers
- **Data (tables, keys, delete rules):** BUSLANE has 5 normalized tables (`locations`, `services`, `passengers`, `boarding_schedules`, `tickets`). Every foreign key uses `ON DELETE RESTRICT` so deleting a bus, location, or passenger can never erase historical boarding/no-show tickets. Instead of deleting used bus services, staff switch `services.is_active` to `false`.
- **Queries (join & index):** `WAITING_LIST` joins `tickets`, `passengers`, `services`, and `locations` (twice, as `o` and `d`) in one round trip, eliminating the N+1 query problem (12 → 6 queries). Our partial composite index `ix_tickets_waiting (service_id, created_at, id) WHERE status = 'waiting'` switched `EXPLAIN ANALYZE` from a `Bitmap Heap Scan + Sort` (`8.926 ms`) to an `Index Only Scan` (`0.881 ms`, ~10× faster).
- **Concurrency:** Two conductors tapping **Call Next** simultaneously are protected by `FOR UPDATE SKIP LOCKED` inside `call_next()`: the second transaction immediately skips the locked row and claims the next waiting passenger. Two rapid taps on **Join Queue** are blocked by the partial unique index `uq_tickets_one_open_per_trip`.
- **API design (status codes & PATCH vs PUT):** `201 Created` + `Location` for new tickets, `204 No Content` for deletes, `400` for unreadable JSON/bad query params, `422` for valid JSON with invalid field values, and `409 Conflict` when a request contradicts current state (like boarding a ticket that already left). We use `PATCH` because we are updating only the `status` field, not replacing the entire ticket resource (`PUT`).
- **Validation (skipping the form):** Browser attributes (`required`, `maxlength`, `pattern`) are only for UX. Flask validates every field on `POST /join` and `/api/v1/...` (returning `400`/`422`), and PostgreSQL enforces `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, and partial unique indexes as the final layer.
- **Process:** Every week has its own GitHub issue (`#1`, `#2`, `#6`), feature branch (`feature/week3-interface`, `feature/week4-database`, `feature/week6-api`), regular commits per part, merged PR, and release tag (`week3`, `week4`, `week6`).
