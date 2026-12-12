from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

password_hasher = PasswordHash.recommended()
# Verify even unknown accounts to reduce account-enumeration timing differences.
DUMMY_HASH = password_hasher.hash("a-password-that-is-never-used-for-login")


def issue_token(user_id: int, secret: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=60), "iss": "campusstay", "aud": "campusstay-api"},
        secret,
        algorithm="HS256",
    )


def decode_token(token: str, secret: str) -> int:
    payload = jwt.decode(token, secret, algorithms=["HS256"], issuer="campusstay", audience="campusstay-api", options={"require": ["sub", "exp", "iat"]})
    return int(payload["sub"])
