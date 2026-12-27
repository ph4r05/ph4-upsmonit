from types import SimpleNamespace

import pytest

from ph4upsmonit import ups as ups_module
from ph4upsmonit.ups import UpsMonit


@pytest.fixture
def monit(monkeypatch):
    monit = UpsMonit()
    monit.args = SimpleNamespace(json_log=None)
    monit.ups_name = ["a", "b"]
    monit.clock = 1_000_000.0
    monit.states = {"a": "OL", "b": "OL"}
    monit.fetches, monit.sent, monit.emails = [], [], []

    def fetch(name):
        monit.fetches.append(name)
        if monit.states[name] is None:
            raise TimeoutError("timed out")
        return {"ups.status": monit.states[name]}

    monkeypatch.setattr(ups_module.time, "time", lambda: monit.clock)
    monkeypatch.setattr(monit, "fetch_ups_state", fetch)
    monkeypatch.setattr(monit, "send_telegram_notif_with_edit_on_main", lambda msg, key: monit.sent.append(msg))
    monkeypatch.setattr(monit, "notify_via_email_async", lambda msg, subject: monit.emails.append(msg))
    return monit


def check(monit, after=2):
    monit.clock += after
    for name in monit.ups_name:
        monit._ups_status_check_internal(name)


def test_one_alert_and_one_message_when_back(monit):
    check(monit)
    monit.sent.clear()
    monit.emails.clear()

    monit.states["b"] = None
    for _ in range(59):
        check(monit)
    assert monit.sent == []
    for _ in range(100):
        check(monit)
    assert len(monit.sent) == len(monit.emails) == 1
    assert monit.sent[0].startswith(
        "❌ b - NO DATA from the UPS for 2 min\nError: timed out\nLast known state: ✅ on mains"
    )

    monit.states["b"] = "OL"
    check(monit)
    check(monit)
    assert len(monit.sent) == len(monit.emails) == 2
    assert monit.sent[1].startswith("📶 b: data is back after 5 min\n\n✅ b - on mains")


def test_short_dropout_is_silent(monit):
    check(monit)
    monit.sent.clear()
    monit.states["b"] = None
    check(monit, after=60)
    monit.states["b"] = "OL"
    check(monit, after=30)
    monit.states["b"] = None
    check(monit, after=100)
    assert monit.sent == []


def test_other_state_when_back_is_one_message(monit):
    check(monit)
    monit.states["b"] = None
    check(monit, after=130)
    monit.sent.clear()
    monit.states["b"] = "OB DISCHRG"
    check(monit)
    assert len(monit.sent) == 1
    assert "data is back" in monit.sent[0] and "🔋 b - ON BATTERY" in monit.sent[0]


def test_no_data_since_the_start(monit):
    monit.states["b"] = None
    check(monit)
    check(monit, after=130)
    assert [x for x in monit.sent if "NO DATA" in x][0].count("Last known state") == 0


def test_switched_off(monit):
    monit.no_data_alert = 0
    monit.states["b"] = None
    check(monit)
    check(monit, after=10_000)
    assert not any("NO DATA" in x for x in monit.sent)


def test_silent_ups_is_asked_once_per_check(monit):
    check(monit)
    monit.states["b"] = None
    check(monit)
    monit.fetches.clear()
    check(monit)
    assert monit.fetches == ["a", "b"]
