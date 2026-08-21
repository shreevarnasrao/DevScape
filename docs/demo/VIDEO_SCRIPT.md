# Demo Video Script (5–10 minutes)

A ready-to-read script for recording your code-explanation video. Total
target: **about 8 minutes**. Each section has a timestamp, what to show on
screen, and what to say — say it in your own words, but keep the beats.

**Before recording**
- [ ] `docker compose up --build` is running and the UI works at http://localhost:8080
- [ ] `.env` has `SIMULATED_FAILURE_RATE=0.2` (so failures can appear)
- [ ] Terminal open in the project root; editor open in the same folder
- [ ] Screen resolution 1920×1080, a large editor font (OBS Studio / Xbox Game Bar to record)
- [ ] Do a dry run once so the demo steps are fresh

---

## 0:00 – 0:40 · Intro (camera or slide)

**Show:** A simple title — project name + your name.

**Say:**
> "Hi, I'm [name]. This is my submission for the Devscape task: a
> configurable multi-channel notification platform. It sends Email, SMS and
> Push notifications through pluggable providers — SendGrid and Amazon SES
> for email, Twilio and MSG91 for SMS, and Firebase Cloud Messaging for
> push. Users configure which channels they want per notification type,
> notifications can be sent immediately, after a delay, or at a specific
> date-time, and the whole thing runs on Docker Compose with four
> containers. Let me show you the running app first, then the code."

---

## 0:40 – 3:00 · Live demo (browser)

**Show:** Browser at `http://localhost:8080`.

1. **Send tab** —
   > "This is the frontend — plain HTML, CSS and JavaScript served by nginx.
   > I pick a notification type — say Security Alert — the form pre-fills a
   > template context I can edit. I have the recipient's email, phone and
   > device token filled in. I'll send it *immediately*."
   Click **Send notification**. Point at the toast:
   > "It's queued — email, SMS and push — and scheduled for right now."

2. **Notifications tab** —
   > "The history refreshes automatically. Here it is: status SENT. Let me
   open the details."
   Click **Details**:
   > "I can see the type, the channels, the schedule, and a per-channel
   delivery table — which provider handled each one: SendGrid for email,
   Twilio for SMS, FCM for push — with attempt counts and error messages."

3. **Scheduling** — back to Send tab, choose **After a delay**, 30 seconds:
   > "Now scheduling: immediate, after a delay, or at a specific date and
   time. I'll queue one for 30 seconds from now."
   Send it, show it appears as PENDING with its scheduled time; wait or jump
   back later to show it flip to SENT.

4. **Preferences** — Preferences tab:
   > "Users configure channels per type. I'll disable SMS and push for
   Promotional Campaign and save."
   Send a promotional campaign (contacts filled):
   > "The toast shows it went out on email only — the system respects the
   preference. If I disabled every channel for a type, sending it returns a
   clear error instead of silently doing nothing."

5. **Failure handling** (if a PARTIAL/FAILED shows, click it; otherwise say):
   > "Providers are simulated with a configurable failure rate, which lets
   me show error handling without real accounts. When an attempt fails, the
   system logs it, falls back to the second provider — SendGrid falling back
   to Amazon SES, for example — and retries up to three times. The history
   shows the final status — SENT, PARTIAL, or FAILED — with the exact error
   on each channel."

---

## 3:00 – 4:00 · Architecture (README / docs)

**Show:** `README.md` or `docs/architecture.md` — the mermaid diagram.

**Say:**
> "Quick architecture. Docker Compose runs four containers: nginx serves the
> static frontend and reverse-proxies /api to the FastAPI backend; the API
> handles REST requests and writes to PostgreSQL; a separate worker
> container polls the database for due notifications and delivers them
> through the providers. The database is deliberately the queue — so
> scheduled notifications survive restarts — and its data lives in a named
> volume, which persists even if you delete and recreate the containers.
> All credentials and provider choices sit in a .env file that is
> gitignored, so nothing environment-specific is inside the code or the
> images."

**Show:** `docker-compose.yml` briefly — point at `web`, `api`, `worker`,
`db`, the `pgdata` volume, and `environment:` entries.

---

## 4:00 – 7:00 · Code walkthrough (editor)

Open `backend/app/`. Order matters — tell the layering story:

1. **`registries.py`** —
   > "The heart of the design. Instead of if-else chains over channel names,
   every channel, type and provider registers itself here at startup. The
   rest of the code asks the registry — this is the Open/Closed Principle:
   adding features means registering new classes, not editing old code."

2. **`channels/base.py`** —
   > "Channels are the Strategy pattern. NotificationChannel is the abstract
   base; Email, SMS and Push implement it. The deliver method is a Template
   Method — validate the recipient, try the providers in order, stop at the
   first success, return a structured result with a retryable flag. Missing
   or malformed recipients are permanent errors — they fail fast with a
   clear message and are not retried."

3. **`providers/base.py` + `providers/email/sendgrid.py`** —
   > "Each vendor is a Provider subclass. In this build they're simulated —
   realistic latency, a failure rate, message IDs — and the seam for the
   real API call is one method, _deliver_via_api, with credentials coming
   from environment variables. Swapping the demo SendGrid for the real one
   touches exactly one class."

4. **`notifications/types.py`** —
   > "Notification types own their templates and default channels.
   OrderConfirmation, PasswordReset, PromotionalCampaign, SecurityAlert —
   each renders subject and body from a context dictionary."

5. **`services/notification_service.py` + `dispatcher.py`** —
   > "The service layer orchestrates: NotificationService validates the
   request, merges the user's preferences, renders the content and stores
   the notification as PENDING with its schedule. The Dispatcher, running
   in the worker container, picks up due rows, delivers per channel with
   provider fallback, records every attempt, and retries failures. Note the
   aggregation — SENT when all channels succeed, PARTIAL when some do,
   FAILED otherwise."

6. **`repositories.py`** —
   > "All SQL lives in repository classes, so services never touch the
   database directly — swapping Postgres would only affect this file."

7. **`tests/`** (if time) —
   > "Forty-one pytest tests cover scheduling math, registries, templates,
   channel validation, fallback, retries and preference enforcement."

---

## 7:00 – 8:00 · Extensibility + close

**Show:** `registries.py` again.

**Say:**
> "To prove the extensibility claim: adding a new notification type is one
> class plus one register line — the dropdown, the preference matrix and
> validation pick it up automatically. Same for a new channel, and a new
> provider is one class plus one line, then you reference it by name in the
> .env provider order — including as a fallback.
> To run it yourself: clone the repo, copy .env.example to .env, and
> docker compose up --build. The README covers everything — setup, the API,
> the design decisions, and my assumptions. Thanks for watching!"

---

## Timing safety

| Section | Target | If running long, cut |
|---|---|---|
| Intro | 0:40 | — |
| Live demo | 2:20 | Skip waiting for the delayed send (show it later) |
| Architecture | 1:00 | Don't open docker-compose.yml, just the diagram |
| Code | 3:00 | Skip repositories and tests |
| Extensibility + close | 1:00 | — |

The video lands between 5 and 10 minutes even with cuts.
