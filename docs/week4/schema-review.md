# Schema self-review

## 1. Coverage (question 1)
> **Works well:** Every requirement with *Stores data? = Yes* now points to a table or column, and the top tasks of both personas have their data. Oberin's ticket and position come from `tickets`, and Christian's Boarded and No-Show buttons change `tickets.status`.
> **Problem:** FR-06 (set the bus status) had no column, and Christian's persona rule 3 needs it. The ticket page also shows a departure time, which no requirement mentioned.
> **Change:** I added `boarding_schedules.bus_status` (arriving, boarding or en route), because the status belongs to a bus and route, not to one passenger. I kept FR-06 as *Later* because the staff screen does not set it yet, but the data now has a place. `departure_time` is covered by FR-11, which now says staff set the boarding and departure time.

## 2. Bad data (question 4)
> **Works well:** Each mistake a persona could make is stopped by a rule in the database. A wrong phone format is rejected by the phone CHECK, picking the same From and To by the destination CHECK, choosing a bus that does not exist by the `services` foreign key and UNIQUE pair, and an unknown status by the status CHECK.
> **Problem:** A double tap on Get Ticket, or a second tap after a slow connection (Oberin's persona has weak signal), could create two waiting tickets for the same passenger and trip. Only the browser prevents it, not the database.
> **Change:** I added a partial unique index on `tickets (passenger_id, service_id, origin_id, destination_id) WHERE status IN ('waiting','called')`. A passenger can have only one open ticket per trip, but can book again after the ticket is boarded, left or no-show.

## 3. Facts, not results (question 3)
> **Works well:** The schema stores *when* a ticket was created and computes everything else. Place in line, priority, seats left and the Boarded and Waiting counts are all computed, so a join or a leave never forces me to rewrite other rows.
> **Problem:** None found. The nearest case is `priority`, which I considered storing because the app used to have it as a column.
> **Change:** I kept it computed from `passenger_type`, because storing both would keep the same fact twice.

## 4. Types (question 6)
> **Works well:** Every moment in time is a `timestamptz`, and `capacity` is an integer. `phone` is `varchar(11)` and not a number, because phone numbers start with 0 and are never added up.
> **Problem:** None found.
> **Change:** Kept as designed.

## 5. Deletes (question 5)
> **Works well:** Every foreign key uses RESTRICT, so deleting a bus, place or passenger cannot erase old tickets that staff need for boarding and no-show history. A bus is switched off with `is_active = false` instead of being deleted.
> **Problem:** One passenger with the same phone but a different name would share one `passengers` row. A new name would either overwrite the old one on old tickets or be ignored (question 2, one fact in one place).
> **Change:** Kept `phone` UNIQUE, so My tickets can find all of one person's tickets. In Part 7, when someone joins with an existing phone, I will reuse the passenger row and not create a duplicate. I note this as a known limit, since the app has no login.