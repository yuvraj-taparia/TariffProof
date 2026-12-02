"""HTTP-level security for the API. Security-critical: keep tests/test_security.py green.

- SECURITY_HEADERS: strict CSP (no inline script/style; the only third-party origin is the
  Supabase project in connect-src, when login is configured), no framing.
- BodySizeLimitMiddleware: rejects oversized bodies before they are parsed.
- RateLimiter: per-client sliding window, in memory.
- client_ip(): the key used for rate limiting.
"""
import os
import threading
import time
from collections import defaultdict, deque

def build_csp() -> str:
    """Strict CSP. The only extra origin ever allowed is the Supabase project, for login calls."""
    from api.auth import supabase_url  # local import: auth has no dependency on this module

    connect = "'self'" + (f" {supabase_url()}" if supabase_url() else "")
    return (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        f"connect-src {connect}; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
        "form-action 'self'"
    )


SECURITY_HEADERS = {
    "Content-Security-Policy": build_csp(),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=31536000",
}


def _proxy_hops() -> int:
    try:
        return max(1, min(5, int(os.getenv("TRUSTED_PROXY_HOPS", "1"))))
    except ValueError:
        return 1


def client_ip(request) -> str:
    """Rate-limit key. X-Forwarded-For is honoured only when TRUST_PROXY=1.

    A client can put anything at the left of X-Forwarded-For; each proxy only appends. So the
    trustworthy entry is the one our own proxy added: counted from the right, TRUSTED_PROXY_HOPS
    entries in (1 for one proxy; 2 on Render, where Cloudflare's edge is added after the client). Fake left-hand entries are ignored, so a
    client cannot dodge the rate limit by sending a new fake IP with every request.
    The hard protection for the API key is still MAX_SPEND_USD in agent/llm.py.
    """
    if os.getenv("TRUST_PROXY") == "1":
        # On Render, Cloudflare sits in front and overwrites CF-Connecting-IP with the real client
        # address, so that header cannot be forged through it. Set CLIENT_IP_HEADER to use it.
        header = os.getenv("CLIENT_IP_HEADER", "").strip().lower()
        if header:
            value = request.headers.get(header, "").strip()
            if value and "," not in value:
                return value[:64]
        hops = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
        if hops:
            return hops[-min(_proxy_hops(), len(hops))][:64]
    return request.client.host if request.client else "unknown"


class RateLimiter:
    """Sliding 60-second window per key."""

    def __init__(self, limit_per_min: int):
        self.limit = max(1, int(limit_per_min))
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > 10_000:  # memory guard against key flooding
                self._hits = defaultdict(deque, {k: q for k, q in self._hits.items() if q and now - q[-1] < 60})
            window = self._hits[key]
            while window and now - window[0] >= 60:
                window.popleft()
            if len(window) >= self.limit:
                return False
            window.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class _BodyTooLarge(Exception):
    pass


class BodySizeLimitMiddleware:
    """Pure ASGI middleware: 413 for bodies over max_bytes, declared or streamed."""

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = dict(scope.get("headers") or []).get(b"content-length")
        if declared is not None:
            try:
                too_big = int(declared) > self.max_bytes
            except ValueError:
                too_big = True
            if too_big:
                await self._reject(send)
                return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body") or b"")
                if received > self.max_bytes:
                    raise _BodyTooLarge()
            return message

        try:
            await self.app(scope, limited_receive, send)
        except _BodyTooLarge:
            await self._reject(send)

    @staticmethod
    async def _reject(send):
        body = b'{"detail":"Request body too large"}'
        headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
        headers += [(k.lower().encode(), v.encode()) for k, v in SECURITY_HEADERS.items()]
        await send({"type": "http.response.start", "status": 413, "headers": headers})
        await send({"type": "http.response.body", "body": body})
