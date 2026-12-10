# BUSLANE Validation (Three Layers)

## Browser layer
- `templates/join.html`: `required` on all NOT NULL fields, `maxlength="120"` on name, `type="tel"`, `maxlength="11"`, and `pattern="09[0-9]{9}"` on phone.
- `templates/my_tickets.html`: `required`, `maxlength="11"`, and `pattern="09[0-9]{9}"` on phone.
- `templates/services.html`: `required` on bus type, stops, capacity (`min="1"`), and boarding time.

## Flask & Database tests

| Rule | Layer | How I tested it | What happened |
| --- | --- | --- | --- |
| Name and phone must be valid | Flask | `curl.exe -i -X POST /join` with `name=` and `phone=12345` | `HTTP/1.1 400 BAD REQUEST`, ticket count stayed 5 |
| Name max 120 chars & distinct route | Flask | `curl.exe -i -X POST /join` with 200-char `name` and `origin=CDO&destination=CDO` | `HTTP/1.1 400 BAD REQUEST`, ticket count stayed 5 |
| Inactive service cannot be joined | Flask | `curl.exe -i -X POST /join` for switched-off service `Air Con \| 5 Stops` | `HTTP/1.1 400 BAD REQUEST`, ticket count stayed 5 |
| Service must exist (FOREIGN KEY) | Database | `INSERT INTO tickets (passenger_id, service_id, origin_id, destination_id, passenger_type) VALUES (1, 999, 1, 2, 'Regular');` | `ERROR: insert or update on table "tickets" violates foreign key constraint "tickets_service_id_fkey"` |
| Status must be allowed (CHECK) | Database | `UPDATE tickets SET status = 'lost' WHERE id = 1;` | `ERROR: new row for relation "tickets" violates check constraint "ck_tickets_status"` |
| Phone must match 09XXXXXXXXX (CHECK) | Database | `INSERT INTO passengers (name, phone) VALUES ('Bad Phone', '12345');` | `ERROR: new row for relation "passengers" violates check constraint "ck_passengers_phone"` |
| Capacity must be > 0 (CHECK) | Database | `INSERT INTO services (bus_type, trips, capacity) VALUES ('Air Con', '5 Stops', 0);` | `ERROR: new row for relation "services" violates check constraint "ck_services_capacity"` |
| Origin and destination must differ (CHECK) | Database | `INSERT INTO tickets (passenger_id, service_id, origin_id, destination_id, passenger_type) VALUES (1, 1, 1, 1, 'Regular');` | `ERROR: new row for relation "tickets" violates check constraint "ck_tickets_route"` |
| One passenger per phone (UNIQUE) | Database | `INSERT INTO passengers (name, phone) VALUES ('Copy', '09888888888');` | `ERROR: duplicate key value violates unique constraint "passengers_phone_key"` |
| Name is required (NOT NULL) | Database | `INSERT INTO passengers (name, phone) VALUES (NULL, '09170001111');` | `ERROR: null value in column "name" of relation "passengers" violates not-null constraint` |
| Cannot delete referenced service (ON DELETE RESTRICT) | Database | `DELETE FROM services WHERE id = 1;` | `ERROR: update or delete on table "services" violates foreign key constraint "boarding_schedules_service_id_fkey" on table "boarding_schedules"` |
| One open ticket per passenger per trip (Partial UNIQUE Index) | Database | `INSERT INTO tickets (passenger_id, service_id, origin_id, destination_id, passenger_type) VALUES (1, 1, 1, 2, 'Regular');` | `ERROR: duplicate key value violates unique constraint "uq_tickets_one_open_per_trip"` |

## Good insert with database defaults
Ran:
```sql
INSERT INTO tickets (passenger_id, service_id, origin_id, destination_id, passenger_type)
VALUES (1, 3, 1, 2, 'Regular')
RETURNING id, status, created_at, updated_at;
```
PostgreSQL automatically generated `id = 10`, set `status = 'waiting'`, and filled `created_at` and `updated_at` (`2026-12-10 14:31:56.227575+00`).

## SQL injection check
Ran `git grep -nE 'f["''][^"'']*(SELECT|INSERT|UPDATE|DELETE)' -- '*.py'` — printed nothing.