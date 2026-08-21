# System Architecture

## High-level view

The platform runs as **four Docker containers** orchestrated by Docker
Compose. The browser talks only to nginx; nginx proxies API calls to the
FastAPI container. The worker shares the backend image but runs the
scheduler loop instead of the web server.

```mermaid
flowchart TB
    subgraph host["Your machine (Docker Compose)"]
        browser["Browser<br/>(user)"]

        subgraph net["Docker network: notification-platform_default"]
            web["web container<br/>nginx :80<br/>static UI + /api reverse proxy"]
            api["api container<br/>FastAPI + Uvicorn :8000<br/>REST endpoints, schema + seed"]
            worker["worker container<br/>scheduler + dispatcher loop<br/>(same image as api)"]
            db[("db container<br/>PostgreSQL 16 :5432")]
            vol[("named volume: pgdata<br/>survives container recreation")]
        end

        providers["Providers (simulated in demo)<br/>SendGrid · Amazon SES · Twilio · MSG91 · FCM"]
    end

    browser -- "HTTP :8080" --> web
    web -- "/api/* → :8000" --> api
    api -- "SQL (queue, history, preferences)" --> db
    worker -- "poll due notifications / write results" --> db
    worker -- "send requests" --> providers
    db --- vol
```

Configuration flows in from the `.env` file (gitignored) through Docker
Compose `environment:` entries — credentials and provider choices never live
in the code or the images.

## Container responsibilities

| Container | Built from | Starts with | Responsibility |
|---|---|---|---|
| `web` | `frontend/Dockerfile` (nginx:1.27-alpine) | nginx with `nginx.conf` | Serve `index.html`/CSS/JS; reverse-proxy `/api/` to `api:8000` |
| `api` | `backend/Dockerfile` (python:3.12-slim) | `uvicorn app.main:app` | REST API; on startup: wait for db, create schema, seed demo user + preferences |
| `worker` | same image as `api` | `python -m app.worker` | Every 2 s: fetch PENDING notifications with `next_attempt_at <= now`, dispatch them |
| `db` | postgres:16-alpine | — | Single source of truth; named volume `pgdata` for persistence |

`api` and `worker` both depend on `db` (with a healthcheck); `web` depends
on `api`. The `api` port 8000 is published for Swagger docs; the UI itself
only needs port 8080 → `web`.

## Request lifecycle — sending a notification

```mermaid
sequenceDiagram
    participant U as User (browser)
    participant W as web (nginx)
    participant A as api (FastAPI)
    participant D as PostgreSQL
    participant K as worker (dispatcher)
    participant P as Providers

    U->>W: POST /api/notifications {type, recipient, schedule}
    W->>A: proxy /api → :8000
    A->>D: load user + channel preferences
    A->>A: filter channels by preferences,<br/>render subject/body from type template
    A->>D: INSERT notification (PENDING)<br/>+ one PENDING delivery row per channel
    A-->>U: 201 queued (id, scheduled_at, channels)

    Note over K,D: worker polls every 2 s
    K->>D: SELECT … WHERE status='PENDING'<br/>AND next_attempt_at <= now()
    K->>D: UPDATE status='PROCESSING'
    loop for each selected channel
        K->>P: channel.deliver(recipient, subject, body)<br/>providers in configured order
        P-->>K: DeliveryResult (success / failure + error)
        K->>D: UPDATE delivery (provider, attempts, status, error)
    end
    alt some channel failed and attempts remain
        K->>D: status stays PENDING,<br/>next_attempt_at = now + 10 s (retry)
    else finished
        K->>D: status = SENT / PARTIAL / FAILED, sent_at = now
    end
    U->>W: GET /api/notifications (auto-refresh)
    W->>A: proxy
    A->>D: SELECT history + delivery summary
    A-->>U: statuses, channels, providers, errors
```

## The three scheduling modes

| Mode | What the API stores | When the worker sends |
|---|---|---|
| Immediate (`now`) | `scheduled_at = now` | next poll (~2 s later) |
| After a delay | `scheduled_at = now + delay_seconds` | first poll after that moment |
| At date & time | `scheduled_at =` the given UTC instant | first poll after that moment |

The database is deliberately the queue: no in-memory timers, so pending and
scheduled notifications survive API or worker restarts.

## Backend layering

```mermaid
flowchart LR
    routes["api/routes.py<br/>(transport)"] --> services["services/<br/>NotificationService · PreferenceService · Dispatcher"]
    services --> repos["repositories.py<br/>(all SQL)"]
    services --> registries["registries.py<br/>channels · types · providers"]
    registries --> channels["channels/<br/>Strategy pattern"]
    channels --> providers["providers/<br/>vendor abstraction"]
    services --> domain["domain/models.py<br/>ORM entities"]
    repos --> domain
```

Each layer only talks to its direct neighbours, which is what makes the
"swap the database", "add a provider", "add a channel" changes local and
safe.
