"""CCC181 Week 2: a "Hello, Flask" starter app.

Run it with:
    flask --app app run --debug
then open http://127.0.0.1:5000
"""
import os
import re
from datetime import datetime, timedelta

from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_migrate import Migrate
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from models import BoardingSchedule, Location, Passenger, Service, Ticket, db

load_dotenv()

app = Flask(__name__)
app.secret_key = "dev-only-change-me"  # Week 11 moves this into an environment variable
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ["DATABASE_URL"]
app.config["SQLALCHEMY_ECHO"] = os.environ.get("SQLALCHEMY_ECHO") == "1"

db.init_app(app)
migrate = Migrate(app, db)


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
LOCATIONS = ["Iligan", "CDO", "Laguindingan", "Initao", "Zamboanga", "Butuan", "Davao", "Naawan"]
BUS_KINDS = ["Air Con", "Non-Aircon"]
STOP_TYPES = ["Non-Stop", "Regular Trip", "5 Stops"]
PASSENGER_TYPES = ["Regular", "Student", "Senior Citizen", "PWD"]
PRIORITY_TYPES = {"Senior Citizen", "PWD"}  # boarded first / seated at the front

# Which bus + stops combinations actually exist.
BUS_TYPE = [
    {"id": 1, "bus_type": "Air Con", "trips": "Non-Stop", "capacity": 45},
    {"id": 2, "bus_type": "Air Con", "trips": "Regular Trip", "capacity": 45},
    {"id": 3, "bus_type": "Non-Aircon", "trips": "Regular Trip", "capacity": 30},
    {"id": 4, "bus_type": "Non-Aircon", "trips": "5 Stops", "capacity": 30},
]

# Staff Dashboard
STAFF_ACTIONS = {"call": "called", "board": "on-board", "no-show": "no-show"}

# Status: waiting, called, on-board, in route, arrived, left, no-show
TICKETS = [
    {"number": 1, "name": "Denice Agoncillo", "service_id": 1, "departure_time": "04:00 AM",
     "origin": "CDO", "destination": "Iligan",
     "passenger_type": "Student", "priority": False, "status": "arrived"},
    {"number": 2, "name": "Mark Johnson", "service_id": 1, "departure_time": "04:00 AM",
     "origin": "CDO", "destination": "Iligan",
     "passenger_type": "PWD", "priority": True, "status": "arrived"},
    {"number": 3, "name": "John Doe", "service_id": 2, "departure_time": "09:00 AM",
     "origin": "CDO", "destination": "Iligan",
     "passenger_type": "Regular", "priority": False, "status": "on-board"},
    {"number": 4, "name": "Jane Smith", "service_id": 3, "departure_time": "10:00 AM",
     "origin": "CDO", "destination": "Iligan",
     "passenger_type": "Senior Citizen", "priority": True, "status": "waiting"},
]

BOARDING_BUFFER_MIN = 10  
BUS_ARRIVALS = {} 

def form_options():
    bus_options = {}
    for s in BUS_TYPE:
        bus_options.setdefault(s["bus_type"], []).append(s["trips"])
    return dict(locations=LOCATIONS, bus_kinds=BUS_KINDS,
                stop_types=STOP_TYPES, passenger_types=PASSENGER_TYPES,
                bus_options=bus_options)

def now_label():
    return datetime.now().strftime("%I:%M %p").lstrip("0")

def dashboard_args(src):
    args = {}
    for key in ("origin", "destination", "q"):
        value = src.get(key, "").strip()
        if value:
            args[key] = value
    view = src.get("view", "")
    if view in ("waiting", "boarded"):
        args["view"] = view
    requested = src.get("service_id", type=int)
    service = next((s for s in BUS_TYPE if s["id"] == requested), None)
    if service is None: 
        service = next((s for s in BUS_TYPE
                        if any(t["status"] == "waiting" and t["service_id"] == s["id"]
                               for t in TICKETS)), BUS_TYPE[0])
    args["service_id"] = service["id"]
    return args, service

def trip_tickets(args):
    return [t for t in TICKETS
            if t["service_id"] == args["service_id"]
            and (not args.get("origin") or t["origin"] == args["origin"])
            and (not args.get("destination") or t["destination"] == args["destination"])]

