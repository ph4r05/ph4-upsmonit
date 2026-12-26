import asyncio

import pytest
from telegram.error import InvalidToken, TimedOut

from ph4upsmonit.ups import UpsMonit


def make_monit(monkeypatch, errors):
    """UpsMonit whose bot start raises the given errors in turn, then succeeds."""
    monit = UpsMonit()
    monit.bot_retry_delay = 0.01
    calls = []

    async def start():
        calls.append(monit.notifier_telegram.disabled)
        if errors:
            raise errors.pop(0)

    monkeypatch.setattr(monit, "start_bot_async", start)
    return monit, calls


def test_bot_start_is_retried_after_network_error(monkeypatch):
    monit, calls = make_monit(monkeypatch, [TimedOut(), TimedOut()])

    async def main():
        assert not await monit.try_start_bot()
        assert monit.notifier_telegram.disabled
        await asyncio.wait_for(monit.retry_start_bot(), timeout=5)

    asyncio.run(main())
    assert calls == [False, False, False]
    assert not monit.notifier_telegram.disabled


def test_invalid_token_is_not_retried(monkeypatch):
    monit, calls = make_monit(monkeypatch, [InvalidToken()])
    assert asyncio.run(monit.try_start_bot())
    assert monit.notifier_telegram.disabled
    assert len(calls) == 1


def test_bot_disabled_in_config_stays_disabled(monkeypatch):
    monit, calls = make_monit(monkeypatch, [])
    monit.notifier_telegram.disabled = True
    assert asyncio.run(monit.try_start_bot())
    assert monit.notifier_telegram.disabled
    assert calls == []


def test_crash_of_main_loop_stops_threads(monkeypatch):
    monit = UpsMonit()

    async def crash():
        raise RuntimeError("boom")

    monkeypatch.setattr("sys.argv", ["ph4-ups-mon"])
    monkeypatch.setattr(monit, "load_config", lambda: None)
    monkeypatch.setattr(monit, "main_async", crash)
    monit.main_loop = asyncio.new_event_loop()
    monkeypatch.setattr(asyncio, "get_event_loop", lambda: monit.main_loop)
    with pytest.raises(RuntimeError):
        monit.main()
    assert not monit.is_running
