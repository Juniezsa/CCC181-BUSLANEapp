# BUSLANE requirements

**Setting:** Bus terminal queue during peak travel seasons (school breaks, long weekends)
**People who wait:** Passengers such as Oberin Dallas, a student going home ([docs/week3/personas.md](week3/personas.md))
**People who serve:** Ticket conductors such as Christian Gomes ([docs/week3/personas.md](week3/personas.md))

**Problem statement:** A passenger going home during a school break needs a way to get a place in the bus line before leaving their boarding house because they otherwise stand for hours at a crowded terminal and worry about being cut in line.

## Functional requirements

| ID | Requirement | Priority | Stores data? | Status |
| --- | --- | --- | --- | --- |
| FR-01 | A passenger can join the queue for a bus by entering their name, phone, trip, bus and stops, and get a ticket number. | Must | **Yes** | Built (Week 3) |
| FR-02 | A passenger can see their ticket number, status, and how many people are ahead of them. | Must | **Yes** | Built (Week 3) |
| FR-03 | A staff member can mark a waiting or called passenger as Boarded with one tap. | Must | **Yes** | Built (Week 3) |
| FR-04 ★ | A staff member can notify all waiting passengers of a bus that boarding is starting soon, and the passenger sees the announcement on their ticket. | Must | **Yes** | Built (Week 3) |
| FR-05 | A staff member can call the next waiting passenger. | Must | **Yes** | Built (Week 3) |
| FR-06 ★ | A staff member can set the bus status (arriving, boarding, en route). | Should | **Yes** | Built (Week 6) |
| FR-07 ★ | A senior citizen or person with a disability can join the priority lane and is boarded first. | Must | **Yes** | Built (Week 3) |
| FR-08 | A staff member can see how many passengers have boarded and how many seats are left on a bus. | Must | **Yes** | Built (Week 3) |
| FR-09 | A passenger can leave the queue before being called. | Must | **Yes** | Built (Week 3) |
| FR-10 | A passenger can only choose Bus and Stops combinations that exist. | Must | **Yes** | Built (Week 3) |
| FR-11 ★ | A staff member can set the boarding time and departure time for a bus and route, and the passenger sees it on their ticket. | Should | **Yes** | Built (Week 4) |
| FR-12 | A staff member can add, rename and switch off a bus service. | Should | **Yes** | Built (Week 4) |
| FR-13 | A staff member can filter the queue by origin and destination. | Should | No | Built (Week 3) |
| FR-14 | A staff member can mark a passenger as No-Show. | Must | **Yes** | Built (Week 3) |
| FR-15 | A passenger can see the queue list of all tickets for a bus and their place in line. | Must | **Yes** | Built (Week 3) |
| FR-16 | A passenger can see all the tickets they have created. | Must | **Yes** | Built (Week 4) |
| FR-17 | A staff member can filter the dashboard by From, To, bus type, stops and Boarded or Waiting. | Should | No | Built (Week 3) |
| FR-18 ★ | A staff member can view a Reports page showing daily ticket summaries, today's activity per bus service (including buses with zero tickets), and seat utilization per bus per day. | Should | **Yes** | Built (Week 6) |
| FR-19 | External clients (such as a Flutter app) can list services, locations, schedules, and tickets, and join, update, call-next, or delete tickets via a JSON REST API at `/api/v1`. | Must | **Yes** | Built (Week 6) |

## Non-functional requirements

| ID | Requirement | Category | Priority |
| --- | --- | --- | --- |
| NFR-01 | No ticket is lost when the server or the database restarts. | Reliability | Must |
| NFR-02 | Two passengers can never get the same ticket number, even if they join at the same moment. | Data integrity | Must |
| NFR-03 | The ticket page loads in under 2 seconds on mobile data. | Performance | Should |
| NFR-04 | Every screen scores 90 or higher in the Lighthouse accessibility check. | Accessibility | Must |
| NFR-05 | No password or secret key is stored in the repository. | Security | Must |

## MVP

**MVP:** FR-01, FR-02, FR-03, FR-04, FR-05, FR-07, FR-08, FR-09, FR-10, FR-14 and NFR-01, NFR-02, NFR-04, NFR-05. This is the smallest version where a passenger can join a line from home and a conductor can call and board passengers without losing any ticket.

**Out of scope:**
- Real SMS or phone notifications, because the app shows announcements in the page instead.
- Online payment or seat selection, because the problem is the waiting line, not ticket sales.

## Feedback from a real person

| Who (role only, no full name) | What they said | What I changed |
| --- | --- | --- |
| Student Commuter | "Everything is okay and is to their preferences" top 3 FR: 07, 09, 13 | I have not changed anything, since everything is up to the standard of the person within my persona |