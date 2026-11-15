"""CCC181 Week 2: a "Hello, Flask" starter app.

Run it with:
    flask --app app run --debug
then open http://127.0.0.1:5000
"""
import re 
from flask import Flask, abort, flash, redirect, render_template, request, url_for
from datetime import datetime

app = Flask(__name__)
app.secret_key = "dev-only-change-me" 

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

def form_options():
    return dict(locations = LOCATIONS, bus_kinds = BUS_KINDS,
                stop_types = STOP_TYPES, passenger_types = PASSENGER_TYPES)

def now_label():
    return datetime.now().strftime("%I:%M %p").lstrip("0")

def dashboard_args(src):
    """Read the dashboard filters (from the URL or a form) and pick the bus."""
    args = {}
    for key in ("origin", "destination", "q"):
        value = src.get(key, "").strip()
        if value:
            args[key] = value
    requested = src.get("service_id", type=int)
    service = next((s for s in BUS_TYPE if s["id"] == requested), None)
    if service is None:  # default: first bus that has someone waiting
        service = next((s for s in BUS_TYPE
                        if any(t["status"] == "waiting" and t["service_id"] == s["id"]
                               for t in TICKETS)), BUS_TYPE[0])
    args["service_id"] = service["id"]
    return args, service

def trip_tickets(args):
    """All tickets on the selected bus and route."""
    return [t for t in TICKETS
            if t["service_id"] == args["service_id"]
            and (not args.get("origin") or t["origin"] == args["origin"])
            and (not args.get("destination") or t["destination"] == args["destination"])]

def sort_key(t):
    # called first, then priority passengers, then ticket order
    return (t["status"] != "called", not t["priority"], t["number"])

def waiting_line(service_id):
    """Waiting tickets for one bus, in boarding order (priority first)."""
    line = [x for x in TICKETS
            if x["service_id"] == service_id and x["status"] == "waiting"]
    line.sort(key=lambda x: (not x["priority"], x["number"]))
    return line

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
                           ahead=ahead, position=position)

@app.get("/queue/<int:ticket_id>/status.json")
def ticket_status(ticket_id):
    t = next((t for t in TICKETS if t["number"] == ticket_id), None)
    if t is None:
        abort(404)
    ahead = 0
    if t["status"] == "waiting":
        ahead = waiting_line(t["service_id"]).index(t)
    return {"status": t["status"], "ahead": ahead,
            "updated": t.get("updated"), "notified": t.get("notified")}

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
@app.route("/my-tickets")
def my_tickets():
    return "My tickets coming soon"

@app.route("/queue")
def queue_board():
    return "Queue coming soon"

#join Form
@app.get("/join")
def join_form():
    return render_template("join.html", form={}, **form_options())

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
    flash(f"You joined the queue. Your ticket is #{number}.", "success")
    return redirect(url_for("ticket", ticket_id=number))

#Staff Dashboard
@app.get("/staff")
def staff_dashboard():
    args, service = dashboard_args(request.args)
    trip = trip_tickets(args)
    q = args.get("q", "").lower()
    queue = [t for t in trip
             if t["status"] in ("waiting", "called")
             and (not q or q in t["name"].lower() or q == str(t["number"]))]
    queue.sort(key=sort_key)
    boarded = sum(1 for t in trip if t["status"] == "on-board")
    waiting = sum(1 for t in trip if t["status"] == "waiting")
    bus_status = "BOARDING" if any(t["status"] in ("called", "on-board") for t in trip) else "WAITING"
    return render_template("staff.html", args=args, service=service, services=BUS_TYPE,
                           locations=LOCATIONS, queue=queue, boarded=boarded,
                           seats_left=max(service["capacity"] - boarded, 0),
                           waiting=waiting, bus_status=bus_status, updated=now_label())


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