"""REST API blueprint (/api/v1) for BUSLANE."""
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from flask import Blueprint, current_app, request, url_for
from sqlalchemy import case, func
from werkzeug.exceptions import HTTPException

from models import (BoardingSchedule, Location, PRIORITY_TYPES, Passenger,
                    Service, Ticket, db)
from queries import call_next, queue_position, next_queue_number

api = Blueprint("api", __name__, url_prefix="/api/v1")

STATUSES = {"waiting", "called", "on-board", "in route", "arrived", "left", "no-show"}

PASSENGER_TYPES = {"Regular", "Student", "Senior Citizen", "PWD"}
BUS_STATUSES = {"arriving", "boarding", "en route"}
PH_TIME = timezone(timedelta(hours=8))

NEXT = {
    "waiting": {"called", "on-board", "no-show", "left"},
    "called": {"on-board", "no-show", "waiting", "left"},
    "on-board": {"in route"},
    "in route": {"arrived"},
}

def problem(status, title, errors=None):
    """Every API error has the same shape: {"title": ..., "status": ..., "errors": {...}}."""
    body = {"title": title, "status": status}
    if errors:
        body["errors"] = errors
    return body, status


@api.errorhandler(HTTPException)
def http_error(e):
    return problem(e.code, e.name)


@api.app_errorhandler(404)
@api.app_errorhandler(405)
def routing_error(e):
    # Return JSON only for /api/v1 paths; keep HTML error pages for the web app.
    if request.path.startswith(api.url_prefix):
        return problem(e.code, e.name)
    return e


@api.errorhandler(Exception)
def server_error(e):
    db.session.rollback()
    current_app.logger.exception(e)
    return problem(500, "Something went wrong.")


def location_json(loc):
    return {"id": loc.id, "name": loc.name}


def service_json(s):
    return {
        "id": s.id,
        "bus_type": s.bus_type,
        "trips": s.trips,
        "capacity": s.capacity,
        "is_active": s.is_active,
    }


def schedule_json(sc):
    return {
        "id": sc.id,
        "service_id": sc.service_id,
        "service": f"{sc.service.bus_type} | {sc.service.trips}",
        "origin_id": sc.origin_id,
        "origin": sc.origin.name,
        "destination_id": sc.destination_id,
        "destination": sc.destination.name,
        "boarding_time": sc.boarding_time.isoformat(),
        "departure_time": sc.departure_time.isoformat() if sc.departure_time else None,
        "bus_status": sc.bus_status,
        "created_at": sc.created_at.isoformat(),
    }


def ticket_json(t):
    position, in_line = queue_position(t.id)
    return {
        "id": t.id,
        "queue_number": t.queue_number,
        "status": t.status,
        "passenger_name": t.passenger.name,
        "passenger_type": t.passenger_type,
        "is_priority": t.is_priority,
        "service_id": t.service_id,
        "service": f"{t.service.bus_type} | {t.service.trips}",
        "origin_id": t.origin_id,
        "origin": t.origin.name,
        "destination_id": t.destination_id,
        "destination": t.destination.name,
        "position": position,
        "in_line": in_line,
        "created_at": t.created_at.isoformat(),
        "called_at": t.called_at.isoformat() if t.called_at else None,
        "notified_at": t.notified_at.isoformat() if t.notified_at else None,
        "updated_at": t.updated_at.isoformat(),
    }


@api.get("/services")
def list_services():
    stmt = db.select(Service).filter_by(is_active=True).order_by(Service.id)
    return [service_json(s) for s in db.session.scalars(stmt)]


@api.get("/locations")
def list_locations():
    stmt = db.select(Location).order_by(Location.id)
    return [location_json(loc) for loc in db.session.scalars(stmt)]


