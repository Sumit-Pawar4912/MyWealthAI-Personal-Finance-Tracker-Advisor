"""
FinSage AI — Security & Authentication Helpers
Handles JWT token creation/validation and password hashing/verification
(preserving compatibility with existing Werkzeug pbkdf2 and legacy scrypt hashes).
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import jwt
from werkzeug.security import check_password_hash, generate_password_hash

from app.core.config import settings
from app.core.logging import logger


def hash_password(password: str) -> str:
    """Hash password using pbkdf2:sha256."""
    return generate_password_hash(password, method="pbkdf2:sha256")


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against pbkdf2 or legacy scrypt hash."""
    if not stored_hash or not password:
        return False

    if isinstance(stored_hash, str) and stored_hash.startswith("scrypt:"):
        try:
            parts = stored_hash.split("$")
            if len(parts) < 3:
                return False
            params = parts[0].split(":")
            if len(params) < 4:
                return False
            n, r, p = int(params[1]), int(params[2]), int(params[3])
            salt_raw, hash_raw = parts[1], parts[2]

            def decode_b64_first(s: str) -> bytes:
                try:
                    pad = "=" * (-len(s) % 4)
                    return base64.b64decode(s + pad)
                except Exception:
                    pass
                try:
                    if len(s) % 2 == 0:
                        return binascii.unhexlify(s)
                except Exception:
                    pass
                return s.encode("utf-8")

            def decode_hex_first(s: str) -> bytes:
                try:
                    if len(s) % 2 == 0:
                        return binascii.unhexlify(s)
                except Exception:
                    pass
                try:
                    pad = "=" * (-len(s) % 4)
                    return base64.b64decode(s + pad)
                except Exception:
                    pass
                return s.encode("utf-8")

            salt = decode_b64_first(salt_raw)
            stored_digest = decode_hex_first(hash_raw)
            dklen = len(stored_digest)

            try:
                derived = hashlib.scrypt(
                    password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=dklen
                )
            except Exception as exc:
                msg = str(exc).lower()
                if "memory" in msg or "digest" in msg:
                    derived = hashlib.scrypt(
                        password.encode("utf-8"),
                        salt=salt,
                        n=n,
                        r=r,
                        p=p,
                        dklen=dklen,
                        maxmem=128 * 1024 * 1024,
                    )
                else:
                    return False

            return hmac.compare_digest(derived, stored_digest)
        except Exception as exc:
            logger.warning("Legacy scrypt password verification failed: %s", type(exc).__name__)
            return False

    try:
        return check_password_hash(stored_hash, password)
    except Exception:
        return False


def create_access_token(
    user_id: int,
    extra_claims: Optional[Dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create signed JWT access token."""
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: Dict[str, Any] = {
        "user_id": user_id,
        "sub": str(user_id),
        "iat": now,
        "exp": expire,
        "iss": "finsage-ai",
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate JWT access token."""
    return jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )
