# stuff to say in the demo video (5-10 min)

dont read this word for word, just so i dont blank. record browser + vscode.

## start
- docker compose is already up
- open localhost:8080
- vscode on the project

"this is a multi channel notification platform. email sms and push. 4 types. preferences per type. can send now or later. 3 docker containers."

## demo (~3 min)

1. preferences
   - pick Alice, order confirmation, uncheck sms, save
   - "this hits POST /preferences. next send for this type will skip sms"

2. send now
   - security alert, now, send
   - "it returns queued, worker loop picks it up in ~5 sec"
   - refresh table, status sent or failed
   - failed is on purpose, senders are mocks and fail randomly ~20%

3. detail
   - click detail, show type, channels, scheduled time, status, error if any

4. delay
   - send with delay 20 sec, show pending, wait or come back
   - "scheduled_time is in the future so the loop ignores it until then"

5. if all channels off it should error... maybe skip if short on time

## docker (~1 min)

open docker-compose.yml

"3 services. db is postgres 15 with volume pgdata so data stays after compose down.
backend is fastapi on 8000.
frontend is nginx with the html on 8080.
js talks to localhost:8000, thats why cors is open on the api.
.env has EMAIL_PROVIDER SMS_PROVIDER PUSH_PROVIDER and the db url. nothing in the dockerfile."

## code (~4 min)

**senders.py** — this is the design
- Channel is the interface, only send(notification) -> Result
- SendGridSender, SESSender, TwilioSender, MSG91Sender, FCMSender all implement it
- they just print/log and randomly fail. not real apis. said that in README assumptions
- SenderFactory.get(channel, provider) is a bunch of if/elif. thats the factory.
- to add something like mailgun: new class + one elif. thats the extensibility they asked for
- which provider to use is from .env, see PROVIDERS dict in main.py

**models.py**
- User (2 fake users seeded)
- UserPreference (user + type + channel + enabled)
- Notification (type, recipient fields, channels as comma string, scheduled_time, status pending/sent/failed, error)

**main.py**
- POST /preferences — turns channels on/off for that user+type
- POST /notifications — looks up prefs, sets scheduled_time depending on mode now/delay/datetime, saves pending
- GET /notifications and GET /notifications/{id}
- I also have GET /users and GET /preferences so the page can load, otherwise the dropdowns are empty
- on startup: wait for postgres (it was crashing without this), create tables, seed Alice/Bob, start a daemon thread
- bg_loop sleeps 5 sec, process_due selects pending where scheduled_time <= now, send_one
- send_one: for each channel factory.get(...).send(), try once, if anything failed status=failed and error text is stored. no retry

**frontend**
- index.html two forms + a table. nothing fancy
- app.js fetch to :8000, alert-style messages in the span
- save pref / send / refresh / detail

**database.py**
- sqlalchemy engine from DATABASE_URL, wait_for_db retries because compose starts api before postgres is ready

## end
"to run: copy .env.example .env, docker compose up --build, open 8080.
assumptions: mocks, no auth, no retries, thread instead of celery."

if long skip delay wait and database.py