@api.get("/tickets")
def list_tickets():
    status = request.args.get("status", "waiting")
    if status not in STATUSES:
        return problem(400, f"Unknown status '{status}'.")
    limit = min(max(request.args.get("limit", 20, type=int), 1), 100)
    offset = max(request.args.get("offset", 0, type=int), 0)

    base = db.select(Ticket).filter_by(status=status)
    service_id = request.args.get("service_id", type=int)
    if service_id:
        base = base.filter_by(service_id=service_id)

    total = db.session.scalar(db.select(func.count()).select_from(base.subquery()))
    prio_order = case((Ticket.passenger_type.in_(PRIORITY_TYPES), 0), else_=1)
    items = db.session.scalars(
        base.order_by(prio_order, Ticket.created_at, Ticket.id).limit(limit).offset(offset)
    ).all()
    return {
        "items": [ticket_json(t) for t in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@api.get("/tickets/<int:ticket_id>")
def get_ticket(ticket_id):
    return ticket_json(db.get_or_404(Ticket, ticket_id))


@api.get("/boarding-schedules")
def list_schedules():
    stmt = db.select(BoardingSchedule)
    service_id = request.args.get("service_id", type=int)
    origin_id = request.args.get("origin_id", type=int)
    destination_id = request.args.get("destination_id", type=int)
    if service_id:
        stmt = stmt.filter_by(service_id=service_id)
    if origin_id:
        stmt = stmt.filter_by(origin_id=origin_id)
    if destination_id:
        stmt = stmt.filter_by(destination_id=destination_id)
    items = db.session.scalars(
        stmt.order_by(BoardingSchedule.boarding_time, BoardingSchedule.id)
    ).all()
    return {"items": [schedule_json(sc) for sc in items], "total": len(items)}

def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def validate_ticket(data):
    errors = {}
    name = data.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
        errors["name"] = "Required, up to 120 characters."

    raw_phone = data.get("phone")
    phone = re.sub(r"[\s-]", "", raw_phone) if isinstance(raw_phone, str) else ""
    if not re.fullmatch(r"09\d{9}", phone):
        errors["phone"] = "Enter an 11-digit mobile number starting with 09."

    sid = data.get("service_id")
    if not _is_int(sid):
        errors["service_id"] = "Required integer."
    else:
        s = db.session.get(Service, sid)
        if s is None or not s.is_active:
            errors["service_id"] = "No active service with that id."

    oid = data.get("origin_id")
    if not _is_int(oid) or db.session.get(Location, oid) is None:
        errors["origin_id"] = "Valid origin location id is required."

    did = data.get("destination_id")
    if not _is_int(did) or db.session.get(Location, did) is None:
        errors["destination_id"] = "Valid destination location id is required."
    elif "origin_id" not in errors and did == oid:
        errors["destination_id"] = "Destination must be different from origin."

    ptype = data.get("passenger_type", "Regular")
    if not isinstance(ptype, str) or ptype not in PASSENGER_TYPES:
        errors["passenger_type"] = f"Must be one of {sorted(PASSENGER_TYPES)}."

    return errors, phone, ptype


@api.post("/tickets")
def create_ticket():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")

    errors, phone, ptype = validate_ticket(data)
    if errors:
        return problem(422, "Invalid ticket.", errors)

    passenger = db.session.scalar(db.select(Passenger).filter_by(phone=phone))
    if passenger is None:
        passenger = Passenger(name=data["name"].strip(), phone=phone)

    qnum = next_queue_number(data["service_id"], data["origin_id"], data["destination_id"])
    t = Ticket(
        queue_number=qnum,
        passenger=passenger,
        service_id=data["service_id"],
        origin_id=data["origin_id"],
        destination_id=data["destination_id"],
        passenger_type=ptype,
    )
    db.session.add(t)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return problem(409, "Passenger already has an open ticket for this trip.")

    return ticket_json(t), 201, {"Location": url_for("api.get_ticket", ticket_id=t.id)}


@api.patch("/tickets/<int:ticket_id>")
def update_ticket(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")
    if "status" not in data:
        return problem(422, "Invalid change.", {"status": "Required."})

    new = data["status"]
    if new not in STATUSES:
        return problem(422, "Invalid change.", {"status": f"Must be one of {sorted(STATUSES)}."})
    if new not in NEXT.get(t.status, set()):
        return problem(409, f"Cannot go from {t.status} to {new}.")

    t.status = new
    if new == "called":
        t.called_at = func.now()
    t.updated_at = func.now()
    db.session.commit()
    return ticket_json(t)


@api.delete("/tickets/<int:ticket_id>")
def delete_ticket(ticket_id):
    db.session.delete(db.get_or_404(Ticket, ticket_id))
    db.session.commit()
    return "", 204


@api.post("/services/<int:service_id>/call-next")
def api_call_next(service_id):
    db.get_or_404(Service, service_id)
    t = call_next(service_id)
    if t is None:
        return problem(409, "No one is waiting for this service.")
    return ticket_json(t)


def _parse_iso(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        dt = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=PH_TIME)


@api.post("/boarding-schedules")
def save_schedule():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return problem(400, "Body must be a JSON object.")

    errors = {}
    sid = data.get("service_id")
    if not _is_int(sid) or db.session.get(Service, sid) is None:
        errors["service_id"] = "Valid service id is required."

    oid = data.get("origin_id")
    if not _is_int(oid) or db.session.get(Location, oid) is None:
        errors["origin_id"] = "Valid origin location id is required."

    did = data.get("destination_id")
    if not _is_int(did) or db.session.get(Location, did) is None:
        errors["destination_id"] = "Valid destination location id is required."
    elif "origin_id" not in errors and did == oid:
        errors["destination_id"] = "Destination must be different from origin."

    boarding_dt = _parse_iso(data.get("boarding_time"))
    if boarding_dt is None:
        errors["boarding_time"] = "Valid ISO 8601 datetime is required."

    departure_raw = data.get("departure_time")
    departure_dt = None
    if departure_raw is not None:
        departure_dt = _parse_iso(departure_raw)
        if departure_dt is None:
            errors["departure_time"] = "Must be a valid ISO 8601 datetime."
        elif boarding_dt and departure_dt <= boarding_dt:
            errors["departure_time"] = "Departure time must be after boarding time."

    bus_status = data.get("bus_status", "arriving")
    if not isinstance(bus_status, str) or bus_status not in BUS_STATUSES:
        errors["bus_status"] = f"Must be one of {sorted(BUS_STATUSES)}."

    if errors:
        return problem(422, "Invalid boarding schedule.", errors)

    sc = db.session.scalar(
        db.select(BoardingSchedule).filter_by(
            service_id=sid, origin_id=oid, destination_id=did
        )
    )
    if sc is None:
        sc = BoardingSchedule(
            service_id=sid,
            origin_id=oid,
            destination_id=did,
            boarding_time=boarding_dt,
            departure_time=departure_dt,
            bus_status=bus_status,
        )
        db.session.add(sc)
    else:
        sc.boarding_time = boarding_dt
        sc.departure_time = departure_dt
        sc.bus_status = bus_status

    db.session.commit()
    return schedule_json(sc), 201