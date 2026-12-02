"""Tests for photo classification and the hardened rate-limit key."""
import base64
import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from agent import llm, vision
from api.main import app, classify_limiter, photo_limiter
from api.security import client_ip

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 200


def data_url(raw: bytes, mime: str = "image/jpeg") -> str:
    return f"data:{mime};base64," + base64.b64encode(raw).decode()


@pytest.fixture()
def client():
    photo_limiter.reset()
    classify_limiter.reset()
    return TestClient(app)


# ---------- image validation ----------

@pytest.mark.parametrize("raw,mime", [(JPEG, "image/jpeg"), (PNG, "image/png"), (WEBP, "image/webp")])
def test_supported_images_pass(raw, mime):
    assert vision.normalise_image(data_url(raw, mime)).startswith(f"data:{mime};base64,")


@pytest.mark.parametrize("bad", [
    "not a data url",
    "data:image/jpeg;base64",                                    # no payload
    "data:image/svg+xml;base64," + base64.b64encode(b"<svg/>").decode(),  # SVG can carry script
    "data:text/html;base64," + base64.b64encode(b"<script>").decode(),
    "data:image/jpeg;base64,!!!not-base64!!!",
    data_url(PNG, "image/jpeg"),                                  # declared type does not match bytes
    data_url(b"GIF89a" + b"\x00" * 50, "image/jpeg"),             # unsupported format
    data_url(b"\xff\xd8\xff" + b"\x00" * (vision.MAX_IMAGE_BYTES + 1)),  # too large
])
def test_bad_images_rejected(bad):
    with pytest.raises(vision.BadImage):
        vision.normalise_image(bad)


# ---------- endpoint ----------

def test_photo_mock_mode_returns_contract_valid_result(client):
    response = client.post("/api/classify-photo", json={"image": data_url(JPEG)})
    assert response.status_code == 200
    body = response.json()
    assert body["description"].startswith("MOCK DATA")
    assert body["result"]["mode"] == "mock"
    assert body["result"]["code6"] == "621040"


def test_photo_bad_image_is_422_without_echo(client):
    payload = "data:image/jpeg;base64," + base64.b64encode(b"<script>alert(1)</script>").decode()
    response = client.post("/api/classify-photo", json={"image": payload})
    assert response.status_code == 422
    assert "script" not in response.text


def test_photo_unknown_fields_rejected(client):
    response = client.post("/api/classify-photo", json={"image": data_url(JPEG), "model": "x"})
    assert response.status_code == 422


def test_photo_rate_limit(client):
    codes = [client.post("/api/classify-photo", json={"image": data_url(JPEG)}).status_code for _ in range(8)]
    assert 429 in codes


def test_photo_get_not_allowed(client):
    assert client.get("/api/classify-photo").status_code in (404, 405)


# ---------- live path with a fake vision model ----------

def _fake_chat(content):
    def chat(messages, **kwargs):
        image_part = messages[1]["content"][1]
        assert image_part["image_url"]["url"].startswith("data:image/jpeg;base64,")
        return SimpleNamespace(content=content), 0.0004
    return chat


def test_live_vision_output_is_cleaned_and_capped(monkeypatch):
    monkeypatch.setattr(vision, "mode", lambda: "live")
    long_text = "Steel water bottle​ for drinking. " + "x" * 2000
    monkeypatch.setattr(llm, "chat", _fake_chat(json.dumps({"is_product": True, "description": long_text})))
    description, cost = vision.describe(data_url(JPEG))
    assert "​" not in description
    assert len(description) <= vision.MAX_DESCRIPTION
    assert cost == 0.0004


@pytest.mark.parametrize("content", [
    json.dumps({"is_product": False, "description": "a person"}),
    json.dumps({"is_product": "yes", "description": "jacket"}),
    "not json at all",
    json.dumps(["list", "not", "object"]),
    json.dumps({"is_product": True, "description": ""}),
])
def test_live_vision_unusable_output_gives_none(monkeypatch, content):
    monkeypatch.setattr(vision, "mode", lambda: "live")
    monkeypatch.setattr(llm, "chat", _fake_chat(content))
    description, _ = vision.describe(data_url(JPEG))
    assert description is None


def test_live_vision_model_error_gives_none(monkeypatch):
    monkeypatch.setattr(vision, "mode", lambda: "live")

    def boom(*args, **kwargs):
        raise TimeoutError("slow")
    monkeypatch.setattr(llm, "chat", boom)
    assert vision.describe(data_url(JPEG)) == (None, 0.0)


def test_live_vision_budget_exceeded_propagates(monkeypatch):
    monkeypatch.setattr(vision, "mode", lambda: "live")

    def broke(*args, **kwargs):
        raise llm.BudgetExceeded("cap")
    monkeypatch.setattr(llm, "chat", broke)
    with pytest.raises(llm.BudgetExceeded):
        vision.describe(data_url(JPEG))


def test_no_product_in_photo_becomes_review(client, monkeypatch):
    monkeypatch.setattr(vision, "describe", lambda image: (None, 0.0))
    body = client.post("/api/classify-photo", json={"image": data_url(JPEG)}).json()
    assert body["description"] is None
    assert body["result"]["abstain"] is True
    assert body["result"]["code6"] is None


# ---------- rate-limit key ----------

def _request(xff: str | None, peer: str = "10.0.0.1"):
    headers = {"x-forwarded-for": xff} if xff is not None else {}
    return SimpleNamespace(headers=headers, client=SimpleNamespace(host=peer))


def test_client_ip_ignores_forwarded_header_without_trust(monkeypatch):
    monkeypatch.delenv("TRUST_PROXY", raising=False)
    assert client_ip(_request("1.2.3.4")) == "10.0.0.1"


def test_client_ip_uses_entry_added_by_our_proxy(monkeypatch):
    monkeypatch.setenv("TRUST_PROXY", "1")
    monkeypatch.delenv("TRUSTED_PROXY_HOPS", raising=False)
    # The client forged the first two entries; Render appended the real address last.
    assert client_ip(_request("6.6.6.6, 7.7.7.7, 203.0.113.9")) == "203.0.113.9"
    assert client_ip(_request("9.9.9.9, 203.0.113.9")) == client_ip(_request("8.8.8.8, 203.0.113.9"))


def test_client_ip_proxy_hops(monkeypatch):
    monkeypatch.setenv("TRUST_PROXY", "1")
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "2")
    assert client_ip(_request("6.6.6.6, 203.0.113.9, 10.1.1.1")) == "203.0.113.9"
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "nonsense")
    assert client_ip(_request("6.6.6.6, 203.0.113.9")) == "203.0.113.9"


def test_client_ip_empty_header_falls_back(monkeypatch):
    monkeypatch.setenv("TRUST_PROXY", "1")
    assert client_ip(_request(" , ")) == "10.0.0.1"


def test_client_ip_cloudflare_header_on_render(monkeypatch):
    monkeypatch.setenv("TRUST_PROXY", "1")
    monkeypatch.setenv("CLIENT_IP_HEADER", "cf-connecting-ip")
    request = _request("6.6.6.6, 203.0.113.9, 104.22.17.40")
    request.headers["cf-connecting-ip"] = "203.0.113.9"
    assert client_ip(request) == "203.0.113.9"
    # header missing or a forged list: fall back to the X-Forwarded-For hop rule
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "2")
    request.headers["cf-connecting-ip"] = "1.1.1.1, 2.2.2.2"
    assert client_ip(request) == "203.0.113.9"
    del request.headers["cf-connecting-ip"]
    assert client_ip(request) == "203.0.113.9"
