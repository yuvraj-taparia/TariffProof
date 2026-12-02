"""Login tests (api/auth.py). Uses a local fake JWKS server, so no Supabase project or network needed."""
import http.server
import json
import threading
import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from jwt.algorithms import ECAlgorithm

from api import auth
from api.main import app, batch_limiter, classify_limiter
from api.security import build_csp

URL = "https://example-project.supabase.co"
KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())


@pytest.fixture(scope="module")
def jwks_url():
    jwk = json.loads(ECAlgorithm.to_jwk(KEY.public_key()))
    jwk.update(kid="test-key", alg="ES256", use="sig")
    body = json.dumps({"keys": [jwk]}).encode()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/jwks.json"
    server.shutdown()


@pytest.fixture()
def login_on(monkeypatch, jwks_url):
    monkeypatch.setenv("SUPABASE_URL", URL)
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test123")
    monkeypatch.setenv("SUPABASE_JWKS_URL", jwks_url)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("AUTH_REQUIRED", "1")
    classify_limiter.reset()
    batch_limiter.reset()


@pytest.fixture()
def client():
    return TestClient(app)


def token(key=KEY, **override):
    claims = {"sub": "user-1", "email": "shop@example.com", "aud": "authenticated",
              "iss": f"{URL}/auth/v1", "exp": int(time.time()) + 3600,
              "app_metadata": {"provider": "google"}}
    claims.update(override)
    return jwt.encode(claims, key, algorithm="ES256", headers={"kid": "test-key"})


def bearer(t):
    return {"Authorization": f"Bearer {t}"}


# ---------- login switched off (default) ----------

def test_login_off_by_default(client, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    assert client.get("/api/auth-config").json() == {"enabled": False, "required": False}
    assert client.post("/api/classify", json={"description": "Bluetooth headphones"}).status_code == 200


def test_optional_login_lets_guests_classify(client, login_on, monkeypatch):
    monkeypatch.setenv("AUTH_REQUIRED", "0")
    assert client.post("/api/classify", json={"description": "Bluetooth headphones"}).status_code == 200


# ---------- login required ----------

def test_config_exposes_only_public_values(client, login_on):
    assert client.get("/api/auth-config").json() == {
        "enabled": True, "required": True, "url": URL, "key": "sb_publishable_test123"}


@pytest.mark.parametrize("bad", ["sb_secret_abc", "eyJ.service_role.x", "key with spaces"])
def test_secret_keys_never_sent_to_browser(monkeypatch, bad):
    monkeypatch.setenv("SUPABASE_URL", URL)
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", bad)
    assert auth.public_config() == {"enabled": False, "required": False}


@pytest.mark.parametrize("bad", ["http://example.supabase.co", "https://x.co/path", "javascript:alert(1)",
                                 "https://a.co; script-src *"])
def test_bad_supabase_url_rejected(monkeypatch, bad):
    monkeypatch.setenv("SUPABASE_URL", bad)
    assert auth.supabase_url() == ""
    assert "connect-src 'self';" in build_csp()


def test_csp_allows_only_supabase_origin(login_on):
    csp = build_csp()
    assert f"connect-src 'self' {URL};" in csp
    assert "unsafe-inline" not in csp and "script-src 'self';" in csp


def test_valid_token(client, login_on):
    response = client.get("/api/me", headers=bearer(token()))
    assert response.json() == {"signed_in": True, "email": "shop@example.com", "provider": "google"}
    assert client.post("/api/classify", json={"description": "Bluetooth headphones"},
                       headers=bearer(token())).status_code == 200


def test_no_token_is_401(client, login_on):
    for path, body in [("/api/classify", {"description": "x shirt"}),
                       ("/api/batch", {"items": [{"description": "x shirt"}]})]:
        response = client.post(path, json=body)
        assert response.status_code == 401
        assert response.json()["detail"] == "Please sign in to classify products."


@pytest.mark.parametrize("bad_token", [
    token(exp=int(time.time()) - 10),           # expired
    token(aud="anon"),                          # wrong audience
    token(iss="https://evil.supabase.co/auth/v1"),  # other project
    token(key=OTHER_KEY),                       # forged signature
    jwt.encode({"sub": "x", "aud": "authenticated", "iss": f"{URL}/auth/v1",
                "exp": int(time.time()) + 60}, "guessed-secret-that-is-long-enough-for-hs256", algorithm="HS256",
               headers={"kid": "test-key"}),    # HS256 downgrade
    "not-a-jwt",
    "x" * 5000,
])
def test_bad_tokens_rejected(client, login_on, bad_token):
    response = client.post("/api/classify", json={"description": "Bluetooth headphones"}, headers=bearer(bad_token))
    assert response.status_code == 401
    assert "Bearer" in response.headers.get("www-authenticate", "") or len(bad_token) > 4096
