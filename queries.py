"""SQL queries for BUSLANE, written with text() and named parameters."""
from sqlalchemy import text

from models import Ticket, db

WAITING_LIST = text("""
    SELECT t.id,
           p.name  AS person,
           s.bus_type || ' | ' || s.trips AS service,
           o.name  AS origin,
           d.name  AS destination,
           t.passenger_type,
           (t.passenger_type IN ('Senior Citizen', 'PWD')) AS is_priority,
           t.status,
           t.created_at,
           t.notified_at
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
                   PARTITION BY service_id
                   ORDER BY CASE WHEN passenger_type IN ('Senior Citizen', 'PWD') THEN 0 ELSE 1 END,
                            created_at,
                            id
               ) AS position,
               COUNT(*) OVER (PARTITION BY service_id) AS in_line
        FROM tickets
        WHERE status = 'waiting'
    )
    SELECT position, in_line FROM line WHERE id = :ticket_id
""")


def queue_position(ticket_id):
    """Return (position, in_line) for a waiting ticket, or (None, None) if it is not waiting."""
    row = db.session.execute(POSITION, {"ticket_id": ticket_id}).first()
    return (row.position, row.in_line) if row else (None, None)