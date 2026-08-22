import os
import logging
import threading
import time
from datetime import datetime, timedelta

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from database import SessionLocal, engine, wait_for_db
from models import Base, User, UserPreference, Notification
from senders import SenderFactory

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

EMAIL_PROVIDER = os.getenv("EMAIL_PROVIDER", "sendgrid")
SMS_PROVIDER = os.getenv("SMS_PROVIDER", "twilio")
PUSH_PROVIDER = os.getenv("PUSH_PROVIDER", "fcm")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class PrefIn(BaseModel):
    user_id: int
    notification_type: str
    channels: list[str]


class NotifIn(BaseModel):
    user_id: int
    notification_type: str
    email: str = ""
    phone: str = ""
    device_token: str = ""
    mode: str = "now"
    delay_seconds: int = 0
    scheduled_at: str = ""


TYPES = [
    "order_confirmation",
    "password_reset",
    "promotional_campaign",
    "security_alert",
]

CHANNELS = ["email", "sms", "push"]

PROVIDERS = {
    "email": EMAIL_PROVIDER,
    "sms": SMS_PROVIDER,
    "push": PUSH_PROVIDER,
}


def get_subject_body(ntype):
    if ntype == "order_confirmation":
        return "Order Confirmation", "Your order has been confirmed."
    if ntype == "password_reset":
        return "Password Reset", "Click the link to reset your password."
    if ntype == "promotional_campaign":
        return "Promotional Campaign", "Check out our new offers!"
    if ntype == "security_alert":
        return "Security Alert", "We noticed a new login on your account."
    return ntype, ntype


def seed():
    db = SessionLocal()
    if db.query(User).count() == 0:
        u1 = User(
            name="Alice",
            email="alice@test.com",
            phone="+919111111111",
            device_token="device-token-alice-1234567890",
        )
        u2 = User(
            name="Bob",
            email="bob@test.com",
            phone="+919222222222",
            device_token="device-token-bob-1234567890",
        )
        db.add(u1)
        db.add(u2)
        db.commit()
        for u in [u1, u2]:
            for t in TYPES:
                for c in CHANNELS:
                    on = True
                    if t == "password_reset" and c != "email":
                        on = False
                    db.add(
                        UserPreference(
                            user_id=u.id,
                            notification_type=t,
                            channel=c,
                            enabled=on,
                        )
                    )
        db.commit()
        print("seeded users")
    db.close()


def enabled_channels(db, user_id, ntype):
    rows = (
        db.query(UserPreference)
        .filter(
            UserPreference.user_id == user_id,
            UserPreference.notification_type == ntype,
            UserPreference.enabled == True,
        )
        .all()
    )
    out = []
    for r in rows:
        out.append(r.channel)
    if len(out) == 0:
        return CHANNELS[:]
    return out


def send_one(db, n):
    chans = n.channels.split(",") if n.channels else []
    errors = []
    for ch in chans:
        ch = ch.strip()
        if ch == "":
            continue
        provider = PROVIDERS.get(ch)
        try:
            sender = SenderFactory.get(ch, provider)
            result = sender.send(n)
            if result.ok == False:
                errors.append(ch + ": " + result.message)
                logging.error("send failed %s %s", ch, result.message)
            else:
                logging.info("send ok %s %s", ch, result.message)
        except Exception as e:
            errors.append(ch + ": " + str(e))
            logging.error("send exception %s %s", ch, e)
    if len(errors) == 0:
        n.status = "sent"
        n.error = None
    else:
        n.status = "failed"
        n.error = "; ".join(errors)
    db.commit()


def process_due():
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        items = (
            db.query(Notification)
            .filter(Notification.status == "pending", Notification.scheduled_time <= now)
            .all()
        )
        for n in items:
            send_one(db, n)
    except Exception as e:
        print("scheduler error", e)
        logging.error("scheduler error %s", e)
    finally:
        db.close()


def bg_loop():
    while True:
        process_due()
        time.sleep(5)


@app.on_event("startup")
def on_start():
    wait_for_db()
    Base.metadata.create_all(bind=engine)
    seed()
    t = threading.Thread(target=bg_loop, daemon=True)
    t.start()
    print("api started, scheduler running")


