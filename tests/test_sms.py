"""Texts: what they say, and finding out whether they arrived. Textbelt can't
be called from tests, so its replies are faked."""
from __future__ import annotations

import httpx
import pytest

from app.config import get_settings
from app.services import notify

PHONE = "5550000009"


@pytest.fixture()
def textbelt(db, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "sms_enabled", True)
    monkeypatch.setattr(s, "textbelt_key", "test")
    db.execute("DELETE FROM notifications WHERE channel = 'sms'")
    state = {"status": "SENDING", "checked": []}

    def fake_post(url, **kw):
        return httpx.Response(200, json={"success": True, "textId": "tb1"},
                              request=httpx.Request("POST", url))

    def fake_get(url, **kw):
        state["checked"].append(url)
        if state["status"] is None:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json={"success": True, "status": state["status"]},
                              request=httpx.Request("GET", url))

    monkeypatch.setattr(notify.httpx, "post", fake_post)
    monkeypatch.setattr(notify.httpx, "get", fake_get)
    yield state
    db.execute("DELETE FROM notifications WHERE channel = 'sms'")


def _row(db):
    return db.row("SELECT * FROM notifications WHERE recipient = ?", [PHONE])


def test_texts_carry_no_link():
    for body in (notify.picks_are_in_message(), notify.results_message()):
        assert "http" not in body
        assert ".com" not in body


@pytest.mark.parametrize("final", ["DELIVERED", "FAILED"])
def test_delivery_is_followed_to_a_final_status(db, textbelt, final):
    assert notify.send_sms(db, PHONE, "hi")
    assert _row(db)["provider_id"] == "tb1"
    assert _row(db)["delivery_status"] is None

    notify.check_deliveries(db)
    assert _row(db)["delivery_status"] == "SENDING"
    textbelt["status"] = final
    notify.check_deliveries(db)
    assert _row(db)["delivery_status"] == final

    notify.check_deliveries(db)                 # settled: not asked again
    assert textbelt["checked"] == ["https://textbelt.com/status/tb1"] * 2


def test_a_status_outage_is_retried(db, textbelt):
    notify.send_sms(db, PHONE, "hi")
    textbelt["status"] = None
    notify.check_deliveries(db)
    assert _row(db)["delivery_status"] is None
    textbelt["status"] = "DELIVERED"
    notify.check_deliveries(db)
    assert _row(db)["delivery_status"] == "DELIVERED"


def test_old_texts_are_not_chased_forever(db, textbelt):
    notify.send_sms(db, PHONE, "hi")
    db.execute("UPDATE notifications SET created_at = created_at - INTERVAL 2 DAY "
               "WHERE recipient = ?", [PHONE])
    notify.check_deliveries(db)
    assert textbelt["checked"] == []