def sort_key(t):
    return (t["status"] != "called", not t["priority"], t["number"])

def waiting_line(service_id):
    line = [x for x in TICKETS
            if x["service_id"] == service_id and x["status"] == "waiting"]
    line.sort(key=lambda x: (not x["priority"], x["number"]))
    return line

def ahead_of(t):
    if t["status"] != "waiting":
        return None
    return waiting_line(t["service_id"]).index(t)

def boarding_time_label(service_id):
    arrival = BUS_ARRIVALS.get(service_id)
    if not arrival:
        return None
    when = datetime.strptime(arrival, "%H:%M") + timedelta(minutes=BOARDING_BUFFER_MIN)
    return when.strftime("%I:%M %p").lstrip("0")

def est_boarding(t):
    if t["status"] == "called":
        return "Now"
    if t["status"] != "waiting":
        return "—"
    return boarding_time_label(t["service_id"]) or "To be announced"

def prefill_for(phone, another=False):
    mine = [t for t in TICKETS if t.get("phone") == phone]
    if not mine:
        return {"phone": phone} if phone else {}
    first, last = mine[0], mine[-1]
    service = next(s for s in BUS_TYPE if s["id"] == last["service_id"])
    form = {"phone": phone,
            "origin": last["origin"], "destination": last["destination"],
            "bus_type": service["bus_type"], "trips": service["trips"]}
    if not another: 
        form["name"] = first["name"]
        form["passenger_type"] = first["passenger_type"]
    return form

@app.route("/")
def index():
    return render_template("index.html")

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
    t = next((t for t in TICKETS if t["number"] == ticket_id), None)
    if t is None:
        abort(404)
    ahead = position = 0
    if t["status"] == "waiting":
        ahead = waiting_line(t["service_id"]).index(t)
        position = ahead + 1
    service = next(s for s in BUS_TYPE if s["id"] == t["service_id"])
    return render_template("ticket.html", ticket=t, service=service,
                           ahead=ahead, position=position, est=est_boarding(t))

@app.get("/queue/<int:ticket_id>/status.json")
def ticket_status(ticket_id):
    t = next((t for t in TICKETS if t["number"] == ticket_id), None)
    if t is None:
        abort(404)
    ahead = 0
    if t["status"] == "waiting":
        ahead = waiting_line(t["service_id"]).index(t)
    return {"status": t["status"], "ahead": ahead,
            "updated": t.get("updated"), "notified": t.get("notified"), 
            "est": est_boarding(t)}

@app.post("/queue/<int:ticket_id>/leave")
def leave_queue(ticket_id):
    t = next((t for t in TICKETS if t["number"] == ticket_id), None)
    if t is None:
        abort(404)
    if t["status"] != "waiting":
        flash("This ticket can no longer leave the queue.", "warning")
        return redirect(url_for("ticket", ticket_id=ticket_id))
    t["status"] = "left"
    t["updated"] = now_label()
    flash(f"You left the queue. Ticket #{ticket_id} is cancelled.", "info")
    return redirect(url_for("index"))

#See tickets and queue
@app.get("/my-tickets")
def my_tickets():
    submitted = "phone" in request.args
    if submitted:
        phone = re.sub(r"[\s-]", "", request.args.get("phone", ""))
    else:
        phone = session.get("phone", "")

    error = None
    rows = []
    if submitted and not re.fullmatch(r"09\d{9}", phone):
        error = "Enter an 11-digit mobile number starting with 09."
    elif phone:
        session["phone"] = phone
        for t in TICKETS:
            if t.get("phone") == phone:
                service = next(s for s in BUS_TYPE if s["id"] == t["service_id"])
                rows.append({"ticket": t, "service": service, "ahead": ahead_of(t), "est": est_boarding(t)})
        rows.sort(key=lambda r: (r["ticket"]["status"] not in ("waiting", "called"),
                                 r["ticket"]["number"]))
    return render_template("my_tickets.html", phone=phone, error=error, rows=rows,
                           searched=bool(phone) and error is None)

@app.post("/my-tickets/clear")
def my_tickets_clear():
    session.pop("phone", None)
    return redirect(url_for("my_tickets"))

