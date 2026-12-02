"""Login via Supabase Auth (Google + email/password). Security-critical: keep tests/test_auth.py green.

The browser signs in directly with Supabase and sends the access token as
`Authorization: Bearer <jwt>`. We verify it locally against the project's public JWKS keys:
no secret key on this server and no network call per request (keys are cached).

Env:
  SUPABASE_URL              https://<project>.supabase.co   (empty = login switched off)
  SUPABASE_PUBLISHABLE_KEY  sb_publishable_...  public, sent to the browser
  SUPABASE_JWKS_URL         optional, defaults to <SUPABASE_URL>/auth/v1/.well-known/jwks.json
  AUTH_REQUIRED             1 = classify endpoints need a signed-in user. 0 (default) = optional.

Never put SUPABASE_SECRET_KEY on this server: nothing here needs it.
"""
import os
import re
from urllib.parse import urlparse

import jwt
from fastapi import Header, HTTPException

_ALGORITHMS = ["ES256", "RS256"]  # Supabase asymmetric signing keys. HS256 is never accepted.
_jwks_client: jwt.PyJWKClient | None = None
_jwks_url_cached: str | None = None


def supabase_url() -> str:
    """Validated https origin of the Supabase project, or '' if unset/invalid."""
    raw = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    if not raw:
        return ""
    parsed = urlparse(raw)
    if parsed.scheme != "https" or not parsed.hostname or parsed.path or parsed.query or parsed.fragment:
        return ""
    if not re.fullmatch(r"[A-Za-z0-9.-]+", parsed.hostname):
        return ""
    return f"https://{parsed.netloc}"


def publishable_key() -> str:
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()
    # Refuse to ever hand a secret or service-role key to the browser.
    if not key or key.startswith("sb_secret_") or "service_role" in key:
        return ""
    return key if re.fullmatch(r"[A-Za-z0-9_.\-]+", key) else ""


def enabled() -> bool:
    return bool(supabase_url() and publishable_key())


def required() -> bool:
    return enabled() and os.getenv("AUTH_REQUIRED", "0") == "1"


def public_config() -> dict:
    """What the browser needs. Only public values."""
    if not enabled():
        return {"enabled": False, "required": False}
    return {"enabled": True, "required": required(), "url": supabase_url(), "key": publishable_key()}


def _jwks() -> jwt.PyJWKClient:
    global _jwks_client, _jwks_url_cached
    url = os.getenv("SUPABASE_JWKS_URL", "").strip() or f"{supabase_url()}/auth/v1/.well-known/jwks.json"
    if _jwks_client is None or url != _jwks_url_cached:
        _jwks_client = jwt.PyJWKClient(url, cache_keys=True, lifespan=600, timeout=5)
        _jwks_url_cached = url
    return _jwks_client


def verify(token: str) -> dict:
    """Return the token's claims, or raise HTTPException(401)."""
    try:
        key = _jwks().get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=_ALGORITHMS,
            audience="authenticated",
            issuer=f"{supabase_url()}/auth/v1",
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(status_code=503, detail="Login service unreachable. Try again.")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.",
                            headers={"WWW-Authenticate": "Bearer"})
    return claims


def current_user(authorization: str = Header(default="")) -> dict | None:
    """FastAPI dependency. None when login is optional and no token was sent."""
    if not enabled():
        return None
    token = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    if not token:
        if required():
            raise HTTPException(status_code=401, detail="Please sign in to classify products.",
                                headers={"WWW-Authenticate": "Bearer"})
        return None
    if len(token) > 4096:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    return verify(token)
