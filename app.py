"""BUSLANE: Bus terminal queue management system.

Run it with:
    flask --app app run --debug
then open http://127.0.0.1:5000
"""
import os
import re
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_migrate import Migrate
from sqlalchemy import case, func
from sqlalchemy.exc import IntegrityError
from queries import (bus_utilization, call_next as call_next_ticket, waiting_list, queue_position, services_today, daily_summary, next_queue_number)
from api import api

from models import BoardingSchedule, Location, Passenger, Service, Ticket, db

load_dotenv()

app = Flask(__name__)
app.secret_key = "dev-only-change-me"  # Week 11 moves this into an environment variable
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SQLALCHEMY_ECHO"] = os.environ.get("SQLALCHEMY_ECHO") == "1"

db.init_app(app)
migrate = Migrate(app, db)
app.register_blueprint(api)
PH_TIME = timezone(timedelta(hours=8))  # Philippine time has no daylight saving


@app.template_filter("local")
def local_time(value):
    """Show a database time in Philippine time, e.g. Oct 26, 08:01 AM."""
    return value.astimezone(PH_TIME).strftime("%b %d, %I:%M %p") if value else ""

@app.cli.command("seed")
def seed():
    """Add the starting locations and services if they are not there yet."""
    starting_locations = ["Iligan", "CDO", "Laguindingan", "Initao",
                          "Zamboanga", "Butuan", "Davao", "Naawan"]
    for name in starting_locations:
        exists = db.session.scalar(db.select(Location).filter_by(name=name))
        if exists is None:
            db.session.add(Location(name=name))

    starting_services = [("Air Con", "Non-Stop", 45),
                         ("Air Con", "Regular Trip", 45),
                         ("Non-Aircon", "Regular Trip", 30),
                         ("Non-Aircon", "5 Stops", 30)]
    for bus_type, trips, capacity in starting_services:
        exists = db.session.scalar(
            db.select(Service).filter_by(bus_type=bus_type, trips=trips))
        if exists is None:
            db.session.add(Service(bus_type=bus_type, trips=trips, capacity=capacity))

    db.session.commit()
    print("Locations and services are ready.")

# Passenger
BUS_KINDS = ["Air Con", "Non-Aircon"]
STOP_TYPES = ["Non-Stop", "Regular Trip", "5 Stops"]
PASSENGER_TYPES = ["Regular", "Student", "Senior Citizen", "PWD"]
PRIORITY_TYPES = {"Senior Citizen", "PWD"}  # boarded first / seated at the front

# Staff Dashboard
STAFF_ACTIONS = {"call": "called", "board": "on-board", "no-show": "no-show"}


BOARDING_BUFFER_MIN = 10  
BUS_ARRIVALS = {} 

def form_options():
    locations = db.session.scalars(db.select(Location.name).order_by(Location.id)).all()
    services = active_services()
    bus_options = {}
    for s in services:
        bus_options.setdefault(s.bus_type, []).append(s.trips)
    return dict(locations=locations, bus_kinds=BUS_KINDS,
                stop_types=STOP_TYPES, passenger_types=PASSENGER_TYPES,
                bus_options=bus_options)

def now_label():
    return datetime.now().strftime("%I:%M %p").lstrip("0")

def all_services():
    return db.session.scalars(db.select(Service).order_by(Service.id)).all()

def active_services():
    stmt = db.select(Service).filter_by(is_active=True).order_by(Service.id)
    return db.session.scalars(stmt).all()

def all_locations():
    return db.session.scalars(db.select(Location.name).order_by(Location.id)).all()

def schedule_for(t):
    """Find the boarding schedule matching a ticket's service and route, if any."""
    return db.session.scalar(
        db.select(BoardingSchedule).filter_by(
            service_id=t.service_id,
            origin_id=t.origin_id,
            destination_id=t.destination_id,
        )
    )


def boarding_time_label(service_id):
    arrival = BUS_ARRIVALS.get(service_id)
    if not arrival:
        return None
    when = datetime.strptime(arrival, "%H:%M") + timedelta(minutes=BOARDING_BUFFER_MIN)
    return when.strftime("%I:%M %p").lstrip("0")