@app.get("/queue")
def queue_board():
    requested = request.args.get("service_id", type=int)
    service = next((s for s in BUS_TYPE if s["id"] == requested), None)
    if service is None: 
        service = next((s for s in BUS_TYPE
                        if any(t["status"] == "waiting" and t["service_id"] == s["id"]
                               for t in TICKETS)), BUS_TYPE[0])
        
    origin = request.args.get("origin", "")
    destination = request.args.get("destination", "")
    on_bus = [t for t in TICKETS if t["service_id"] == service["id"]]
    route = [t for t in on_bus
             if (not origin or t["origin"] == origin)
             and (not destination or t["destination"] == destination)]
    shown_boarded = sum(1 for t in route if t["status"] == "on-board")
    shown_waiting = sum(1 for t in route if t["status"] == "waiting")
    shown_seats_left = max(service["capacity"] - shown_boarded, 0)
    boarded = sum(1 for t in on_bus if t["status"] == "on-board")
    called = sorted((t for t in on_bus if t["status"] == "called"),
                    key=lambda t: t["number"])
    line = waiting_line(service["id"])

    seats_left = max(service["capacity"] - boarded, 0)
    open_seats = max(seats_left - len(called), 0)  
    phone = session.get("phone")
    def is_mine(t):
        return bool(phone) and t.get("phone") == phone

    rows = [{"ticket": t, "called": True, "position": None, "past_cutoff": False,
             "cutoff_before": False, "mine": is_mine(t)} for t in called]
    for i, t in enumerate(line):
        rows.append({"ticket": t, "called": False, "position": i + 1,
                     "past_cutoff": i >= open_seats, "cutoff_before": i == open_seats,
                     "mine": is_mine(t)})

    mine = [r for r in rows if r["mine"]] 

    rows = [r for r in rows
            if (not origin or r["ticket"]["origin"] == origin)
            and (not destination or r["ticket"]["destination"] == destination)]

    seen_cutoff = False
    for r in rows:
        r["cutoff_before"] = r["past_cutoff"] and not seen_cutoff
        if r["past_cutoff"]:
            seen_cutoff = True

    return render_template("queue.html", service=service, services=BUS_TYPE, rows=rows,
                           mine=mine, boarded=shown_boarded, seats_left=shown_seats_left,
                           open_seats=open_seats, waiting=shown_waiting, updated=now_label(),
                           locations=LOCATIONS, origin=origin, destination=destination)

#join Form
@app.get("/join")
def join_form():
    phone = request.args.get("phone") or session.get("phone", "")
    another = request.args.get("another") == "1"
    return render_template("join.html", form=prefill_for(phone, another), **form_options())

@app.post("/join")
def join():
    form = request.form
    name = form.get("name", "").strip()
    phone = re.sub(r"[\s-]", "", form.get("phone", ""))
    origin = form.get("origin", "")
    destination = form.get("destination", "")
    bus_type = form.get("bus_type", "")
    trips = form.get("trips", "")
    passenger_type = form.get("passenger_type", "")

    errors = {}
    if not name:
        errors["name"] = "Enter your name."
    if not re.fullmatch(r"09\d{9}", phone):
        errors["phone"] = "Enter an 11-digit mobile number starting with 09."
    if origin not in LOCATIONS:
        errors["origin"] = "Choose where you are leaving from."
    if destination not in LOCATIONS:
        errors["destination"] = "Choose your destination."
    elif destination == origin:
        errors["destination"] = "Destination must be different from the starting point."
    if bus_type not in BUS_KINDS:
        errors["bus_type"] = "Choose a bus."
    if trips not in STOP_TYPES:
        errors["trips"] = "Choose the stops."
    if passenger_type not in PASSENGER_TYPES:
        errors["passenger_type"] = "Choose a passenger type."

    service = next((s for s in BUS_TYPE
                    if s["bus_type"] == bus_type and s["trips"] == trips), None)
    if service is None and "bus_type" not in errors and "trips" not in errors:
        errors["trips"] = "That bus is not available with those stops."

    if errors:
        flash("Please fix the highlighted fields.", "danger")
        return render_template("join.html", form=form, errors=errors, **form_options()), 400

    number = TICKETS[-1]["number"] + 1 if TICKETS else 1
    TICKETS.append({"number": number, "name": name, "phone": phone,
                    "service_id": service["id"], "origin": origin,
                    "destination": destination, "passenger_type": passenger_type,
                    "priority": passenger_type in PRIORITY_TYPES,
                    "status": "waiting",
                    "updated": now_label()})   
    session["phone"] = phone
    flash(f"You joined the queue. Your ticket is #{number}.", "success")
    return redirect(url_for("ticket", ticket_id=number))

