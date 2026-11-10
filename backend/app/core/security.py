"""Cryptographic security utilities for authentication, password hashing, and JWT tokens (FR-34).

Pure Python implementation using standard library hashlib, hmac, secrets, and base64.
Zero external C-extension binary dependencies, ensuring cross-platform stability.
"""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import secrets
from typing import Any

# Secret key for JWT signing; read from environment or fallback to consistent secret
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY") or os.getenv("SECRET_KEY") or "cyber-risk-enterprise-jwt-secret-key-2026-v2.1"
JWT_ALGORITHM = "HS256"
DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
DEFAULT_REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
PBKDF2_ITERATIONS = 100_000


def get_jwt_secret_key() -> str:
    """Resolve active JWT secret key with runtime environment overrides."""
    return os.getenv("JWT_SECRET_KEY") or os.getenv("SECRET_KEY") or JWT_SECRET_KEY


# ---------------------------------------------------------------------------
# Password Hashing & Verification (PBKDF2-HMAC-SHA256)
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Hash password using NIST SP 800-63B recommended PBKDF2-HMAC-SHA256 with random salt.

    Returns string format: '$pbkdf2-sha256$<iterations>$<salt_hex>$<hash_hex>'
    """
    if not password:
        raise ValueError("Password cannot be empty.")
    salt = secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    salt_hex = salt.hex()
    hash_hex = key.hex()
    return f"$pbkdf2-sha256${PBKDF2_ITERATIONS}${salt_hex}${hash_hex}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hashed representation using constant-time comparison."""
    if not plain_password or not hashed_password:
        return False
    try:
        parts = hashed_password.split("$")
        if len(parts) != 5 or parts[1] != "pbkdf2-sha256":
            return False
        iterations = int(parts[2])
        salt = bytes.fromhex(parts[3])
        expected_hash = parts[4]

        actual_key = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            salt,
            iterations,
        )
        return secrets.compare_digest(actual_key.hex(), expected_hash)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Base64URL Helpers (RFC 7515 / JWT)
# ---------------------------------------------------------------------------

def _b64url_encode(data: bytes) -> str:
    """Encode bytes into base64url string without trailing '=' padding."""
    return base64.urlsafe_b64encode(data).decode("utf-8").rstrip("=")


def _b64url_decode(data_str: str) -> bytes:
    """Decode base64url string, adding required padding if necessary."""
    rem = len(data_str) % 4
    if rem > 0:
        data_str += "=" * (4 - rem)
    return base64.urlsafe_b64decode(data_str)


# ---------------------------------------------------------------------------
# JWT Creation & Verification (RFC 7519 / HS256)
# ---------------------------------------------------------------------------

def create_access_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
    secret_key: str | None = None,
) -> str:
    """Create a signed HS256 JWT access token."""
    active_key = secret_key or get_jwt_secret_key()
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=DEFAULT_ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode["iat"] = int(now.timestamp())
    to_encode["exp"] = int(expire.timestamp())
    if "jti" not in to_encode:
        to_encode["jti"] = secrets.token_hex(16)

    header = {"alg": JWT_ALGORITHM, "typ": "JWT"}
    header_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    payload_bytes = json.dumps(to_encode, separators=(",", ":")).encode("utf-8")

    header_b64 = _b64url_encode(header_bytes)
    payload_b64 = _b64url_encode(payload_bytes)

    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    signature = hmac.new(active_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    signature_b64 = _b64url_encode(signature)

    return f"{header_b64}.{payload_b64}.{signature_b64}"


def create_refresh_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
    secret_key: str | None = None,
) -> str:
    """Create a signed HS256 JWT refresh token."""
    payload = data.copy()
    payload["type"] = "refresh"
    if not expires_delta:
        expires_delta = timedelta(days=DEFAULT_REFRESH_TOKEN_EXPIRE_DAYS)
    return create_access_token(payload, expires_delta=expires_delta, secret_key=secret_key)


def decode_access_token(
    token: str,
    secret_key: str | None = None,
) -> dict[str, Any]:
    """Decode and cryptographically verify an HS256 JWT token.

    Raises ValueError if the signature is invalid, token is malformed, or has expired.
    """
    active_key = secret_key or get_jwt_secret_key()
    if not token or not isinstance(token, str):
        raise ValueError("Token must be a non-empty string.")

    parts = token.strip().split(".")
    if len(parts) != 3:
        raise ValueError("Invalid JWT format: token must consist of 3 dot-separated segments.")

    header_b64, payload_b64, signature_b64 = parts

    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    expected_sig = hmac.new(active_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    expected_sig_b64 = _b64url_encode(expected_sig)

    if not secrets.compare_digest(signature_b64, expected_sig_b64):
        raise ValueError("Invalid token signature.")

    try:
        payload_bytes = _b64url_decode(payload_b64)
        payload = json.loads(payload_bytes.decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Malformed token payload: {exc}")

    # Verify expiration
    exp = payload.get("exp")
    if exp is not None:
        now_ts = int(datetime.now(timezone.utc).timestamp())
        if now_ts > int(exp):
            raise ValueError("Token has expired.")

    return payload