def est_boarding(t):
    if t.status == "called":
        return "Now"
    if t.status != "waiting":
        return "—"
    sched = schedule_for(t)
    if sched and sched.boarding_time:
        return local_time(sched.boarding_time)
    return boarding_time_label(t.service_id) or "To be announced"


def default_service(requested_id):
    if requested_id:
        service = db.session.get(Service, requested_id)
        if service:
            return service
    waiting_service_id = db.session.scalar(
        db.select(Ticket.service_id).where(Ticket.status == "waiting").order_by(Ticket.id).limit(1)
    )
    if waiting_service_id:
        return db.session.get(Service, waiting_service_id)
    return db.session.scalar(db.select(Service).order_by(Service.id).limit(1))


def dashboard_args(src):
    args = {}
    for key in ("origin", "destination", "q"):
        value = src.get(key, "").strip()
        if value:
            args[key] = value
    view = src.get("view", "")
    if view in ("waiting", "boarded"):
        args["view"] = view
    service = default_service(src.get("service_id", type=int))
    if service:
        args["service_id"] = service.id
    return args, service


def trip_tickets_stmt(args):
    stmt = db.select(Ticket).where(Ticket.service_id == args["service_id"])
    if args.get("origin"):
        loc = db.session.scalar(db.select(Location).filter_by(name=args["origin"]))
        stmt = stmt.where(Ticket.origin_id == (loc.id if loc else -1))
    if args.get("destination"):
        loc = db.session.scalar(db.select(Location).filter_by(name=args["destination"]))
        stmt = stmt.where(Ticket.destination_id == (loc.id if loc else -1))
    return stmt

def prefill_trip():
    ids = my_ticket_ids()
    if not ids:
        return {}
    last = db.session.get(Ticket, ids[-1])
    if last is None:
        return {}
    return {
        "phone": last.passenger.phone,
        "origin": last.origin.name,
        "destination": last.destination.name,
        "bus_type": last.service.bus_type,
        "trips": last.service.trips,
    }


def prefill_duplicate(ticket_id):
    # Only allow duplicating a finished ticket created on this device.
    if ticket_id not in my_ticket_ids():
        return {}
    t = db.session.get(Ticket, ticket_id)
    if t is None or t.status in ("waiting", "called"):
        return {}
    return {
        "name": t.passenger.name,
        "phone": t.passenger.phone,
        "origin": t.origin.name,
        "destination": t.destination.name,
        "bus_type": t.service.bus_type,
        "trips": t.service.trips,
        "passenger_type": t.passenger_type,
    }

def my_ticket_ids():
    return [i for i in session.get("ticket_ids", []) if isinstance(i, int)]

@app.route("/")
def index():
    services = active_services()
    board_rows = []
    total_waiting = 0
    for s in services:
        waiting_cnt = db.session.scalar(
            db.select(func.count()).select_from(Ticket)
            .where(Ticket.service_id == s.id, Ticket.status == "waiting")
        ) or 0
        boarded_cnt = db.session.scalar(
            db.select(func.count()).select_from(Ticket)
            .where(Ticket.service_id == s.id, Ticket.status == "on-board")
        ) or 0
        total_waiting += waiting_cnt
        seats_left = max(s.capacity - boarded_cnt, 0)
        fill_dots = min(5, round(5 * boarded_cnt / s.capacity)) if s.capacity else 0
        board_rows.append({
            "service": s,
            "waiting": waiting_cnt,
            "boarded": boarded_cnt,
            "seats_left": seats_left,
            "fill_dots": fill_dots,
        })
    return render_template(
        "index.html",
        board_rows=board_rows,
        total_waiting=total_waiting,
        service_count=len(services),
    )

#Ticket
@app.template_filter("ordinal")
def ordinal(n):
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"

