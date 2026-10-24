"""CCC181 Week 2: a "Hello, Flask" starter app.

Run it with:
    flask --app app run --debug
then open http://127.0.0.1:5000
"""
import re 
from flask import Flask, abort, flash, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = "dev-only-change-me" 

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
    {"id": 3, "bus_type": "Non-Aircon", "trips": "5 Stops", "capacity": 30},
]

# Status: Waiting, On-Board, In Route, Arrived
TICKETS = [
    {"number": 1, "name": "Denice Agoncillo", "service_id": 1, "departure_time": "04:00 AM",
     "origin": "CDO", "destination": "Iligan",
     "passenger_type": "Student", "priority": False, "status": "Arrived"},
    {"number": 2, "name": "Mark Johnson", "service_id": 1, "departure_time": "04:00 AM",
     "origin": "CDO", "destination": "Iligan",
     "passenger_type": "PWD", "priority": True, "status": "Arrived"},
    {"number": 3, "name": "John Doe", "service_id": 2, "departure_time": "09:00 AM",
     "origin": "CDO", "destination": "Iligan",
     "passenger_type": "Regular", "priority": False, "status": "On-Board"},
    {"number": 4, "name": "Jane Smith", "service_id": 3, "departure_time": "10:00 AM",
     "origin": "CDO", "destination": "Iligan",
     "passenger_type": "Senior Citizen", "priority": True, "status": "Waiting"},
]

def form_options():
    """Lists the join form needs for its dropdowns."""
    return dict(locations = LOCATIONS, bus_kinds = BUS_KINDS,
                stop_types = STOP_TYPES, passenger_types = PASSENGER_TYPES)

@app.route("/")
def index():
    # render_template looks inside the templates/ folder and passes
    # keyword arguments to the template as variables.
    return render_template("index.html")


@app.route("/queue/<int:ticket_id>")
def ticket(ticket_id):
    # <int:ticket_id> only matches numbers, so /queue/abc returns 404.
    return render_template("ticket.html", ticket_id=ticket_id)


@app.route("/hello")
def hello():
    # The plain-string version from the Routes slide.
    return "Hello, CCC181!"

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
                    "status": "Waiting"})
    flash(f"You joined the queue. Your ticket is #{number}.", "success")
    return redirect(url_for("ticket", ticket_id=number))

@app.route("/my-tickets")
def my_tickets():
    return "My tickets coming soon"

@app.route("/queue")
def queue_board():
    return "Queue coming soon"

@app.route("/staff")
def staff_dashboard():
    return "Staff dashboard coming soon"

if __name__ == "__main__":
    # Lets you also start the app with: python app.py
    app.run(debug=True)