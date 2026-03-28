# RideSharingServices

`RideSharingServices` is a Django web application for coordinating ride requests between riders, sharers, and drivers. Users can create ride requests, join shareable rides, register as drivers with vehicle details, accept matching rides, and manage ride history through a browser-based interface.

## Features

- User sign up, login, logout, and account settings
- Rider ride request creation with departure, destination, time, and vehicle preferences
- Shared ride search and join flow for riders who want to share an existing trip
- Driver registration with vehicle type, capacity, and special vehicle details
- Driver ride search and acceptance for compatible open rides
- Ride lifecycle management with `OPEN`, `CONFIRMED`, `CLOSED`, and `CANCELLED` states
- Ride history view for owners, sharers, and drivers
- Email notifications when a ride is confirmed or when sharers are removed after an owner update

## Tech Stack

- Python 3
- Django
- PostgreSQL
- Nginx
- Docker Compose

## Project Structure

```text
.
|-- README.md
`-- docker-deploy/
    |-- docker-compose.yml
    |-- nginx/
    |   `-- config/
    |       `-- web-app.conf
    `-- web-app/
        |-- Dockerfile
        |-- manage.py
        |-- initserver.sh
        |-- runserver.sh
        |-- RideSharingService/
        |-- accounts/
        `-- templates/
```

## Running the Project

The repository is configured to run through Docker Compose.

### Prerequisites

- Docker Desktop or another Docker environment with Compose support

### Start the application

1. Clone the repository.
2. Open a terminal in the repository root.
3. Move into the deployment directory:

```bash
cd docker-deploy
```

4. Build and start all services:

```bash
docker compose up --build
```

5. Open the application in your browser:

```text
http://localhost:8000/
```

## Services

The Docker stack starts four services:

- `db`: PostgreSQL 14 database
- `web-init`: runs Django migrations before the app starts
- `web`: runs the Django development server on port `8000` inside the Docker network
- `nginx`: reverse proxies traffic from host port `8000` to the Django app

PostgreSQL is exposed on host port `5433`.

## Typical User Flows

### Riders

1. Create an account and sign in.
2. Open the rider home page.
3. Create a ride request with destination, departure, arrival time, and ride preferences.
4. Optionally allow ride sharing so other users can join the trip.
5. Track, update, or cancel rides from the history page.

### Sharers

1. Search for open shareable rides.
2. Filter by departure, destination, arrival window, and passenger count.
3. Join a compatible ride if seats are available.
4. Review or cancel the shared request from ride history while the ride is still open.

### Drivers

1. Enable driver status in account settings.
2. Add vehicle information including plate number, type, and capacity.
3. Search for open rides that match the vehicle profile.
4. Accept a ride to confirm it.
5. Mark the ride complete from ride history after the trip finishes.

## Data Model Overview

The main domain objects are:

- `UserAccount`: stores user profile, login identity, and driver status
- `Vehicle`: stores driver vehicle details and passenger capacity
- `Ride`: stores ride request information such as route, timing, owner, and status
- `RideParticipant`: links users to rides as owners, sharers, or drivers

## Development Notes

- The Django app currently uses PostgreSQL connection settings that are aligned with the Docker Compose service names.
- Nginx listens on port `8000` and proxies requests to the Django app container.
- The current settings are development-oriented, including `DEBUG = True` and broad host allowances.

## Running Tests

There is at least one Django test module in the repository. After the stack is running, tests can be executed from the `web` container:

```bash
docker compose exec web python manage.py test
```

## Troubleshooting

- If the app does not come up immediately, wait for the database health check and migration container to finish.
- If port `8000` is already in use, stop the conflicting process or remap the published port in `docker-compose.yml`.
- If database startup fails, remove the old Docker volume and recreate the stack if you do not need the existing local data.

## Notes

- This project is currently set up primarily for containerized local development.
- Some configuration values are stored directly in Django settings; for a production deployment, they should be moved to environment variables or a secrets manager.
