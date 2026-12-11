# BUSLANE REST API (`/api/v1`)

All endpoints return JSON (`application/json`) and use `snake_case` keys and ISO 8601 timestamps with time zone.

## Error format

Every `4xx` and `5xx` response under `/api/v1` uses one consistent JSON shape:

```json
{
  "title": "Invalid ticket.",
  "status": 422,
  "errors": {
    "phone": "Enter an 11-digit mobile number starting with 09."
  }
}
```

## Endpoints overview

| Method and path | Purpose | Success | Errors | Requirement |
| --- | --- | --- | --- | --- |
| `GET /api/v1/services` | List active bus services | 200 | | FR-01, FR-10, FR-19 |
| `GET /api/v1/locations` | List terminal locations | 200 | | FR-01, FR-19 |
| `GET /api/v1/tickets` | List tickets, filtered and paged | 200 | 400 | FR-03, FR-17, FR-19 |
| `POST /api/v1/tickets` | Join the queue | 201 | 400, 409, 422 | FR-01, FR-07, FR-10, FR-19 |
| `GET /api/v1/tickets/{id}` | Get one ticket with queue position | 200 | 404 | FR-02, FR-11, FR-19 |
| `PATCH /api/v1/tickets/{id}` | Change ticket status | 200 | 400, 404, 409, 422 | FR-03, FR-09, FR-14, FR-19 |
| `DELETE /api/v1/tickets/{id}` | Remove a mistaken ticket | 204 | 404 | FR-12, FR-19 |
| `POST /api/v1/services/{id}/call-next` | Call the next waiting passenger safely | 200 | 404, 409 | FR-05, FR-07, FR-19 |
| `GET /api/v1/boarding-schedules` | List boarding schedules | 200 | 400 | FR-11 ★, FR-06 ★, FR-19 |
| `POST /api/v1/boarding-schedules` | Create or update a boarding schedule | 201 | 400, 422 | FR-11 ★, FR-06 ★, FR-19 |

---

### `GET /api/v1/services`
List all active bus services ordered by `id`.

**200 OK**
```json
[
  { "id": 1, "bus_type": "Air Con", "trips": "Non-Stop", "capacity": 45, "is_active": true },
  { "id": 2, "bus_type": "Air Con", "trips": "Regular Trip", "capacity": 45, "is_active": true },
  { "id": 3, "bus_type": "Non-Aircon", "trips": "Regular Trip", "capacity": 30, "is_active": true },
  { "id": 4, "bus_type": "Non-Aircon", "trips": "5 Stops", "capacity": 30, "is_active": true }
]
```

**405 Method Not Allowed** (`POST /api/v1/services`)
```json
{ "status": 405, "title": "Method Not Allowed" }
```

---

### `GET /api/v1/locations`
List all terminal locations ordered by `id`.

**200 OK**
```json
[
  { "id": 1, "name": "Iligan" },
  { "id": 2, "name": "CDO" },
  { "id": 3, "name": "Laguindingan" },
  { "id": 4, "name": "Initao" },
  { "id": 5, "name": "Zamboanga" },
  { "id": 6, "name": "Butuan" },
  { "id": 7, "name": "Davao" },
  { "id": 8, "name": "Naawan" }
]
```

**405 Method Not Allowed** (`DELETE /api/v1/locations`)
```json
{ "status": 405, "title": "Method Not Allowed" }
```

---

### `GET /api/v1/tickets`
List tickets filtered by status and service, paged in stable priority + creation order.

**Query parameters**
- `status` (optional, default `waiting`): one of `waiting`, `called`, `on-board`, `in route`, `arrived`, `left`, `no-show`
- `service_id` (optional integer): filter to one bus service
- `limit` (optional integer, `1`–`100`, default `20`)
- `offset` (optional integer, `>= 0`, default `0`)