@app.get("/queue/<int:ticket_id>")
def ticket(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    position, in_line = queue_position(t.id)
    return render_template(
        "ticket.html",
        ticket=t,
        service=t.service,
        position=position,
        in_line=in_line,
        est=est_boarding(t),
        schedule=schedule_for(t),
    )

@app.get("/queue/<int:ticket_id>/status.json")
def ticket_status(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    position, in_line = queue_position(t.id)
    return {
        "status": t.status,
        "position": position,
        "in_line": in_line,
        "updated": local_time(t.updated_at),
        "notified": local_time(t.notified_at),
        "est": est_boarding(t),
    }

@app.post("/queue/<int:ticket_id>/leave")
def leave_queue(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    if t.status != "waiting":
        flash("This ticket can no longer leave the queue.", "warning")
        return redirect(url_for("ticket", ticket_id=ticket_id))
    t.status = "left"  # soft delete: the row stays for reports
    t.updated_at = func.now()
    db.session.commit()
    flash(f"You left the queue. Ticket #{t.queue_number} is cancelled.", "info")
    return redirect(url_for("index"))

#My ticket (passenger will beable to see the ticket they have created)
@app.get("/my-tickets")
def my_tickets():
    ids = my_ticket_ids()
    rows = []
    if ids:
        open_first = case((Ticket.status.in_(["waiting", "called"]), 0), else_=1)
        tickets = db.session.scalars(
            db.select(Ticket)
            .where(Ticket.id.in_(ids))
            .order_by(open_first, Ticket.id.desc())
        ).all()
        for t in tickets:
            position, in_line = queue_position(t.id)
            rows.append({
                "ticket": t,
                "service": t.service,
                "position": position,
                "in_line": in_line,
                "est": est_boarding(t),
            })
    finished = [r["ticket"] for r in rows if r["ticket"].status not in ("waiting", "called")]
    return render_template("my_tickets.html", rows=rows, finished=finished)

@app.post("/my-tickets/clear")
def my_tickets_clear():
    session.pop("ticket_ids", None)
    session.pop("phone", None)
    flash("Cleared saved tickets from this device.", "info")
    return redirect(url_for("my_tickets"))


# Queue (passenger will be able to see who is ahead of them)
@app.get("/queue")
def queue_board():
    service = default_service(request.args.get("service_id", type=int))
    origin = request.args.get("origin", "")
    destination = request.args.get("destination", "")

    on_bus = db.session.scalars(
        db.select(Ticket).where(Ticket.service_id == service.id)
    ).all()
    route = [
        t for t in on_bus
        if (not origin or t.origin.name == origin)
        and (not destination or t.destination.name == destination)
    ]

    shown_boarded = sum(1 for t in route if t.status == "on-board")
    shown_waiting = sum(1 for t in route if t.status == "waiting")
    shown_seats_left = max(service.capacity - shown_boarded, 0)

    boarded = sum(1 for t in on_bus if t.status == "on-board")
    prio_order = case((Ticket.passenger_type.in_(PRIORITY_TYPES), 0), else_=1)
    called = db.session.scalars(
        db.select(Ticket)
        .where(Ticket.service_id == service.id, Ticket.status == "called")
        .order_by(Ticket.created_at, Ticket.id)
    ).all()
    line = db.session.scalars(
        db.select(Ticket)
        .where(Ticket.service_id == service.id, Ticket.status == "waiting")
        .order_by(prio_order, Ticket.created_at, Ticket.id)
    ).all()

    seats_left = max(service.capacity - boarded, 0)
    open_seats = max(seats_left - len(called), 0)
    mine_ids = set(my_ticket_ids())

    def is_mine(t):
        return t.id in mine_ids

    rows = [
        {"ticket": t, "called": True, "position": None, "past_cutoff": False,
         "cutoff_before": False, "mine": is_mine(t)}
        for t in called
    ]
    for i, t in enumerate(line):
        rows.append({
            "ticket": t, "called": False, "position": i + 1,
            "past_cutoff": i >= open_seats, "cutoff_before": i == open_seats,
            "mine": is_mine(t),
        })

    mine = [r for r in rows if r["mine"]]
    rows = [
        r for r in rows
        if (not origin or r["ticket"].origin.name == origin)
        and (not destination or r["ticket"].destination.name == destination)
    ]

    seen_cutoff = False
    for r in rows:
        r["cutoff_before"] = r["past_cutoff"] and not seen_cutoff
        if r["past_cutoff"]:
            seen_cutoff = True

    return render_template(
        "queue.html",
        service=service,
        services=all_services(),
        rows=rows,
        mine=mine,
        boarded=shown_boarded,
        seats_left=shown_seats_left,
        open_seats=open_seats,
        waiting=shown_waiting,
        updated=now_label(),
        locations=all_locations(),
        origin=origin,
        destination=destination,
    )

#join Form
@app.get("/join")
def join_form():
    dup_id = request.args.get("duplicate", type=int)
    if dup_id:
        form = prefill_duplicate(dup_id)
    elif request.args.get("prefill") == "trip":
        form = prefill_trip()
    else:
        form = {}  # Clicking "Join Queue" always opens a blank form
    return render_template("join.html", form=form, **form_options())

@app.post("/join")
def join():
    form = request.form
    name = form.get("name", "").strip()
    phone = re.sub(r"[\s-]", "", form.get("phone", ""))
    origin_name = form.get("origin", "")
    destination_name = form.get("destination", "")
    bus_type = form.get("bus_type", "")
    trips = form.get("trips", "")
    passenger_type = form.get("passenger_type", "")

    origin = db.session.scalar(db.select(Location).filter_by(name=origin_name))
    destination = db.session.scalar(db.select(Location).filter_by(name=destination_name))
    service = db.session.scalar(db.select(Service).filter_by(bus_type=bus_type, trips=trips))

    errors = {}
    if not name or len(name) > 120:
        errors["name"] = "Enter your name (up to 120 characters)."
    if not re.fullmatch(r"09\d{9}", phone):
        errors["phone"] = "Enter an 11-digit mobile number starting with 09."
    if origin is None:
        errors["origin"] = "Choose where you are leaving from."
    if destination is None:
        errors["destination"] = "Choose your destination."
    elif destination_name == origin_name:
        errors["destination"] = "Destination must be different from the starting point."
    if bus_type not in BUS_KINDS:
        errors["bus_type"] = "Choose a bus."
    if trips not in STOP_TYPES:
        errors["trips"] = "Choose the stops."
    if passenger_type not in PASSENGER_TYPES:
        errors["passenger_type"] = "Choose a passenger type."

    if (service is None or not service.is_active) and "bus_type" not in errors and "trips" not in errors:
        errors["trips"] = "That bus is not available with those stops."

    if errors:
        flash("Please fix the highlighted fields.", "danger")
        return render_template("join.html", form=form, errors=errors, **form_options()), 400

    passenger = db.session.scalar(db.select(Passenger).filter_by(phone=phone))
    if passenger is None:
        passenger = Passenger(name=name, phone=phone)
    qnum = next_queue_number(service.id, origin.id, destination.id)
    ticket = Ticket(queue_number=qnum, passenger=passenger, service=service,
                    origin=origin, destination=destination, passenger_type=passenger_type)
    db.session.add(ticket)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Something went wrong saving your ticket. You may already have an open ticket for this trip.", "danger")
        return render_template("join.html", form=form, errors={}, **form_options()), 409

    ids = my_ticket_ids()
    if ticket.id not in ids:
        ids.append(ticket.id)
    session["ticket_ids"] = ids
    session.permanent = True
    flash(f"You joined the queue. Your ticket is #{ticket.queue_number}.", "success")
    return redirect(url_for("ticket", ticket_id=ticket.id))

#Staff Dashboard
@app.get("/staff")
def staff_dashboard():
    args, service = dashboard_args(request.args)
    view = args.get("view", "queue")
    q = args.get("q", "").strip()

    shown = waiting_list(
        service_id=service.id if service else None,
        origin=args.get("origin"),
        destination=args.get("destination"),
        view=view,
        q=q,
    )

    all_trip = db.session.scalars(trip_tickets_stmt(args)).all()

    def link(name):
        a = {k: v for k, v in args.items() if k != "view"}
        if name != "queue":
            a["view"] = name
        return url_for("staff_dashboard", **a)

    boarded = sum(1 for t in all_trip if t.status == "on-board")
    waiting = sum(1 for t in all_trip if t.status == "waiting")
    bus_status = "BOARDING" if any(t.status in ("called", "on-board") for t in all_trip) else "WAITING"

    return render_template(
        "staff.html",
        args=args,
        service=service,
        services=all_services(),
        locations=all_locations(),
        queue=shown,
        view=view,
        links={"queue": link("queue"), "waiting": link("waiting"), "boarded": link("boarded")},
        boarded=boarded,
        seats_left=max(service.capacity - boarded, 0),
        waiting=waiting,
        bus_status=bus_status,
        updated=now_label(),
        arrival=BUS_ARRIVALS.get(service.id, ""),
        boarding_at=boarding_time_label(service.id),
        buffer=BOARDING_BUFFER_MIN,
    )

@app.post("/staff/call-next")
def staff_call_next():
    args, service = dashboard_args(request.form)
    t = call_next_ticket(
        service.id,
        origin=args.get("origin"),
        destination=args.get("destination"),
    ) if service else None
    if t is None:
        flash("No one is waiting for that bus.", "warning")
    else:
        flash(f"Ticket #{t.queue_number} called.", "info")
    return redirect(url_for("staff_dashboard", **args))

@app.post("/staff/notify-all")
def staff_notify_all():
    args, _ = dashboard_args(request.form)
    waiting = db.session.scalars(
        trip_tickets_stmt(args).where(Ticket.status == "waiting")
    ).all()
    for t in waiting:
        t.notified_at = func.now()
        t.updated_at = func.now()
    if waiting:
        db.session.commit()
        flash(f"Notified {len(waiting)} waiting passenger(s).", "info")
    else:
        flash("No one is waiting.", "warning")
    return redirect(url_for("staff_dashboard", **args))

@app.post("/staff/arrival")
def staff_set_arrival():
    args, service = dashboard_args(request.form)
    value = request.form.get("arrival", "").strip()
    if not value:
        BUS_ARRIVALS.pop(service.id, None)
        flash("Bus arrival time cleared.", "info")
    else:
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError:
            flash("Enter a valid time.", "danger")
            return redirect(url_for("staff_dashboard", **args))
        BUS_ARRIVALS[service.id] = value
        flash(f"Passengers now see boarding at about {boarding_time_label(service.id)}.", "info")
    return redirect(url_for("staff_dashboard", **args))

@app.post("/staff/tickets/<int:ticket_id>/<action>")
def staff_action(ticket_id, action):
    new_status = STAFF_ACTIONS.get(action)
    if new_status is None:
        abort(404)
    t = db.get_or_404(Ticket, ticket_id)
    t.status = new_status
    if new_status == "called":
        t.called_at = func.now()
    t.updated_at = func.now()
    db.session.commit()
    flash(f"Ticket #{t.queue_number} marked {new_status}.", "info")
    args, _ = dashboard_args(request.form)
    return redirect(url_for("staff_dashboard", **args))

@app.post("/staff/tickets/<int:ticket_id>/delete")
def delete_ticket(ticket_id):
    t = db.get_or_404(Ticket, ticket_id)
    db.session.delete(t)  # hard delete: the row is gone for good
    db.session.commit()
    flash(f"Ticket #{t.queue_number} was deleted.", "warning")
    args, _ = dashboard_args(request.form)
    return redirect(url_for("staff_dashboard", **args))

@app.get("/staff/reports")
def staff_reports():
    return render_template(
        "reports.html",
        days=daily_summary(),
        services=services_today(),
        utilization=bus_utilization(),
    )

# Manage Services & Boarding Schedules
@app.get("/staff/services")
def services_list():
    schedules = db.session.scalars(
        db.select(BoardingSchedule).order_by(BoardingSchedule.boarding_time)
    ).all()
    locations = db.session.scalars(db.select(Location).order_by(Location.id)).all()
    return render_template(
        "services.html",
        services=all_services(),
        schedules=schedules,
        locations=locations,
        bus_kinds=BUS_KINDS,
        stop_types=STOP_TYPES,
    )


@app.post("/staff/services")
def service_create():
    bus_type = request.form.get("bus_type", "").strip()
    trips = request.form.get("trips", "").strip()
    capacity = request.form.get("capacity", type=int)
    if bus_type not in BUS_KINDS or trips not in STOP_TYPES or not capacity or capacity <= 0:
        flash("Choose a valid bus type, stops, and seat capacity greater than 0.", "danger")
        return redirect(url_for("services_list"))
    db.session.add(Service(bus_type=bus_type, trips=trips, capacity=capacity))
    try:
        db.session.commit()
        flash(f"Service “{bus_type} | {trips}” added.", "success")
    except IntegrityError:
        db.session.rollback()
        flash(f"A service for “{bus_type} | {trips}” already exists.", "danger")
    return redirect(url_for("services_list"))


@app.post("/staff/services/<int:service_id>/edit")
def service_edit(service_id):
    s = db.get_or_404(Service, service_id)
    bus_type = request.form.get("bus_type", "").strip()
    trips = request.form.get("trips", "").strip()
    capacity = request.form.get("capacity", type=int)
    if bus_type not in BUS_KINDS or trips not in STOP_TYPES or not capacity or capacity <= 0:
        flash("Choose a valid bus type, stops, and seat capacity greater than 0.", "danger")
        return redirect(url_for("services_list"))
    s.bus_type = bus_type
    s.trips = trips
    s.capacity = capacity
    s.is_active = request.form.get("is_active") == "on"
    try:
        db.session.commit()
        flash(f"Service “{s.bus_type} | {s.trips}” updated.", "success")
    except IntegrityError:
        db.session.rollback()
        flash(f"A service for “{bus_type} | {trips}” already exists.", "danger")
    return redirect(url_for("services_list"))


@app.post("/staff/services/<int:service_id>/delete")
def service_delete(service_id):
    s = db.get_or_404(Service, service_id)
    if s.tickets or s.schedules:
        flash(f"“{s.bus_type} | {s.trips}” has tickets or schedules, so it cannot be deleted. Turn it off instead.", "danger")
        return redirect(url_for("services_list"))
    db.session.delete(s)
    db.session.commit()
    flash(f"Service “{s.bus_type} | {s.trips}” deleted.", "warning")
    return redirect(url_for("services_list"))


@app.post("/staff/schedules")
def schedule_save():
    service_id = request.form.get("service_id", type=int)
    origin_id = request.form.get("origin_id", type=int)
    destination_id = request.form.get("destination_id", type=int)
    boarding_raw = request.form.get("boarding_time", "").strip()
    departure_raw = request.form.get("departure_time", "").strip()

    if not service_id or not origin_id or not destination_id or origin_id == destination_id or not boarding_raw:
        flash("Choose a bus, two different locations, and a boarding time.", "danger")
        return redirect(url_for("services_list"))

    try:
        boarding_dt = datetime.fromisoformat(boarding_raw).replace(tzinfo=PH_TIME)
        departure_dt = datetime.fromisoformat(departure_raw).replace(tzinfo=PH_TIME) if departure_raw else None
    except ValueError:
        flash("Enter valid date and time values.", "danger")
        return redirect(url_for("services_list"))

    if departure_dt and departure_dt <= boarding_dt:
        flash("Departure time must be after boarding time.", "danger")
        return redirect(url_for("services_list"))

    sched = db.session.scalar(
        db.select(BoardingSchedule).filter_by(
            service_id=service_id, origin_id=origin_id, destination_id=destination_id
        )
    )
    if sched is None:
        sched = BoardingSchedule(
            service_id=service_id,
            origin_id=origin_id,
            destination_id=destination_id,
            boarding_time=boarding_dt,
            departure_time=departure_dt,
        )
        db.session.add(sched)
    else:
        sched.boarding_time = boarding_dt
        sched.departure_time = departure_dt

    try:
        db.session.commit()
        flash("Boarding schedule saved.", "success")
    except IntegrityError:
        db.session.rollback()
        flash("Could not save boarding schedule.", "danger")
    return redirect(url_for("services_list"))

if __name__ == "__main__":
    # Lets you also start the app with: python app.py
    app.run(debug=True)