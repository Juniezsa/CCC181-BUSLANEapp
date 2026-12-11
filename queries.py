"""SQL queries for BUSLANE, written with text() and named parameters."""
from sqlalchemy import text, case, func

from models import Ticket, db, PRIORITY_TYPES, Location, Service

WAITING_LIST = text("""
    SELECT t.id,
           t.queue_number,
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
           OR (CAST(:q_id AS integer) IS NOT NULL AND (t.queue_number = :q_id OR t.id = :q_id))
          )
    ORDER BY
        CASE WHEN :view = 'boarded' THEN 0 WHEN t.status = 'called' THEN 0 ELSE 1 END,
        CASE WHEN :view = 'boarded' THEN 0 WHEN t.passenger_type IN ('Senior Citizen', 'PWD') THEN 0 ELSE 1 END,
        t.created_at,
        t.id
""")


def waiting_list(service_id=None, origin=None, destination=None, view="queue", q=None):
    q_clean = (q or "").strip()
    params = {
        "service_id": service_id,
        "origin": origin or None,
        "destination": destination or None,
        "view": view if view in ("queue", "waiting", "boarded") else "queue",
        "q_like": f"%{q_clean}%" if q_clean else None,
        "q_id": int(q_clean) if q_clean.isdigit() else None,
    }
    return db.session.execute(WAITING_LIST, params).mappings().all()

POSITION = text("""
    WITH line AS (
        SELECT id,
               ROW_NUMBER() OVER (
                   PARTITION BY service_id, origin_id, destination_id
                   ORDER BY CASE WHEN passenger_type IN ('Senior Citizen', 'PWD') THEN 0 ELSE 1 END,
                            created_at,
                            id
               ) AS position,
               COUNT(*) OVER (PARTITION BY service_id, origin_id, destination_id) AS in_line
        FROM tickets
        WHERE status = 'waiting'
    )
    SELECT position, in_line FROM line WHERE id = :ticket_id
""")


def queue_position(ticket_id):
    """Return (position, in_line) for a waiting ticket, or (None, None) if it is not waiting."""
    row = db.session.execute(POSITION, {"ticket_id": ticket_id}).first()
    return (row.position, row.in_line) if row else (None, None)

DAILY_SUMMARY = text("""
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
    LIMIT 7
""")


def daily_summary():
    return db.session.execute(DAILY_SUMMARY).mappings().all()


SERVICES_TODAY = text("""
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
    ORDER BY tickets DESC, service
""")


def services_today():
    return db.session.execute(SERVICES_TODAY).mappings().all()


BUS_UTILIZATION = text("""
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
    LIMIT 14
""")


def bus_utilization():
    return db.session.execute(BUS_UTILIZATION).mappings().all()

def call_next(service_id, origin=None, destination=None):
    """Call the next waiting ticket for a service safely using FOR UPDATE SKIP LOCKED."""
    prio_order = case((Ticket.passenger_type.in_(PRIORITY_TYPES), 0), else_=1)
    stmt = (
        db.select(Ticket)
        .where(Ticket.service_id == service_id, Ticket.status == "waiting")
    )
    if origin:
        loc = db.session.scalar(db.select(Location).filter_by(name=origin))
        stmt = stmt.where(Ticket.origin_id == (loc.id if loc else -1))
    if destination:
        loc = db.session.scalar(db.select(Location).filter_by(name=destination))
        stmt = stmt.where(Ticket.destination_id == (loc.id if loc else -1))

    stmt = (
        stmt.order_by(prio_order, Ticket.created_at, Ticket.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    t = db.session.scalars(stmt).first()
    if t is None:
        return None
    t.status = "called"
    t.called_at = db.func.now()
    t.updated_at = db.func.now()
    db.session.commit()
    return t

def next_queue_number(service_id, origin_id, destination_id):
    """Return the next queue number for a specific bus service + origin + destination."""
    # Lock the service row briefly so two simultaneous joins don't pick the same number.
    db.session.execute(db.select(Service).where(Service.id == service_id).with_for_update())
    current_max = db.session.scalar(
        db.select(func.coalesce(func.max(Ticket.queue_number), 0)).where(
            Ticket.service_id == service_id,
            Ticket.origin_id == origin_id,
            Ticket.destination_id == destination_id,
        )
    )
    return current_max + 1