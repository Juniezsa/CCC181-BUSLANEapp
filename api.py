"""REST API blueprint (/api/v1) for BUSLANE."""
from flask import Blueprint, current_app, request, url_for
from sqlalchemy import case, func
from werkzeug.exceptions import HTTPException

from models import (BoardingSchedule, Location, PRIORITY_TYPES, Passenger,
                    Service, Ticket, db)
from queries import call_next, queue_position

api = Blueprint("api", __name__, url_prefix="/api/v1")

STATUSES = {"waiting", "called", "on-board", "in route", "arrived", "left", "no-show"}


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