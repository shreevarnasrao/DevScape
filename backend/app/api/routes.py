"""REST API — a thin transport layer.

Routes parse HTTP, delegate to services, and serialise results. All business
rules live in the service layer, which keeps this file boring on purpose.
"""

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import (
    DeliveryOut,
    NotificationCreateIn,
    NotificationCreatedOut,
    NotificationOut,
    PreferenceUpdateIn,
)
from app.database import get_db
from app.domain.models import Notification
from app.registries import channel_registry, provider_registry, type_registry
from app.repositories import NotificationRepository, UserRepository
from app.services.notification_service import NotificationService
from app.services.preference_service import PreferenceService

router = APIRouter(prefix="/api")


# ------------------------------------------------------------------ metadata


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/notification-types")
def notification_types():
    """All registered notification types (drives the frontend dropdown)."""
    return [
        {
            "key": t.key,
            "label": t.label,
            "description": t.description,
            "default_context": t.default_context(),
            "default_channels": t.default_channels(),
        }
        for t in type_registry.all()
    ]


@router.get("/channels")
def channels():
    """All registered channels and, per channel, the available providers."""
    return [
        {
            "key": c.key,
            "label": c.label,
            "icon": c.icon,
            "providers": [
                {"name": p.name, "label": p.label}
                for p in provider_registry.all()
                if p.channel == c.key
            ],
        }
        for c in channel_registry.all()
    ]


@router.get("/users")
def users(db: Session = Depends(get_db)):
    return [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "phone": u.phone,
            "device_token": u.device_token,
        }
        for u in UserRepository().list_all(db)
    ]


# --------------------------------------------------------------- preferences


@router.get("/preferences/{user_id}")
def get_preferences(user_id: str, db: Session = Depends(get_db)):
    return PreferenceService().get_matrix(db, user_id)


@router.put("/preferences/{user_id}/{type_key}")
def update_preferences(
    user_id: str, type_key: str, payload: PreferenceUpdateIn, db: Session = Depends(get_db)
):
    return PreferenceService().update_for_type(db, user_id, type_key, payload.channels)


# --------------------------------------------------------------- notifications


@router.post("/notifications", status_code=201)
def create_notification(payload: NotificationCreateIn, db: Session = Depends(get_db)):
    service = NotificationService()
    notification = service.create(
        db,
        user_id=payload.user_id,
        type_key=payload.notification_type,
        context=payload.context,
        recipient=payload.recipient.model_dump(),
        schedule=payload.schedule.model_dump(),
    )
    channels = json.loads(notification.channels_json)
    when = notification.scheduled_at.strftime("%Y-%m-%d %H:%M:%S %Z").replace("+00:00", "UTC")
    return NotificationCreatedOut(
        id=notification.id,
        status=notification.status,
        notification_type=notification.notification_type,
        channels=channels,
        scheduled_at=notification.scheduled_at,
        message=f"Notification queued for {when} on: {', '.join(channels)}",
    )


@router.get("/notifications")
def list_notifications(db: Session = Depends(get_db)):
    return [_summary(n) for n in NotificationRepository().list_all(db)]


@router.get("/notifications/{notification_id}")
def get_notification(notification_id: str, db: Session = Depends(get_db)):
    notification = NotificationRepository().get(db, notification_id)
    if not notification:
        raise HTTPException(status_code=404, detail=f"Notification '{notification_id}' not found")
    return _to_out(notification, include_deliveries=True)


# ------------------------------------------------------------------ helpers


def _to_out(n: Notification, include_deliveries: bool) -> dict:
    out = NotificationOut(
        id=n.id,
        user_id=n.user_id,
        notification_type=n.notification_type,
        subject=n.subject,
        body=n.body,
        channels=json.loads(n.channels_json),
        status=n.status,
        scheduled_at=n.scheduled_at,
        created_at=n.created_at,
        sent_at=n.sent_at,
    ).model_dump(mode="json")
    out["deliveries"] = (
        [
            DeliveryOut(
                channel=d.channel,
                provider=d.provider,
                status=d.status,
                attempts=d.attempts,
                last_error=d.last_error,
                updated_at=d.updated_at,
            ).model_dump(mode="json")
            for d in n.deliveries
        ]
        if include_deliveries
        else []
    )
    return out


def _summary(n: Notification) -> dict:
    """Lightweight projection for the list view."""
    out = _to_out(n, include_deliveries=False)
    out["delivery_summary"] = {
        "total": len(n.deliveries),
        "success": sum(1 for d in n.deliveries if d.status == "SUCCESS"),
        "failed": sum(1 for d in n.deliveries if d.status == "FAILED"),
        "pending": sum(1 for d in n.deliveries if d.status == "PENDING"),
    }
    return out