#Staff Dashboard
@app.get("/staff")
def staff_dashboard():
    args, service = dashboard_args(request.args)
    view = args.get("view", "queue")
    trip = trip_tickets(args)
    q = args.get("q", "").lower()

    def matches(t):
        return not q or q in t["name"].lower() or q == str(t["number"])

    if view == "boarded":
        shown = [t for t in trip if t["status"] == "on-board" and matches(t)]
        shown.sort(key=lambda t: t["number"])
    else:
        wanted = ("waiting",) if view == "waiting" else ("waiting", "called")
        shown = [t for t in trip if t["status"] in wanted and matches(t)]
        shown.sort(key=sort_key)

    def link(name):
        a = {k: v for k, v in args.items() if k != "view"}
        if name != "queue":
            a["view"] = name
        return url_for("staff_dashboard", **a)

    boarded = sum(1 for t in trip if t["status"] == "on-board")
    waiting = sum(1 for t in trip if t["status"] == "waiting")
    bus_status = "BOARDING" if any(t["status"] in ("called", "on-board") for t in trip) else "WAITING"
    return render_template("staff.html", args=args, service=service, services=BUS_TYPE,
                           locations=LOCATIONS, queue=shown, view=view,
                           links={"queue": link("queue"), "waiting": link("waiting"),
                                  "boarded": link("boarded")},
                           boarded=boarded, seats_left=max(service["capacity"] - boarded, 0),
                           waiting=waiting, bus_status=bus_status, updated=now_label(), arrival=BUS_ARRIVALS.get(service["id"], ""),
                           boarding_at=boarding_time_label(service["id"]), buffer=BOARDING_BUFFER_MIN,)


@app.post("/staff/call-next")
def staff_call_next():
    args, _ = dashboard_args(request.form)
    waiting = [t for t in trip_tickets(args) if t["status"] == "waiting"]
    waiting.sort(key=sort_key)
    if waiting:
        t = waiting[0]
        t["status"] = "called"
        t["updated"] = now_label()
        flash(f"Ticket #{t['number']} called.", "info")
    else:
        flash("No one is waiting.", "warning")
    return redirect(url_for("staff_dashboard", **args))

@app.post("/staff/notify-all")
def staff_notify_all():
    args, _ = dashboard_args(request.form)
    waiting = [t for t in trip_tickets(args) if t["status"] == "waiting"]
    for t in waiting:
        t["notified"] = now_label()
    if waiting:
        flash(f"Notified {len(waiting)} waiting passenger(s).", "info")
    else:
        flash("No one is waiting.", "warning")
    return redirect(url_for("staff_dashboard", **args))

@app.post("/staff/arrival")
def staff_set_arrival():
    args, service = dashboard_args(request.form)
    value = request.form.get("arrival", "").strip()
    if not value:
        BUS_ARRIVALS.pop(service["id"], None)
        flash("Bus arrival time cleared.", "info")
    else:
        try:
            datetime.strptime(value, "%H:%M")
        except ValueError:
            flash("Enter a valid time.", "danger")
            return redirect(url_for("staff_dashboard", **args))
        BUS_ARRIVALS[service["id"]] = value
        flash(f"Passengers now see boarding at about {boarding_time_label(service['id'])}.", "info")
    return redirect(url_for("staff_dashboard", **args))

@app.post("/staff/tickets/<int:ticket_id>/<action>")
def staff_action(ticket_id, action):
    new_status = STAFF_ACTIONS.get(action)
    t = next((t for t in TICKETS if t["number"] == ticket_id), None)
    if t is None or new_status is None:
        abort(404)
    t["status"] = new_status
    t["updated"] = now_label()
    flash(f"Ticket #{ticket_id} marked {new_status}.", "info")
    args, _ = dashboard_args(request.form)
    return redirect(url_for("staff_dashboard", **args))


if __name__ == "__main__":
    # Lets you also start the app with: python app.py
    app.run(debug=True)