# BUSLANE Week 4 report

## 1. Title details
- **App:** BUSLANE
- **Setting:** Bus terminal queue during peak travel seasons (school breaks, long weekends)
- **Name:** Juniezsa Cassandra C. Bacus
- **Student ID:** 2024-0291
- **Section:** CS2A
- **Date:** December 10, 2026
- **Pull request:** [\[Add PR link after opening PR\]](https://github.com/Juniezsa/CCC181-BUSLANEapp/pull/5)

## 2. Requirements
I wrote **17 functional requirements** (FR-01 to FR-17, including 4 setting-specific ★ requirements: FR-04, FR-06, FR-07, FR-11) and **5 non-functional requirements** (NFR-01 to NFR-05).

- **MVP:** FR-01, FR-02, FR-03, FR-04, FR-05, FR-07, FR-08, FR-09, FR-10, FR-14, and NFR-01, NFR-02, NFR-04, NFR-05. This is the smallest version where a passenger can join a line from home and a conductor can call and board passengers without losing any ticket.
- **Feedback from a real person:** I reviewed the list with a **Student Commuter** (matching my waiting-passenger persona). They said everything fit their preferences and picked **FR-07** (priority lane), **FR-09** (leave the queue), and **FR-13** (filter by origin and destination) as their top three. I kept the list as written since it already matched their needs, and updated FR-11, FR-12, and FR-16 to `Built (Week 4)` once implemented.

Full requirements: [docs/requirements.md](../requirements.md)

## 3. ERD
![ERD](ERD.png)

Relationships, read aloud:
- One passenger has many tickets (**1 : N**).
- One service has many tickets (**1 : N**).
- One location is the origin of many tickets (**1 : N**) and the destination of many tickets (**1 : N**).
- One service has many boarding schedules (**1 : N**).
- One location is the origin of many boarding schedules (**1 : N**) and the destination of many boarding schedules (**1 : N**).
- Each ticket belongs to exactly one passenger, one service, one origin, and one destination.
- Each boarding schedule belongs to exactly one service, one origin, and one destination.

Full schema design: [docs/week4/schema.md](schema.md)

## 4. Schema
Output of `\d` for all five tables in PostgreSQL 17:

```text
                                   Table "public.locations"
 Column |         Type          | Collation | Nullable |                Default                
--------+-----------------------+-----------+----------+---------------------------------------
 id     | integer               |           | not null | nextval('locations_id_seq'::regclass)
 name   | character varying(60) |           | not null | 
Indexes:
    "locations_pkey" PRIMARY KEY, btree (id)
    "locations_name_key" UNIQUE CONSTRAINT, btree (name)
Referenced by:
    TABLE "boarding_schedules" CONSTRAINT "boarding_schedules_destination_id_fkey" FOREIGN KEY (destination_id) REFERENCES locations(id) ON DELETE RESTRICT
    TABLE "boarding_schedules" CONSTRAINT "boarding_schedules_origin_id_fkey" FOREIGN KEY (origin_id) REFERENCES locations(id) ON DELETE RESTRICT
    TABLE "tickets" CONSTRAINT "tickets_destination_id_fkey" FOREIGN KEY (destination_id) REFERENCES locations(id) ON DELETE RESTRICT
    TABLE "tickets" CONSTRAINT "tickets_origin_id_fkey" FOREIGN KEY (origin_id) REFERENCES locations(id) ON DELETE RESTRICT

                                     Table "public.services"
  Column   |         Type          | Collation | Nullable |               Default                
-----------+-----------------------+-----------+----------+--------------------------------------
 id        | integer               |           | not null | nextval('services_id_seq'::regclass)
 bus_type  | character varying(20) |           | not null | 
 trips     | character varying(20) |           | not null | 
 capacity  | integer               |           | not null | 
 is_active | boolean               |           | not null | true
Indexes:
    "services_pkey" PRIMARY KEY, btree (id)
    "uq_services_bus_type_trips" UNIQUE CONSTRAINT, btree (bus_type, trips)
Check constraints:
    "ck_services_bus_type" CHECK (bus_type::text = ANY (ARRAY['Air Con'::character varying, 'Non-Aircon'::character varying]::text[]))
    "ck_services_capacity" CHECK (capacity > 0)
    "ck_services_trips" CHECK (trips::text = ANY (ARRAY['Non-Stop'::character varying, 'Regular Trip'::character varying, '5 Stops'::character varying]::text[]))
Referenced by:
    TABLE "boarding_schedules" CONSTRAINT "boarding_schedules_service_id_fkey" FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE RESTRICT
    TABLE "tickets" CONSTRAINT "tickets_service_id_fkey" FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE RESTRICT

                                    Table "public.passengers"
 Column |          Type          | Collation | Nullable |                Default                 
--------+------------------------+-----------+----------+----------------------------------------
 id     | integer                |           | not null | nextval('passengers_id_seq'::regclass)
 name   | character varying(120) |           | not null | 
 phone  | character varying(11)  |           | not null | 
Indexes:
    "passengers_pkey" PRIMARY KEY, btree (id)
    "passengers_phone_key" UNIQUE CONSTRAINT, btree (phone)
Check constraints:
    "ck_passengers_phone" CHECK (phone::text ~ '^09[0-9]{9}$'::text)
Referenced by:
    TABLE "tickets" CONSTRAINT "tickets_passenger_id_fkey" FOREIGN KEY (passenger_id) REFERENCES passengers(id) ON DELETE RESTRICT

                                         Table "public.boarding_schedules"
     Column     |           Type           | Collation | Nullable |                    Default                     
----------------+--------------------------+-----------+----------+------------------------------------------------
 id             | integer                  |           | not null | nextval('boarding_schedules_id_seq'::regclass)
 service_id     | integer                  |           | not null | 
 origin_id      | integer                  |           | not null | 
 destination_id | integer                  |           | not null | 
 boarding_time  | timestamp with time zone |           | not null | 
 departure_time | timestamp with time zone |           |          | 
 bus_status     | character varying(20)    |           | not null | 'arriving'::character varying
 created_at     | timestamp with time zone |           | not null | now()
Indexes:
    "boarding_schedules_pkey" PRIMARY KEY, btree (id)
    "uq_boarding_schedules_route" UNIQUE CONSTRAINT, btree (service_id, origin_id, destination_id)
Check constraints:
    "ck_boarding_schedules_bus_status" CHECK (bus_status::text = ANY (ARRAY['arriving'::character varying, 'boarding'::character varying, 'en route'::character varying]::text[]))
    "ck_boarding_schedules_route" CHECK (destination_id <> origin_id)
    "ck_boarding_schedules_times" CHECK (departure_time IS NULL OR departure_time > boarding_time)
Foreign-key constraints:
    "boarding_schedules_destination_id_fkey" FOREIGN KEY (destination_id) REFERENCES locations(id) ON DELETE RESTRICT
    "boarding_schedules_origin_id_fkey" FOREIGN KEY (origin_id) REFERENCES locations(id) ON DELETE RESTRICT
    "boarding_schedules_service_id_fkey" FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE RESTRICT

                                         Table "public.tickets"
     Column     |           Type           | Collation | Nullable |               Default               
----------------+--------------------------+-----------+----------+-------------------------------------
 id             | integer                  |           | not null | nextval('tickets_id_seq'::regclass)
 passenger_id   | integer                  |           | not null | 
 service_id     | integer                  |           | not null | 
 origin_id      | integer                  |           | not null | 
 destination_id | integer                  |           | not null | 
 passenger_type | character varying(20)    |           | not null | 
 status         | character varying(20)    |           | not null | 'waiting'::character varying
 created_at     | timestamp with time zone |           | not null | now()
 called_at      | timestamp with time zone |           |          | 
 notified_at    | timestamp with time zone |           |          | 
 updated_at     | timestamp with time zone |           | not null | now()
Indexes:
    "tickets_pkey" PRIMARY KEY, btree (id)
    "uq_tickets_one_open_per_trip" UNIQUE, btree (passenger_id, service_id, origin_id, destination_id) WHERE status::text = ANY (ARRAY['waiting'::character varying, 'called'::character varying]::text[])
Check constraints:
    "ck_tickets_passenger_type" CHECK (passenger_type::text = ANY (ARRAY['Regular'::character varying, 'Student'::character varying, 'Senior Citizen'::character varying, 'PWD'::character varying]::text[]))
    "ck_tickets_route" CHECK (destination_id <> origin_id)
    "ck_tickets_status" CHECK (status::text = ANY (ARRAY['waiting'::character varying, 'called'::character varying, 'on-board'::character varying, 'in route'::character varying, 'arrived'::character varying, 'left'::character varying, 'no-show'::character varying]::text[]))
Foreign-key constraints:
    "tickets_destination_id_fkey" FOREIGN KEY (destination_id) REFERENCES locations(id) ON DELETE RESTRICT
    "tickets_origin_id_fkey" FOREIGN KEY (origin_id) REFERENCES locations(id) ON DELETE RESTRICT
    "tickets_passenger_id_fkey" FOREIGN KEY (passenger_id) REFERENCES passengers(id) ON DELETE RESTRICT
    "tickets_service_id_fkey" FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE RESTRICT
```

## 5. Design decisions
1. **Priority is computed from `passenger_type`, not stored as a column:** In Week 3 each ticket dictionary had a `priority` boolean, which duplicated `passenger_type`. Moving to PostgreSQL, I kept `passenger_type` on `tickets` (`Regular`, `Student`, `Senior Citizen`, `PWD`) and computed `is_priority` as a Python property and SQL `CASE` expression so priority (FR-07) and queue position (FR-02) are never out of sync.
2. **Separate `boarding_schedules` table for bus and route times:** Boarding and departure times belong to a bus service and route (`service_id`, `origin_id`, `destination_id`), not to an individual passenger's ticket. Putting them in `boarding_schedules` (3NF) lets Christian Gomes update a bus's schedule once (FR-11 ★) and have every matching passenger ticket show the updated times automatically.
3. **Partial unique index to stop duplicate open tickets on slow mobile data:** Oberin Dallas's persona travels with weak mobile signal where a double-tap or retry could send two join requests. Adding `uq_tickets_one_open_per_trip` (`UNIQUE (passenger_id, service_id, origin_id, destination_id) WHERE status IN ('waiting', 'called')`) guarantees at the database level that a passenger can hold only one open ticket per trip while still being able to book again after boarding, leaving, or being marked no-show.
4. **Bidirectional SQLAlchemy relationships on all five tables:** Because `locations` is referenced twice by both `tickets` and `boarding_schedules` (`origin_id` and `destination_id`), I defined explicit `foreign_keys` and reverse `relationship(back_populates=...)` attributes on `Location` (`origin_tickets`, `destination_tickets`, `origin_schedules`, `destination_schedules`) as well as on `Service`, `Passenger`, `BoardingSchedule`, and `Ticket`.

## 6. Self-review
From [docs/week4/schema-review.md](schema-review.md), my self-review caught two main schema problems before writing any code:
- **Missing coverage for bus status (FR-06) and departure time (FR-11):** Added `boarding_schedules.bus_status` (`arriving`, `boarding`, `en route`) and `boarding_schedules.departure_time` with a `CHECK (departure_time IS NULL OR departure_time > boarding_time)` constraint, and updated FR-11 to cover both boarding and departure times.
- **Duplicate open tickets on slow connections:** Added the partial unique index `uq_tickets_one_open_per_trip` on `tickets` so double-taps are blocked by PostgreSQL, not just by browser JavaScript.
- **Shared phone number trade-off:** Noted that keeping `passengers.phone` `UNIQUE` lets `My Tickets` find a passenger's tickets without login, with the known trade-off that reusing a phone reuses the same passenger row.

## 7. Migrations
Both migration scripts live in `migrations/versions/` and were reviewed before upgrading:
1. `bc0c6637d7ab_initial_tables.py` — Creates the initial five tables (`locations`, `passengers`, `services`, `boarding_schedules`, `tickets`) with all primary keys, foreign keys (`ON DELETE RESTRICT`), `UNIQUE` constraints, `CHECK` constraints, and the partial unique index `uq_tickets_one_open_per_trip`.
2. `6372c312ba55_add_services_is_active.py` — Adds the NOT NULL `is_active` boolean column (with `server_default=sa.text('true')`) to `services` so staff can switch a bus service off without deleting its ticket history (FR-12). I held `is_active` out of the first migration specifically so this second migration could be generated, reviewed, downgraded, and re-upgraded cleanly against existing rows.

## 8. CRUD
Every route that modifies data uses `POST`.

- **Create** — `POST /join` (**FR-01**, **FR-07**, **FR-10**): validates passenger and trip details, reuses or creates the `Passenger` row by phone, and inserts a new `Ticket` in PostgreSQL.
  ![Create ticket](screenshots/crud-create.png)
- **Read** — `GET /queue/<int:ticket_id>` (**FR-02**, **FR-11**, **FR-15**): reads the ticket, service, route, boarding schedule, and computes `people_ahead` in SQL with timestamps formatted in Philippine time (`|local`).
  ![Read ticket](screenshots/crud-read.png)
- **Update** — `POST /staff/call-next` and `POST /staff/tickets/<int:ticket_id>/<action>` (**FR-03**, **FR-05**, **FR-14**): updates ticket status in PostgreSQL and records `called_at` and `updated_at` with `func.now()`.
  ![Update ticket status](screenshots/crud-update.png)
- **Soft delete** — `POST /queue/<int:ticket_id>/leave` (**FR-09**): changes `tickets.status` to `'left'` while keeping the row in PostgreSQL for reporting.
  ![Soft delete leave queue](screenshots/crud-soft-delete.png)
- **Hard delete** — `POST /staff/tickets/<int:ticket_id>/delete`: permanently removes a mistaken or test ticket after a JavaScript `data-confirm` prompt.
  ![Hard delete ticket](screenshots/crud-hard-delete.png)

## 9. Validation
Validation is enforced across all three layers (full evidence in [docs/week4/validation.md](validation.md)):
- **Browser:** `required`, `maxlength="120"` on name, `type="tel"`, `maxlength="11"`, and `pattern="09[0-9]{9}"` on phone, and `min="1"` on capacity.
- **Flask:** Three `curl.exe` POST requests bypassing the form (empty name/bad phone, 200-char name + same origin/destination, and joining a switched-off service `Air Con | 5 Stops`) all returned `HTTP/1.1 400 BAD REQUEST` with zero rows inserted.
- **PostgreSQL:** Nine direct `psql` tests verified every constraint type (`FOREIGN KEY`, `CHECK`, `UNIQUE`, `NOT NULL`, `ON DELETE RESTRICT`, and the partial unique index), plus one good insert confirming database defaults (`id`, `status='waiting'`, `created_at`, `updated_at`). `git grep` confirmed zero SQL f-strings in `*.py`.
- **Most useful PostgreSQL error:** `ERROR: duplicate key value violates unique constraint "uq_tickets_one_open_per_trip"` — it directly proved that even if a request bypasses the browser double-submit guard, PostgreSQL itself prevents duplicate open tickets for the same passenger and trip.

## 10. Persistence
Full steps and notes are in [docs/week4/persistence.md](persistence.md).

**Before restart (`docker compose down` + stopping Flask):**
![Staff dashboard before restart](screenshots/before-restart-dashboard.png)
![Tickets query before restart](screenshots/before-restart-psql.png)

**After restart (`docker compose up -d` + restarting Flask):**
![Staff dashboard after restart](screenshots/after-restart-dashboard.png)
![Tickets query after restart](screenshots/after-restart-psql.png)

- **NFR-01 result:** **Passed.** Every ticket ID, status, service, and timestamp matched identically before and after restarting both Flask and PostgreSQL.
- **Rebuild from scratch:** Running `docker compose down -v`, `docker compose up -d`, `flask --app app db upgrade`, and `flask --app app seed` rebuilt all 5 tables, applied both migrations, seeded all 8 locations and 4 services, and allowed creating a new ticket cleanly.

## 11. Reflection
- **What was hardest this week:** Migrating all of BUSLANE's routes and templates from Week 3's in-memory dictionaries (`TICKETS`, `BUS_TYPE`, `LOCATIONS`) to SQLAlchemy 2.0 objects and relationships without breaking existing features. Doing it in phases (Create in Part 7, Read in Part 8 while setting aside the 5 POST write routes for Part 9, then Update/Delete and Manage Services in Part 9) kept each commit clean and easier to debug.
- **Hardest requirement to make testable:** Writing **NFR-02** (*"Two passengers can never get the same ticket number, even if they join at the same moment"*) and **FR-11** (*boarding and departure times per bus and route*) clearly enough so they mapped cleanly to concrete database constraints (`PRIMARY KEY` sequence and `UNIQUE (service_id, origin_id, destination_id)` + `CHECK (departure_time > boarding_time)`).
- **Known security & privacy improvements after Week 4:**
  - **Mobile-number lookup privacy:** Currently `/my-tickets` lets anyone view a passenger's tickets, route, and status by entering a mobile number alone without authentication. This introduces data-privacy, stalking, and location-exposure risks. After Week 4, I plan to replace phone-only lookup with a safer mechanism (such as private ticket lookup codes/tokens, signed sessions, or passenger authentication).
  - **Open staff routes:** `/staff` and `/staff/services` are currently open without login; this is tracked in the `Protect staff routes (Week 11)` GitHub issue.
- **One report Christian Gomes (staff persona) would want in Week 5:** *"How many passengers boarded, left the queue, or were marked no-show — per bus service, per day — and what percentage of seats were filled."*

## 12. Declaration
- Used an AI coding assistant (Antigravity) for step-by-step guidance, reviewing SQLAlchemy models and migrations against `schema.md`, debugging route/template transitions from Python lists to PostgreSQL, running `curl.exe` and `psql` validation checks, and formatting documentation. All requirements, ERD design, setting-specific decisions, testing, screenshots, and final reviews are my own.
