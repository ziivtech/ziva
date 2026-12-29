"""Authenticator-app codes (TOTP) and encryption of the shared secret at rest."""

import hmac
from datetime import datetime

import pyotp
from cryptography.fernet import Fernet

from app.config import get_settings

ISSUER = "ZIVA"
# Accept the previous and next 30-second step too, to allow for clock drift.
DRIFT_STEPS = 1


def new_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=ISSUER)


def matching_counter(secret: str, code: str, now: datetime, last_used: int | None) -> int | None:
    """Return the time step the code belongs to, or None if it is wrong or already used."""
    totp = pyotp.TOTP(secret)
    current = totp.timecode(now)
    for counter in range(current - DRIFT_STEPS, current + DRIFT_STEPS + 1):
        if last_used is not None and counter <= last_used:
            continue
        if hmac.compare_digest(totp.generate_otp(counter), code):
            return counter
    return None


def _fernet() -> Fernet:
    key = get_settings().totp_encryption_key
    if key is None:
        raise RuntimeError("TOTP_ENCRYPTION_KEY is not set. See .env.example.")
    return Fernet(key.get_secret_value().encode())


def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt_secret(encrypted: str) -> str:
    return _fernet().decrypt(encrypted.encode()).decode()
