# Multi Channel Notification Platform

This is my assignment project. It sends notifications on email, sms and push. There are 4 types: order confirmation, password reset, promotional campaign and security alert.

Users can turn channels on/off for each type. You can send now, after a delay, or at a date time. Everything runs in docker.

## Features

- email, sms, push
- 4 notification types
- user preferences
- send now / delay / datetime
- list + detail of notifications
- if send fails it is logged and status is failed
- docker compose (backend, frontend, postgres)
- config in .env

## Setup

Need docker desktop.

```
copy .env.example .env
docker compose up --build
```

Open http://localhost:8080

If it says the api is unreachable, postgres is probably still starting. Wait a few seconds and refresh. If you had an older version of this project, wipe the old db volume first:

```
docker compose down -v
docker compose up --build
```

To stop:

```
docker compose down
```

Data stays because of the postgres volume. To wipe db use `docker compose down -v`.

First start can take a bit.

## Assumptions

- Providers are **mocked**. They dont actually call SendGrid/Twilio/etc. They just log the send and randomly return success or failure (about 20%).
- No login. There are 2 hardcoded users (Alice and Bob).
- Scheduler is a background thread in the backend that checks the db every 5 seconds. No redis/celery.
- No retries. If it fails once, status is failed.

## How to use

1. Pick a user and type, tick channels, save preferences
2. Fill recipient (already filled from user), pick when, click send
3. Refresh the table, click detail

## Code

I used strategy pattern for senders (each provider is a class with send()) and a factory to get the right one (`SenderFactory.get(channel, provider)`).

To add another provider just make a class and add an if in the factory.

Which provider is used comes from .env (`EMAIL_PROVIDER=sendgrid` etc).
