# UML — Sequence Diagrams

Three flows: an **immediate send**, a **scheduled send**, and **failure +
retry + provider fallback**.

## 1. Immediate notification

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser (app.js)
    participant N as nginx (web)
    participant API as FastAPI (api/routes.py)
    participant NS as NotificationService
    participant PS as PreferenceService
    participant Repo as Repositories
    participant DB as PostgreSQL
    participant W as Worker (Dispatcher)
    participant Ch as EmailChannel
    participant P as SendGridProvider

    User->>UI: fill form, type=order_confirmation, "Immediately"
    UI->>N: POST /api/notifications
    N->>API: proxy
    API->>NS: create(user, type, context, recipient, {mode:"now"})
    NS->>PS: enabled_channels(user, type)
    PS->>Repo: for_user_and_type(...)
    Repo->>DB: SELECT preferences
    DB-->>PS: [email ✔, push ✔, sms ✘]
    NS->>NS: type.build_content(context)<br/>→ subject + body
    NS->>NS: scheduled_at = now
    NS->>Repo: create(notification PENDING<br/>+ 2 PENDING deliveries)
    Repo->>DB: INSERT
    NS-->>API: Notification
    API-->>UI: 201 {id, status: PENDING, channels, message}
    UI-->>User: ✅ toast "queued for …"

    Note over W,DB: poll every 2 s
    W->>Repo: find_due(now)
    Repo->>DB: SELECT status='PENDING'<br/>AND next_attempt_at <= now
    DB-->>W: [notification]
    W->>DB: UPDATE status='PROCESSING'
    loop each selected channel
        W->>Ch: deliver(notification, providers)
        Ch->>Ch: recipient_for() + validate_recipient()
        Ch->>P: send(recipient, subject, body)
        P-->>Ch: DeliveryResult(success, message_id)
        Ch-->>W: DeliveryResult
        W->>DB: UPDATE delivery SUCCESS
    end
    W->>DB: UPDATE notification status='SENT', sent_at
```

## 2. Scheduled notification (delay or date-time)

```mermaid
sequenceDiagram
    actor User
    participant UI as Browser
    participant API as FastAPI
    participant NS as NotificationService
    participant DB as PostgreSQL
    participant W as Worker

    User->>UI: type=security_alert,<br/>mode="at" 18:00 (or delay 300 s)
    UI->>API: POST /api/notifications
    API->>NS: create(..., schedule)
    NS->>NS: compute_scheduled_at()<br/>mode "delay": now + seconds<br/>mode "at": the given instant (→ UTC)
    NS->>DB: INSERT notification PENDING<br/>next_attempt_at = scheduled_at
    API-->>UI: 201 queued for 18:00

    Note over W,DB: worker keeps polling; row not due yet
    W->>DB: find_due(now) — empty until 18:00

    Note over DB: at 18:00
    W->>DB: find_due(now) → [notification]
    W->>W: dispatch (same as immediate flow)
    W->>DB: status='SENT'
    UI->>API: GET /api/notifications (auto-refresh)
    API-->>UI: SENT with delivery details
```

## 3. Failure handling: fallback + retry + final status

```mermaid
sequenceDiagram
    participant W as Worker (Dispatcher)
    participant Ch as SmsChannel
    participant Tw as TwilioProvider
    participant Ms as Msg91Provider
    participant DB as PostgreSQL
    participant Log as Log file + console

    Note over W: notification due, sms channel selected<br/>SMS_PROVIDERS=twilio,msg91
    W->>Ch: deliver(notification, [Twilio, Msg91])
    Ch->>Tw: send(phone, subject, body)
    Tw-->>Ch: DeliveryResult(success=False,<br/>error="503 simulated")
    Note over Ch: first provider failed → try fallback
    Ch->>Ms: send(phone, subject, body)
    Ms-->>Ch: DeliveryResult(success=True)
    Ch-->>W: success via fallback provider
    W->>DB: UPDATE delivery SUCCESS provider=msg91 attempts=1
    W->>Log: DELIVERED … provider=msg91

    Note over W: if BOTH providers had failed:
    W->>DB: UPDATE delivery FAILED, last_error
    W->>Log: ERROR FAILED … attempt=1
    alt attempts < 3 and error is retryable
        W->>DB: status stays PENDING,<br/>next_attempt_at = now + 10 s
        Note over W: next cycle retries the channel only
    else attempts exhausted or error permanent<br/>(missing/invalid recipient)
        W->>DB: final aggregate status:<br/>SENT / PARTIAL / FAILED
    end
```
