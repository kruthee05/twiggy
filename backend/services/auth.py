import datetime
import hashlib
import hmac
import base64
import secrets
import uuid
from typing import Optional
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.models.user import User

security_bearer = HTTPBearer(auto_error=False)

_PASSWORD_SCHEME = "pbkdf2_sha256"
_PASSWORD_ITERATIONS = 600_000
_LEGACY_PASSWORD_SALT = "twiggy_genie_salt_2026_"

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, _PASSWORD_ITERATIONS
    )
    salt_text = base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
    digest_text = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return f"{_PASSWORD_SCHEME}${_PASSWORD_ITERATIONS}${salt_text}${digest_text}"

def verify_password(plain_password: str, hashed_password: str) -> bool:
    if hashed_password.startswith(f"{_PASSWORD_SCHEME}$"):
        try:
            scheme, iterations_text, salt_text, expected_text = hashed_password.split("$", 3)
            if scheme != _PASSWORD_SCHEME:
                return False
            iterations = int(iterations_text)
            if iterations < 100_000 or iterations > 2_000_000:
                return False
            salt = _decode_urlsafe_base64(salt_text)
            expected = _decode_urlsafe_base64(expected_text)
            actual = hashlib.pbkdf2_hmac(
                "sha256", plain_password.encode("utf-8"), salt, iterations
            )
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False

    # Temporary compatibility for accounts created before PBKDF2 was adopted.
    legacy_digest = hashlib.sha256(
        (_LEGACY_PASSWORD_SALT + plain_password).encode("utf-8")
    ).hexdigest()
    return hmac.compare_digest(legacy_digest, hashed_password)


def password_needs_rehash(hashed_password: str) -> bool:
    return not hashed_password.startswith(f"{_PASSWORD_SCHEME}$")


def _decode_urlsafe_base64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

def create_access_token(user_id: str, expires_delta: Optional[datetime.timedelta] = None) -> str:
    if expires_delta:
        expire = datetime.datetime.utcnow() + expires_delta
    else:
        expire = datetime.datetime.utcnow() + datetime.timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {
        "sub": user_id,
        "exp": expire,
        "iat": datetime.datetime.utcnow()
    }
    encoded_jwt = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        user_id: str = payload.get("sub")
        return user_id
    except jwt.PyJWTError:
        return None

def get_current_user_from_token(token: str, db: Session) -> Optional[User]:
    user_id = decode_access_token(token)
    if not user_id:
        return None
    return db.query(User).filter(User.id == user_id).first()

def get_current_user(
    auth: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    db: Session = Depends(get_db)
) -> User:
    if not auth or not auth.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = get_current_user_from_token(auth.credentials, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token or user not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