@app.get("/users")
def users():
    db = SessionLocal()
    data = db.query(User).all()
    out = []
    for u in data:
        out.append(
            {
                "id": u.id,
                "name": u.name,
                "email": u.email,
                "phone": u.phone,
                "device_token": u.device_token,
            }
        )
    db.close()
    return out


@app.get("/preferences/{user_id}")
def get_prefs(user_id: int):
    db = SessionLocal()
    rows = db.query(UserPreference).filter(UserPreference.user_id == user_id).all()
    db.close()
    result = {}
    for t in TYPES:
        result[t] = []
    for r in rows:
        if r.enabled:
            if r.notification_type not in result:
                result[r.notification_type] = []
            result[r.notification_type].append(r.channel)
    return {"user_id": user_id, "preferences": result}


@app.post("/preferences")
def set_prefs(body: PrefIn):
    if body.notification_type not in TYPES:
        raise HTTPException(400, "unknown type")
    db = SessionLocal()
    user = db.query(User).filter(User.id == body.user_id).first()
    if user is None:
        db.close()
        raise HTTPException(404, "user not found")
    existing = (
        db.query(UserPreference)
        .filter(
            UserPreference.user_id == body.user_id,
            UserPreference.notification_type == body.notification_type,
        )
        .all()
    )
    for row in existing:
        row.enabled = row.channel in body.channels
    have = [r.channel for r in existing]
    for c in CHANNELS:
        if c not in have:
            db.add(
                UserPreference(
                    user_id=body.user_id,
                    notification_type=body.notification_type,
                    channel=c,
                    enabled=c in body.channels,
                )
            )
    db.commit()
    db.close()
    return {"ok": True}


@app.post("/notifications")
def create_notif(body: NotifIn):
    if body.notification_type not in TYPES:
        raise HTTPException(400, "unknown type")
    db = SessionLocal()
    user = db.query(User).filter(User.id == body.user_id).first()
    if user is None:
        db.close()
        raise HTTPException(404, "user not found")

    chans = enabled_channels(db, body.user_id, body.notification_type)
    if len(chans) == 0:
        db.close()
        raise HTTPException(400, "no channels enabled for this type")

    if body.mode == "delay":
        when = datetime.utcnow() + timedelta(seconds=int(body.delay_seconds or 0))
    elif body.mode == "datetime":
        if body.scheduled_at == "":
            db.close()
            raise HTTPException(400, "scheduled_at required")
        try:
            when = datetime.fromisoformat(body.scheduled_at.replace("Z", ""))
        except Exception:
            db.close()
            raise HTTPException(400, "bad datetime")
    else:
        when = datetime.utcnow()

    n = Notification(
        user_id=body.user_id,
        notification_type=body.notification_type,
        email=body.email or user.email,
        phone=body.phone or user.phone,
        device_token=body.device_token or user.device_token,
        channels=",".join(chans),
        scheduled_time=when,
        status="pending",
    )
    db.add(n)
    db.commit()
    db.refresh(n)
    out = {
        "id": n.id,
        "status": n.status,
        "scheduled_time": str(n.scheduled_time),
        "channels": chans,
        "message": "queued",
    }
    db.close()
    return out


@app.get("/notifications")
def list_notifs():
    db = SessionLocal()
    items = db.query(Notification).order_by(Notification.id.desc()).all()
    out = []
    for n in items:
        out.append(
            {
                "id": n.id,
                "user_id": n.user_id,
                "notification_type": n.notification_type,
                "channels": n.channels,
                "scheduled_time": str(n.scheduled_time),
                "status": n.status,
                "error": n.error,
                "created_at": str(n.created_at),
            }
        )
    db.close()
    return out


@app.get("/notifications/{nid}")
def get_notif(nid: int):
    db = SessionLocal()
    n = db.query(Notification).filter(Notification.id == nid).first()
    if n is None:
        db.close()
        raise HTTPException(404, "not found")
    subject, body = get_subject_body(n.notification_type)
    out = {
        "id": n.id,
        "user_id": n.user_id,
        "notification_type": n.notification_type,
        "email": n.email,
        "phone": n.phone,
        "device_token": n.device_token,
        "channels": n.channels,
        "scheduled_time": str(n.scheduled_time),
        "status": n.status,
        "error": n.error,
        "subject": subject,
        "body": body,
        "created_at": str(n.created_at),
    }
    db.close()
    return out
