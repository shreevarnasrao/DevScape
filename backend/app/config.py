"""Application configuration.

All values come from environment variables so that nothing environment
specific (credentials, provider choices, failure simulation) is hard-coded
in the application or baked into the Docker image. Docker Compose passes
these in from the ``.env`` file.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central place for every knob the deployment can turn."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Database ---------------------------------------------------------
    database_url: str = "postgresql+psycopg://notify_user:notify_password@db:5432/notifications_db"

    # --- Provider selection ------------------------------------------------
    # Ordered, comma separated provider names per channel. The first one is
    # the primary, the rest are fallbacks used when the primary fails.
    email_providers: str = "sendgrid,amazon_ses"
    sms_providers: str = "twilio,msg91"
    push_providers: str = "fcm"

    # --- Failure simulation -------------------------------------------------
    # The demo providers simulate delivery. This is the probability that a
    # single provider attempt fails, which lets us demonstrate the failure
    # handling, provider fallback and retry logic without real accounts.
    simulated_failure_rate: float = 0.2
    simulated_latency_seconds: float = 0.25

    # --- Retry behaviour ------------------------------------------------------
    max_delivery_attempts: int = 3
    retry_delay_seconds: int = 10

    # --- Worker ----------------------------------------------------------------
    worker_poll_interval_seconds: float = 2.0

    # --- Misc -----------------------------------------------------------------
    log_level: str = "INFO"
    log_file: str = "logs/app.log"


settings = Settings()
