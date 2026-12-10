# BUSLANE Persistence & Rebuild Test

## 11a. Restart test (NFR-01)
1. Created 5+ tickets across at least two bus services, with at least one `called`, one `on-board`, and one `left`.
2. Captured the staff dashboard and `SELECT id, status, service_id, created_at FROM tickets ORDER BY id;` before restarting.

![Staff dashboard before restart](screenshots/before-restart-dashboard.png)
![Tickets query before restart](screenshots/before-restart-psql.png)

3. Stopped Flask (`Ctrl+C`), ran `docker compose down`, and confirmed `docker compose ps` showed no running containers.
4. Ran `docker compose up -d`, waited until `buslane-db` was `healthy`, and restarted Flask.
5. Re-opened the staff dashboard and ran the same SQL query — every ticket ID, status, service, and timestamp matched exactly.

![Staff dashboard after restart](screenshots/after-restart-dashboard.png)
![Tickets query after restart](screenshots/after-restart-psql.png)

**Result:** **NFR-01 passed** — no ticket was lost when Flask and Docker restarted.

## 11b. Rebuild from scratch
Ran:
```powershell
docker compose down -v
docker compose up -d
flask --app app db upgrade
flask --app app seed
```
Both migrations (`initial tables` and `add services.is_active`) applied cleanly, `seed` added all 8 locations and 4 bus services, `/join` displayed all active services, and joining created a new ticket in PostgreSQL without errors.