**200 OK**
```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

**400 Bad Request** (`GET /api/v1/tickets?status=nope`)
```json
{ "status": 400, "title": "Unknown status 'nope'." }
```

---

### `POST /api/v1/tickets`
Join the queue and create a new ticket. Reuses an existing `Passenger` row by `phone` or creates one. Phone numbers are never returned in ticket responses.

**Body**
```json
{
  "name": "Oberin Dallas",
  "phone": "09171234567",
  "service_id": 1,
  "origin_id": 2,
  "destination_id": 1,
  "passenger_type": "Student"
}
```

**201 Created** · `Location: /api/v1/tickets/1`
```json
{
  "id": 1,
  "status": "waiting",
  "passenger_name": "Oberin Dallas",
  "passenger_type": "Student",
  "is_priority": false,
  "service_id": 1,
  "service": "Air Con | Non-Stop",
  "origin_id": 2,
  "origin": "CDO",
  "destination_id": 1,
  "destination": "Iligan",
  "position": 1,
  "in_line": 1,
  "created_at": "2026-12-10T23:22:40.355113+00:00",
  "called_at": null,
  "notified_at": null,
  "updated_at": "2026-12-10T23:22:40.355113+00:00"
}
```

**422 Unprocessable Entity** (invalid values)
```json
{
  "status": 422,
  "title": "Invalid ticket.",
  "errors": {
    "name": "Required, up to 120 characters.",
    "phone": "Enter an 11-digit mobile number starting with 09.",
    "service_id": "No active service with that id.",
    "destination_id": "Destination must be different from origin.",
    "passenger_type": "Must be one of ['PWD', 'Regular', 'Senior Citizen', 'Student']."
  }
}
```

**409 Conflict** (duplicate open ticket for the same passenger, bus, and route)
```json
{ "status": 409, "title": "Passenger already has an open ticket for this trip." }
```

---

### `GET /api/v1/tickets/{id}`
Retrieve a single ticket with its live window-function `position` and `in_line` count.

**200 OK**
```json
{
  "id": 1,
  "status": "waiting",
  "passenger_name": "Oberin Dallas",
  "passenger_type": "Student",
  "is_priority": false,
  "service_id": 1,
  "service": "Air Con | Non-Stop",
  "origin_id": 2,
  "origin": "CDO",
  "destination_id": 1,
  "destination": "Iligan",
  "position": 1,
  "in_line": 1,
  "created_at": "2026-12-10T23:22:40.355113+00:00",
  "called_at": null,
  "notified_at": null,
  "updated_at": "2026-12-10T23:22:40.355113+00:00"
}
```

**404 Not Found** (`GET /api/v1/tickets/99999`)
```json
{ "status": 404, "title": "Not Found" }
```

---

### `PATCH /api/v1/tickets/{id}`
Transition a ticket's status following BUSLANE's allowed state changes:
- `waiting` → `called`, `on-board`, `no-show`, `left`
- `called` → `on-board`, `no-show`, `waiting`, `left`
- `on-board` → `in route`
- `in route` → `arrived`

**Body**
```json
{ "status": "on-board" }
```

**200 OK**
```json
{
  "id": 1,
  "status": "on-board",
  "passenger_name": "Oberin Dallas",
  "passenger_type": "Student",
  "is_priority": false,
  "service_id": 1,
  "service": "Air Con | Non-Stop",
  "origin_id": 2,
  "origin": "CDO",
  "destination_id": 1,
  "destination": "Iligan",
  "position": null,
  "in_line": null,
  "created_at": "2026-12-10T23:22:40.355113+00:00",
  "called_at": "2026-12-10T23:22:40.475507+00:00",
  "notified_at": null,
  "updated_at": "2026-12-10T23:22:40.513238+00:00"
}
```

**409 Conflict** (`on-board` → `waiting`)
```json
{ "status": 409, "title": "Cannot go from on-board to waiting." }
```

**422 Unprocessable Entity** (unknown status)
```json
{
  "status": 422,
  "title": "Invalid change.",
  "errors": {
    "status": "Must be one of ['arrived', 'called', 'in route', 'left', 'no-show', 'on-board', 'waiting']."
  }
}
```

---

### `DELETE /api/v1/tickets/{id}`
Permanently delete a mistaken ticket.

**204 No Content**
*(empty response body)*

**404 Not Found** (ticket does not exist or was already deleted)
```json
{ "status": 404, "title": "Not Found" }
```

---

### `POST /api/v1/services/{id}/call-next`
Atomically call the next waiting passenger for a bus service (priority passengers first, then oldest) using `FOR UPDATE SKIP LOCKED`.

**200 OK**
```json
{
  "id": 1,
  "status": "called",
  "passenger_name": "Oberin Dallas",
  "passenger_type": "Student",
  "is_priority": false,
  "service_id": 1,
  "service": "Air Con | Non-Stop",
  "origin_id": 2,
  "origin": "CDO",
  "destination_id": 1,
  "destination": "Iligan",
  "position": null,
  "in_line": null,
  "created_at": "2026-12-10T23:22:40.355113+00:00",
  "called_at": "2026-12-10T23:22:40.475507+00:00",
  "notified_at": null,
  "updated_at": "2026-12-10T23:22:40.475507+00:00"
}
```

**409 Conflict** (no one is waiting for that service)
```json
{ "status": 409, "title": "No one is waiting for this service." }
```

---

### `GET /api/v1/boarding-schedules`
List boarding schedules for BUSLANE routes (setting-specific resource).

**Query parameters**
- `service_id`, `origin_id`, `destination_id` (all optional integers)

**200 OK**
```json
{
  "items": [
    {
      "id": 1,
      "service_id": 1,
      "service": "Air Con | Non-Stop",
      "origin_id": 2,
      "origin": "CDO",
      "destination_id": 1,
      "destination": "Iligan",
      "boarding_time": "2026-12-11T00:00:00+00:00",
      "departure_time": "2026-12-11T00:30:00+00:00",
      "bus_status": "boarding",
      "created_at": "2026-12-10T23:22:40.554928+00:00"
    }
  ],
  "total": 1
}
```

---

### `POST /api/v1/boarding-schedules`
Create or update a boarding schedule for a bus service and route (`FR-11 ★`, `FR-06 ★`).

**Body**
```json
{
  "service_id": 1,
  "origin_id": 2,
  "destination_id": 1,
  "boarding_time": "2026-12-11T08:00:00+08:00",
  "departure_time": "2026-12-11T08:30:00+08:00",
  "bus_status": "boarding"
}
```

**201 Created**
```json
{
  "id": 1,
  "service_id": 1,
  "service": "Air Con | Non-Stop",
  "origin_id": 2,
  "origin": "CDO",
  "destination_id": 1,
  "destination": "Iligan",
  "boarding_time": "2026-12-11T00:00:00+00:00",
  "departure_time": "2026-12-11T00:30:00+00:00",
  "bus_status": "boarding",
  "created_at": "2026-12-10T23:22:40.554928+00:00"
}
```

**422 Unprocessable Entity**
```json
{
  "status": 422,
  "title": "Invalid boarding schedule.",
  "errors": {
    "destination_id": "Destination must be different from origin.",
    "boarding_time": "Valid ISO 8601 datetime is required.",
    "bus_status": "Must be one of ['arriving', 'boarding', 'en route']."
  }
}
```
