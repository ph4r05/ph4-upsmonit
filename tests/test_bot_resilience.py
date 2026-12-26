import asyncio

import pytest

from ph4upsmonit.ups import UpsMonit


def test_crash_of_main_loop_stops_threads(monkeypatch):
    monit = UpsMonit()

    async def crash():
        raise RuntimeError("boom")

    monkeypatch.setattr("sys.argv", ["test"])
    monkeypatch.setattr(monit, "load_config", lambda: None)
    monkeypatch.setattr(monit, "main_async", crash)
    monit.main_loop = asyncio.new_event_loop()
    monkeypatch.setattr(asyncio, "get_event_loop", lambda: monit.main_loop)
    with pytest.raises(RuntimeError):
        monit.main()
    assert not monit.is_running


def test_muted_telegram_sends_nothing(monkeypatch):
    monit = UpsMonit()
    sent = []
    monkeypatch.setattr(monit, "send_telegram_notif_with_edit", lambda *args: args)
    monkeypatch.setattr(monit.asyncWorker, "enqueue_on_main", lambda task, loop: sent.append(task))

    monit.mute_telegram.mute("10m")
    monit.send_telegram_notif_with_edit_on_main("msg", "key")
    assert sent == []

    monit.mute_telegram.unmute()
    monit.send_telegram_notif_with_edit_on_main("msg", "key")
    assert sent == [("msg", "key")]
