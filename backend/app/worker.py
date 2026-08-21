"""Worker entrypoint — the scheduling engine.

Runs as its own container (``python -m app.worker``). In a loop it:
1. asks the database for PENDING notifications whose time has come
   (immediate ones are already due, scheduled ones become due later),
2. hands each one to the ``Dispatcher``,
3. sleeps for the configured poll interval.

Keeping the worker out of the API process means heavy delivery work never
blocks HTTP requests, and "send later" needs no external scheduler — the
database itself is the queue.
"""

import logging
import time

from app.database import SessionLocal
from app.logging_config import configure_logging
from app.repositories import NotificationRepository
from app.services.dispatcher import Dispatcher
from app.config import settings

logger = logging.getLogger("notification.worker")


def run_forever() -> None:
    configure_logging()
    dispatcher = Dispatcher()
    repo = NotificationRepository()
    logger.info(
        "Worker started — polling every %.1fs (max %d attempts per channel, %ds retry delay)",
        settings.worker_poll_interval_seconds,
        settings.max_delivery_attempts,
        settings.retry_delay_seconds,
    )
    while True:
        try:
            with SessionLocal() as db:
                due = repo.find_due(db)
                for notification in due:
                    dispatcher.dispatch(db, notification)
        except Exception:  # noqa: BLE001 — a bad cycle must not kill the worker
            logger.exception("Worker cycle failed — retrying next poll")
        time.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":
    try:
        run_forever()
    except KeyboardInterrupt:
        logger.info("Worker stopped")
