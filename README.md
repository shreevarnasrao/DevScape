# Configurable Multi-Channel Notification Platform

A Dockerised notification platform that sends **Email**, **SMS** and **Push**
notifications through **pluggable providers** (SendGrid, Amazon SES, Twilio,
MSG91, FCM), with per-user channel preferences, three scheduling modes
(immediate / after a delay / at a date-time), retries with provider fallback,
and a clean web UI.

Built to demonstrate good low-level design: object-oriented structure,
separation of responsibilities, meaningful abstractions and extensibility —
new channels, notification types and providers plug in with **one new class
and one registration line**, without touching existing code.

---

## Table of contents

1. [Project overview](#project-overview)
2. [Features implemented](#features-implemented)
3. [Tech stack](#tech-stack)
4. [Quick start (Docker)](#quick-start-docker)
5. [Using the application](#using-the-application)
6. [REST API reference](#rest-api-reference)
7. [Architecture](#architecture)
8. [Design decisions (the LLD story)](#design-decisions-the-lld-story)
9. [Extending the platform](#extending-the-platform)
10. [Plugging in real providers](#plugging-in-real-providers)
11. [Running the tests](#running-the-tests)
12. [Project structure](#project-structure)
13. [Assumptions](#assumptions)
14. [Troubleshooting](#troubleshooting)

---

## Project overview

The platform decouples *what* a notification is (its **type**: order
confirmation, password reset, …) from *how* it reaches a user (its
**channels**: email, SMS, push) and from *who* physically delivers it (the
**providers**: SendGrid, SES, Twilio, MSG91, FCM). A user configures which
channels they allow per notification type; the system merges those
preferences with the request, renders the message from the type's template,
and queues it. A background **worker** picks up due notifications, attempts
delivery per channel through the configured provider chain (primary +
fallbacks), records every attempt, and retries failures.

```
User → Web UI (nginx) → REST API (FastAPI) → PostgreSQL (queue + history)
                                                  ↑
                                    Worker (scheduler + dispatcher)
                                                  ↓
                            Channels → Providers (SendGrid/SES/Twilio/MSG91/FCM)
```

## Features implemented

| Requirement | Status |
|---|---|
| Email / SMS / Push channels, easy to extend | ✅ Strategy pattern + registry |
| 4 notification types, easy to extend | ✅ `NotificationType` hierarchy + registry |
| Per-user channel preferences per type | ✅ Preferences matrix in UI + enforced on send |
| Trigger by type + recipient | ✅ Send tab |
| Immediate / delay / date-time scheduling | ✅ All three modes |
| Notification status list + details | ✅ History tab with per-channel results |
| Success / failure messages | ✅ Toasts + status badges + error text |
| Multiple providers per channel | ✅ 5 providers, configurable order, automatic fallback |
| Failure handling: errors, logging, meaningful responses | ✅ Per-attempt error capture, retries, log file + console |
| Docker Compose, separate containers | ✅ 4 containers (web / api / worker / db) |
| DB persistence across container recreation | ✅ Named volume `pgdata` |
| Credentials outside code and images | ✅ `.env` file (gitignored), `.env.example` committed |

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Readable OOP; ideal to showcase design patterns |
| Web framework | FastAPI | Automatic docs, pydantic validation, async-ready |
| Database | PostgreSQL 16 | Robust, container-friendly |
| ORM | SQLAlchemy 2 | Clean repository pattern separation |
| Frontend | HTML/CSS/vanilla JS | Zero build step; served by nginx |
| Web server | nginx | Static files + reverse proxy for `/api` |
| Packaging | Docker Compose | One command runs everything |

## Quick start (Docker)

Prerequisites: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine + Compose v2).

```bash
git clone <your-repo-url>
cd notification-platform

# 1. Create your environment file (contains credentials — stays local)
cp .env.example .env

# 2. Build and start everything
docker compose up --build
```

Then open:

- **Application UI** → http://localhost:8080
- **API docs (Swagger)** → http://localhost:8000/docs

First boot takes a minute (image builds + pip install). On subsequent boots
the database keeps its data thanks to the `pgdata` volume — try
`docker compose down && docker compose up` and your notification history is
still there.

Useful commands:

```bash
docker compose ps                 # see the four containers
docker compose logs -f api worker # follow application logs
docker compose logs worker        # delivery attempts & failures
docker compose down               # stop (data survives)
docker compose down -v            # stop AND wipe the database volume
```

## Using the application

1. **Send tab** — choose a notification type (context JSON is pre-filled with
   sensible defaults), keep or edit the recipient contacts, pick *Immediately*,
   *After a delay* or *At date & time*, and send. A toast confirms the
   notification was queued and shows the scheduled time.
2. **Preferences tab** — a type × channel matrix of checkboxes; *Save* per
   row. Sending respects these: disabling SMS for promotional campaigns means
   the next promo send goes out on email/push only. If every channel is
   disabled for a type, sending that type returns a clear error.
3. **Notifications tab** — live history (auto-refresh every 3 s) with status
   badges: `PENDING` → `PROCESSING` → `SENT` / `PARTIAL` / `FAILED`.
   *Details* opens the full view: rendered subject/body, channels, schedule,
   and a per-channel delivery table (provider used, attempts, last error).

> To see the failure handling in action, keep `SIMULATED_FAILURE_RATE` at
> `0.2` in `.env` — roughly one in five provider attempts fails, so you will
> observe fallback to the second provider, retries, and `PARTIAL`/`FAILED`
> statuses with error messages. Set it to `0.0` for a always-success demo.

## REST API reference

Base URL: `http://localhost:8000` (or same-origin `/api` through nginx on
port 8080). Full interactive docs at `/docs`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Liveness probe |
| GET | `/api/notification-types` | Registered types (with default context/channels) |
| GET | `/api/channels` | Registered channels + available providers |
| GET | `/api/users` | Seeded demo users |
| GET | `/api/preferences/{user_id}` | Full preference matrix |
| PUT | `/api/preferences/{user_id}/{type_key}` | Replace enabled channels for a type |
| POST | `/api/notifications` | Create a notification (send now / schedule) |
| GET | `/api/notifications` | List history with delivery summary |
| GET | `/api/notifications/{id}` | Full detail incl. per-channel results |

Example — schedule a promo notification in 60 seconds:

```bash
curl -X POST http://localhost:8080/api/notifications \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "<from /api/users>",
    "notification_type": "promotional_campaign",
    "recipient": {"email": "alex@example.com", "phone": "+919876543210"},
    "schedule": {"mode": "delay", "delay_seconds": 60}
  }'
```

## Architecture

See [docs/architecture.md](docs/architecture.md) for the full system diagram
and request lifecycle. In short — four containers:

| Container | Image | Role |
|---|---|---|
| `web` | nginx:1.27-alpine | Static UI, reverse-proxies `/api` → api container |
| `api` | custom (python:3.12-slim) | FastAPI REST service; creates schema + seeds data |
| `worker` | same as api | Polling scheduler + dispatcher (delivery, retries) |
| `db` | postgres:16-alpine | State; named volume `pgdata` for persistence |

## Design decisions (the LLD story)

| Concern | Decision |
|---|---|
| How channels vary | **Strategy pattern** — `NotificationChannel` ABC with `EmailChannel`, `SmsChannel`, `PushChannel`; the sender code depends on the abstraction only |
| Common send flow | **Template Method** — `NotificationChannel.deliver()` implements "validate recipient → try providers in order → stop at first success → report error" once, for every channel |
| Provider vendors | `Provider` ABC; `SendGridProvider`, `AmazonSesProvider`, `TwilioProvider`, `Msg91Provider`, `FcmProvider` are interchangeable; order configured via env, automatic fallback |
| Adding features without editing code | **Registries** — `channel_registry`, `type_registry`, `provider_registry`; the Open/Closed Principle in practice |
| Data access | **Repository pattern** — services never write SQL; swapping the DB touches one file |
| Orchestration | **Service layer** — `NotificationService` (create/queue), `PreferenceService` (channel consent), `Dispatcher` (deliver/retry) |
| Scheduling | The database *is* the queue: notifications carry `scheduled_at`/`next_attempt_at`; the worker polls for due rows. No broker, trivially explainable, survives restarts |
| Separation of concerns overall | transport (`api/routes.py`) → services → domain + registries → repositories → DB; frontend is a static SPA talking REST |

UML diagrams: [class diagram](docs/uml/class-diagram.md) and
[sequence diagrams](docs/uml/sequence-diagrams.md).

## Extending the platform

**Add a notification type** (e.g. "shipping update") — 2 steps:
1. Subclass `NotificationType` in `backend/app/notifications/types.py` — key, label, templates, default channels.
2. Register it in `backend/app/registries.py`: `type_registry.register(ShippingUpdateNotification.key, ShippingUpdateNotification())`.

The dropdown, preference matrix, validation and rendering all pick it up automatically.

**Add a channel** (e.g. WhatsApp) — 3 steps:
1. Subclass `NotificationChannel`: implement `recipient_for()` + `validate_recipient()` (which notification column holds the contact).
2. Register it: `channel_registry.register(WhatsAppChannel.key, WhatsAppChannel())`.
3. Add providers for it (below) and set a `WHATSAPP_PROVIDERS` style env var read in `Dispatcher._providers_for`.

**Add a provider** (e.g. a second push vendor) — 2 steps:
1. Subclass `SimulatedProvider` (or `Provider` for a real vendor) with `name`, `channel`, `label`.
2. Register it: `register_provider(OneSignalProvider())`.

Then reference it by name in `.env` (`PUSH_PROVIDERS=fcm,onesignal`) to use it — including as a fallback.

## Plugging in real providers

All providers in this build are **simulated** — realistic latency, a
configurable failure rate and provider-style message ids, but no network
calls and no accounts needed. The seams for real integrations are already in
place:

```python
class SendGridProvider(SimulatedProvider):
    name, channel, label = "sendgrid", "email", "SendGrid"

    # For a real integration, replace the simulated call:
    def _deliver_via_api(self, recipient, subject, body):
        from sendgrid import SendGridAPIClient
        client = SendGridAPIClient(api_key=os.environ["SENDGRID_API_KEY"])
        response = client.client.mail.send.post(request_body={...})
        return response.headers["X-Message-Id"]
```

Add the API keys to `.env` and pass them through `docker-compose.yml`
`environment:` — credentials never enter the code or the image.

## Running the tests

```bash
cd backend
python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt   # Windows
# .venv/bin/pip install -r requirements-dev.txt                             # Linux/macOS
.venv/Scripts/python -m pytest tests -v
```

40 tests cover scheduling computation, registries, type templates, channel
recipient validation and provider fallback, dispatcher status transitions
(`SENT` / `PARTIAL` / `FAILED` / retry-then-succeed) and the notification
service's preference enforcement.

## Project structure

```
notification-platform/
├── docker-compose.yml          # 4 services: web, api, worker, db
├── .env.example                # committed template of all configuration
├── README.md
├── docs/
│   ├── architecture.md         # system architecture diagram + lifecycle
│   ├── uml/
│   │   ├── class-diagram.md
│   │   └── sequence-diagrams.md
│   └── demo/VIDEO_SCRIPT.md    # 5–10 min code-explanation video script
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt / requirements-dev.txt
│   ├── app/
│   │   ├── main.py             # FastAPI app factory + startup (schema, seed)
│   │   ├── worker.py           # polling scheduler entrypoint (own container)
│   │   ├── config.py           # env-driven settings (no secrets in code)
│   │   ├── database.py         # engine + session factory
│   │   ├── logging_config.py   # console + rotating file logging
│   │   ├── seed.py             # idempotent demo data
│   │   ├── domain/models.py    # ORM entities
│   │   ├── repositories.py     # all SQL lives here
│   │   ├── registries.py       # channel/type/provider wiring point
│   │   ├── channels/           # Strategy: email, sms, push (+ Template Method)
│   │   ├── providers/          # Provider ABC + 5 vendor classes
│   │   ├── notifications/      # NotificationType ABC + 4 concrete types
│   │   ├── services/           # NotificationService, PreferenceService,
│   │   │                       # Dispatcher, scheduling, errors
│   │   └── api/                # thin routes + pydantic schemas
│   └── tests/                  # 40 pytest tests
└── frontend/
    ├── Dockerfile              # nginx image
    ├── nginx.conf              # static + /api reverse proxy
    └── src/                    # index.html, style.css, app.js
```

## Assumptions

1. **Single demo user, no authentication** — the brief focuses on
   notification LLD, not identity. The design (preferences keyed by
   `user_id`) extends to real auth without structural changes.
2. **Simulated providers** — no paid vendor accounts are required; failure
   simulation demonstrates the error handling paths. Real integrations plug
   into documented seams.
3. **The database is the scheduler queue** — a polling worker (2 s) keeps
   the stack simple (no Redis/Celery). At very large scale you would swap in
   a message broker; the `Dispatcher` boundary would not change.
4. **`at`-times in the past** are treated as "send on the next poll" rather
   than rejected, matching common queue semantics.
5. **Retry policy** — up to 3 attempts per channel (configurable), 10 s
   apart; provider fallback happens within each attempt.
6. Frontend state (dropdowns, matrix) is server-driven from the registries —
   new types/channels appear in the UI without frontend changes.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `web` opens but API shows "unreachable" | Wait for first boot; check `docker compose logs api` |
| Port 8080 already in use | Change `WEB_PORT` in `.env` |
| Port 8000 already in use | Remove the `ports:` mapping for `api` in `docker-compose.yml` (the UI goes through nginx) |
| Database password changed but login fails | Old volume still has the old credentials: `docker compose down -v` (wipes data) then `up` |
| Everything always succeeds | `SIMULATED_FAILURE_RATE` is probably `0.0` — set `0.2` to demo failures |
