"""Checkout: the service only ever hands out Stripe Payment Links, and only valid ones."""
import pytest
from fastapi.testclient import TestClient

from api.main import app, pay_link

client = TestClient(app)


def links() -> dict:
    return {plan["id"]: plan["checkout_url"] for plan in client.get("/api/plans").json()["plans"]}


def test_no_links_configured_means_no_checkout(monkeypatch):
    monkeypatch.delenv("PAY_LINK_STARTER", raising=False)
    monkeypatch.delenv("PAY_LINK_GROWTH", raising=False)
    assert links() == {"starter": None, "growth": None}


def test_valid_stripe_link_is_returned(monkeypatch):
    monkeypatch.setenv("PAY_LINK_STARTER", " https://buy.stripe.com/test_abc123XYZ ")
    monkeypatch.delenv("PAY_LINK_GROWTH", raising=False)
    assert links() == {"starter": "https://buy.stripe.com/test_abc123XYZ", "growth": None}


@pytest.mark.parametrize("value", [
    "https://evil.example/pay",
    "http://buy.stripe.com/abc",
    "https://buy.stripe.com.evil.example/abc",
    "https://buy.stripe.com/abc?next=https://evil.example",
    "https://buy.stripe.com/abc\nhttps://evil.example",
    "https://user@buy.stripe.com/abc",
    "javascript:alert(1)",
    "https://buy.stripe.com/",
    "sk_live_not_a_link",
])
def test_anything_else_is_ignored(monkeypatch, value):
    monkeypatch.setenv("PAY_LINK_STARTER", value)
    assert pay_link("starter") is None
    assert links()["starter"] is None


def test_plans_response_never_contains_secrets(monkeypatch):
    monkeypatch.setenv("NEBIUS_API_KEY", "secret-value-123")
    assert "secret-value-123" not in client.get("/api/plans").text
