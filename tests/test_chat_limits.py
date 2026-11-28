"""Claude-Kontingent im Studio-Chat (studio/limits.py and the pause in chat.py)."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from filmmusik.studio import chat, limits

NOW = 1_800_000_000.0
# what the CLI really sends (RateLimitInfo.raw), from a run with a Max subscription
RAW = {
    "status": "allowed", "resetsAt": NOW + 3600, "rateLimitType": "five_hour",
    "overageStatus": "rejected", "isUsingOverage": False,
    "unifiedWindows": {
        "five_hour": {"utilization": 0.03, "resetsAt": NOW + 3600, "status": "allowed"},
        "seven_day": {"utilization": 0.80, "resetsAt": NOW + 4 * 86400, "status": "allowed"},
    },
}


def test_reads_both_windows() -> None:
    got = limits.from_event(RAW, NOW)
    assert got["at"] == NOW
    assert got["windows"]["five_hour"] == {"used": 0.03, "resets_at": int(NOW + 3600), "status": "allowed"}
    assert got["windows"]["seven_day"]["used"] == 0.80


def test_older_cli_with_one_window_only() -> None:
    got = limits.from_event({"status": "allowed_warning", "rateLimitType": "seven_day", "utilization": 0.9,
                             "resetsAt": NOW + 10}, NOW)
    assert list(got["windows"]) == ["seven_day"]


@pytest.mark.parametrize("raw", [{}, {"status": "allowed"}, {"unifiedWindows": {"five_hour": {"utilization": "viel"}}},
                                 {"unifiedWindows": {"overage": {"utilization": 0.5}}}, {"unifiedWindows": []}])
def test_odd_events_give_no_windows(raw: dict[str, Any]) -> None:
    assert limits.from_event(raw, NOW)["windows"] == {}


def test_merge_keeps_windows_the_new_event_does_not_name() -> None:
    old = limits.from_event(RAW, NOW)
    new = limits.from_event({"rateLimitType": "five_hour", "utilization": 0.5, "resetsAt": NOW + 3600}, NOW + 60)
    got = limits.merge(old, new)
    assert got["windows"]["five_hour"]["used"] == 0.5 and got["windows"]["seven_day"]["used"] == 0.80
    assert got["at"] == NOW + 60


def test_pause_when_the_reserve_is_reached() -> None:
    lim = limits.from_event(RAW, NOW)
    assert limits.pause(lim, 25, NOW) == {"window": "seven_day", "until": int(NOW + 4 * 86400), "used": 0.80}
    assert limits.pause(lim, 15, NOW) is None   # 80 % < 85 %
    assert limits.pause(lim, 0, NOW) is None    # no reserve: only Anthropic's own limit


def test_rejected_always_pauses() -> None:
    lim = limits.from_event({"unifiedWindows": {"five_hour": {"utilization": 1.0, "resetsAt": NOW + 60,
                                                              "status": "rejected"}}}, NOW)
    assert limits.pause(lim, 0, NOW)["window"] == "five_hour"


def test_a_window_that_started_over_does_not_count() -> None:
    lim = limits.from_event(RAW, NOW)
    assert limits.pause(lim, 25, NOW + 5 * 86400) is None


def test_the_longest_pause_wins() -> None:
    raw = {"unifiedWindows": {"five_hour": {"utilization": 0.9, "resetsAt": NOW + 3600},
                              "seven_day": {"utilization": 0.95, "resetsAt": NOW + 86400}}}
    assert limits.pause(limits.from_event(raw, NOW), 25, NOW)["window"] == "seven_day"


def test_reserve_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for value, want in (("", 25), ("10", 10), ("0", 0), ("-5", 0), ("99", 90), ("viel", 25)):
        monkeypatch.setenv("STUDIO_RESERVE", value)
        assert limits.reserve() == want
    monkeypatch.delenv("STUDIO_RESERVE")
    assert limits.reserve() == limits.DEFAULT_RESERVE


def test_when_reads_like_a_person() -> None:
    now = datetime(2026, 11, 30, 10, 0).timestamp()  # a Monday
    assert limits.when(int(datetime(2026, 11, 30, 17, 5).timestamp()), now) == "um 17:05"
    assert limits.when(int((datetime(2026, 11, 30, 9, 0) + timedelta(days=1)).timestamp()), now) == "morgen um 9:00"
    assert limits.when(int(datetime(2026, 12, 3, 9, 0).timestamp()), now) == "am Donnerstag um 9:00"


# --- the chat itself ---------------------------------------------------------------------


class _Hub:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    def publish(self, msg: dict[str, Any]) -> None:
        self.sent.append(msg)


class _Studio:
    def __init__(self) -> None:
        self.hub = _Hub()
        self.status: dict[str, Any] = {}


@pytest.fixture
def studio_chat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> chat.Chat:
    monkeypatch.setattr(chat, "HISTORY", tmp_path / "chat.json")
    monkeypatch.delenv("STUDIO_RESERVE", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)  # a developer's own key must not change the tests
    return chat.Chat(_Studio())


def test_paused_chat_does_not_call_claude(studio_chat: chat.Chat) -> None:
    now = time.time()
    studio_chat.limits = limits.from_event(
        {"unifiedWindows": {"seven_day": {"utilization": 0.81, "resetsAt": now + 86400}}}, now)
    asyncio.run(studio_chat.handle({"type": "chat.send", "text": "Mach es schneller"}))
    assert studio_chat.task is None                      # no turn started, nothing used
    roles = [e["role"] for e in studio_chat.history]
    assert roles == ["user", "error"]
    assert "Pause" in studio_chat.history[-1]["text"] and "Erwachsenen" in studio_chat.history[-1]["text"]
    assert studio_chat.state()["paused"]["window"] == "seven_day"


def test_limits_survive_a_restart(studio_chat: chat.Chat) -> None:
    studio_chat.limits = limits.from_event(RAW_NOW(), time.time())
    studio_chat.model_name, studio_chat.key_source = "claude-opus-5-5", "none"
    studio_chat._save()
    again = chat.Chat(studio_chat.studio)
    assert again.limits == studio_chat.limits
    assert again.state()["model_name"] == "claude-opus-5-5" and again.state()["key_source"] == "none"


def test_new_conversation_keeps_the_quota(studio_chat: chat.Chat) -> None:
    """The quota belongs to the Claude account, not to one conversation."""
    studio_chat.limits = limits.from_event(RAW, NOW)
    asyncio.run(studio_chat.handle({"type": "chat.reset"}))
    assert studio_chat.limits["windows"]


# --- review of #17 -------------------------------------------------------------------------


def test_a_window_without_reset_time_does_not_pause_forever() -> None:
    lim = limits.from_event({"unifiedWindows": {"seven_day": {"utilization": 0.8}}}, NOW)
    until = lim["windows"]["seven_day"]["resets_at"]
    assert until == NOW + 7 * 86400
    assert limits.pause(lim, 25, NOW)["until"] == until
    assert limits.pause(lim, 25, until + 1) is None
    five = limits.from_event({"unifiedWindows": {"five_hour": {"utilization": 0.8}}}, NOW)
    assert five["windows"]["five_hour"]["resets_at"] == NOW + 5 * 3600


def test_hand_edited_windows_neither_crash_nor_lock() -> None:
    for lim in ({"windows": {"five_hour": {"used": 0.9}}, "at": NOW},          # no reset time
                {"windows": {"five_hour": {"resets_at": NOW + 60}}, "at": NOW},  # no number
                {"windows": {"five_hour": "kaputt"}}, {"windows": []}, [], None):
        p = limits.pause(lim, 25, NOW + 6 * 3600)
        assert p is None, lim


def test_rejected_without_a_number_still_pauses() -> None:
    lim = limits.from_event({"status": "rejected", "rateLimitType": "five_hour", "resetsAt": NOW + 60}, NOW)
    assert lim["windows"]["five_hour"]["used"] == 1.0
    assert limits.pause(lim, 0, NOW)["window"] == "five_hour"


@pytest.mark.parametrize(("used", "reserve", "paused"), [(0.745, 25, True), (0.744, 25, False),
                                                         (0.29, 71, True), (0.75, 25, True)])
def test_pause_uses_the_percent_the_studio_shows(used: float, reserve: int, paused: bool) -> None:
    lim = limits.from_event({"unifiedWindows": {"five_hour": {"utilization": used, "resetsAt": NOW + 60}}}, NOW)
    assert (limits.pause(lim, reserve, NOW) is not None) is paused


def test_api_key_has_no_windows_and_no_pause(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Old Abo numbers in chat.json must not lock a chat that now pays with an API key."""
    monkeypatch.setattr(chat, "HISTORY", tmp_path / "chat.json")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    first = chat.Chat(_Studio())
    first.limits = limits.from_event({"unifiedWindows": {"seven_day": {"utilization": 0.99,
                                                                       "resetsAt": time.time() + 86400}}}, time.time())
    first.key_source = "none"
    first._save()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    again = chat.Chat(_Studio())
    assert again.limits == {} and again.state()["paused"] is None and again.state()["api_key"] is True


# --- a whole turn with a stand-in for the SDK client -----------------------------------------


class _FakeClient:
    made: list[_FakeClient] = []
    fail_connect = False

    def __init__(self, options: Any) -> None:
        self.resume = options.resume
        self.queries: list[str] = []
        self.closed = False
        _FakeClient.made.append(self)

    async def connect(self) -> None:
        if _FakeClient.fail_connect:
            raise RuntimeError("CLI startet nicht")

    async def disconnect(self) -> None:
        self.closed = True

    async def query(self, prompt: str) -> None:
        self.queries.append(prompt)

    async def receive_response(self):  # noqa: ANN201
        from claude_agent_sdk import RateLimitEvent, RateLimitInfo, ResultMessage, SystemMessage

        yield SystemMessage("init", {"session_id": "s1", "model": "claude-opus-5-5", "apiKeySource": "none"})
        # like the CLI: a report only after the first request of the first connection; the
        # refreshed connection stays silent, so only the STALE throttle stops a refresh per turn
        if self is _FakeClient.made[0] and len(self.queries) == 1:
            yield RateLimitEvent(RateLimitInfo(status="allowed", raw=RAW_NOW()), uuid="u", session_id="s1")
        yield ResultMessage("success", 10, 10, False, 1, "s1", total_cost_usd=0.01)


def RAW_NOW() -> dict[str, Any]:  # noqa: N802
    now = time.time()
    return {"unifiedWindows": {"five_hour": {"utilization": 0.12, "resetsAt": now + 3600, "status": "allowed"},
                               "seven_day": {"utilization": 0.3, "resetsAt": now + 86400, "status": "allowed"}}}


@pytest.fixture
def fake_sdk(monkeypatch: pytest.MonkeyPatch) -> type[_FakeClient]:
    _FakeClient.made = []
    _FakeClient.fail_connect = False
    monkeypatch.setattr(chat, "ClaudeSDKClient", _FakeClient)
    return _FakeClient


def test_a_turn_records_model_login_and_usage(studio_chat: chat.Chat, fake_sdk: type[_FakeClient]) -> None:
    asyncio.run(studio_chat._turn("hallo"))
    st = studio_chat.state()
    assert st["model_name"] == "claude-opus-5-5" and st["key_source"] == "none" and st["api_key"] is False
    assert st["limits"]["windows"]["five_hour"]["used"] == 0.12
    assert any(m["type"] == "chat_state" and m["chat"]["limits"] for m in studio_chat.hub.sent)


def test_stale_usage_brings_a_second_connection_to_the_same_session(
        studio_chat: chat.Chat, fake_sdk: type[_FakeClient]) -> None:
    async def go() -> None:
        await studio_chat._turn("eins")
        studio_chat.limits["at"] -= limits.STALE + 1          # ten minutes later
        await studio_chat._turn("zwei")
        await studio_chat._turn("drei")  # still no new report, but just refreshed: no third connection
    asyncio.run(go())
    assert len(fake_sdk.made) == 2
    first, second = fake_sdk.made
    assert first.closed and second.resume == "s1"          # same conversation, old one closed
    assert first.queries == ["eins"] and second.queries == ["zwei", "drei"]


def test_failed_refresh_keeps_the_conversation(studio_chat: chat.Chat, fake_sdk: type[_FakeClient]) -> None:
    async def go() -> None:
        await studio_chat._turn("eins")
        studio_chat.limits["at"] -= limits.STALE + 1
        fake_sdk.fail_connect = True
        await studio_chat._turn("zwei")
    asyncio.run(go())
    first = fake_sdk.made[0]
    assert studio_chat.session_id == "s1" and studio_chat.client is first and not first.closed
    assert first.queries == ["eins", "zwei"]


# --- second review of #17 ---------------------------------------------------------------------


def test_only_five_hours_and_week_count() -> None:
    """Per-model weekly buckets (e.g. seven_day_overage_included) are ignored on purpose."""
    lim = limits.from_event({"unifiedWindows": {
        "five_hour": {"utilization": 0.1, "resetsAt": NOW + 60},
        "seven_day_overage_included": {"utilization": 0.99, "resetsAt": NOW + 86400},
        "seven_day_opus": {"utilization": 0.99, "resetsAt": NOW + 86400}}}, NOW)
    assert set(lim["windows"]) == {"five_hour"}
    assert limits.pause(lim, 25, NOW) is None


def test_top_level_rejected_counts_with_unified_windows() -> None:
    raw = {"status": "rejected", "rateLimitType": "five_hour", "resetsAt": NOW + 600,
           "unifiedWindows": {"five_hour": {"utilization": 0.4, "resetsAt": NOW + 600}}}
    p = limits.pause(limits.from_event(raw, NOW), 0, NOW)
    assert p == {"window": "five_hour", "until": int(NOW + 600), "used": 0.4}


@pytest.mark.parametrize("saved", ["x", [], {"windows": [1]}, {"windows": {"five_hour": {"used": "viel"}}},
                                   {"windows": {"five_hour": {"used": 0.9}}, "at": "gestern"},
                                   {"windows": {"five_hour": {"used": 0.9}}},
                                   {"windows": {"five_hour": {"used": float("nan"), "resets_at": 2e9}}},
                                   {"windows": {"five_hour": {"used": 0.9, "resets_at": float("inf")}}},
                                   {"windows": {"five_hour": {"used": 0.9, "resets_at": 1e300}}},
                                   {"windows": {"five_hour": {"used": 1e307, "resets_at": 2e9}}},
                                   {"windows": {"five_hour": {"used": 10**400, "resets_at": 10**400}}, "at": 10**400}])
def test_broken_saved_limits_do_not_break_a_turn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                 fake_sdk: type[_FakeClient], saved: Any) -> None:
    import json

    monkeypatch.setattr(chat, "HISTORY", tmp_path / "chat.json")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    (tmp_path / "chat.json").write_text(json.dumps({"limits": saved}), encoding="utf-8")
    c = chat.Chat(_Studio())
    assert c.state()["paused"] is None  # the junk neither locks the chat …
    asyncio.run(c.handle({"type": "chat.send", "text": "hallo"}))
    assert c.task is not None           # … nor stops a message from going out
    asyncio.run(c._turn("hallo"))
    assert not [e for e in c.history if e["role"] == "error"]
    assert c.limits["windows"]["five_hour"]["used"] == 0.12  # the fresh report replaced the junk


def test_a_saved_api_key_does_not_skip_the_pause(studio_chat: chat.Chat) -> None:
    """Back from an API key to the Abo: what chat.json says about the key does not open the gate."""
    now = time.time()
    studio_chat.key_source = "ANTHROPIC_API_KEY"
    studio_chat.limits = limits.from_event({"unifiedWindows": {"five_hour": {"utilization": 0.9,
                                                                             "resetsAt": now + 600}}}, now)
    assert studio_chat.state()["paused"]["window"] == "five_hour"


def test_stop_while_reconnecting_sends_nothing(studio_chat: chat.Chat, fake_sdk: type[_FakeClient],
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> None:
        await studio_chat._turn("eins")
        studio_chat.limits["at"] -= limits.STALE + 1
        real_connect = _FakeClient.connect

        async def slow_connect(self: _FakeClient) -> None:
            await asyncio.sleep(0.05)
            await real_connect(self)

        monkeypatch.setattr(_FakeClient, "connect", slow_connect)
        turn = asyncio.create_task(studio_chat._turn("zwei"))
        await asyncio.sleep(0.01)                      # the turn is now waiting for the new connection
        await studio_chat.handle({"type": "chat.stop"})
        await turn
    asyncio.run(go())
    assert all("zwei" not in c.queries for c in fake_sdk.made)
    assert studio_chat.busy is False
    assert studio_chat.history[-1]["text"] == "Gestoppt."


def test_top_level_reset_time_wins_over_the_guess() -> None:
    raw = {"status": "rejected", "rateLimitType": "five_hour", "resetsAt": NOW + 600,
           "unifiedWindows": {"five_hour": {"utilization": 0.4}}}
    assert limits.from_event(raw, NOW)["windows"]["five_hour"]["resets_at"] == int(NOW + 600)


def test_window_without_any_time_never_pauses() -> None:
    assert limits.pause({"windows": {"five_hour": {"used": 0.99}}}, 25, NOW) is None


@pytest.mark.parametrize("raw", [{"rateLimitType": ["five_hour"], "status": "rejected"},
                                 {"unifiedWindows": {"five_hour": {"utilization": 10**400, "resetsAt": 10**400}}},
                                 {"unifiedWindows": {"five_hour": {"utilization": 1e307, "resetsAt": NOW + 60}}}])
def test_absurd_events_do_not_raise(raw: dict[str, Any]) -> None:
    lim = limits.from_event(raw, NOW)
    limits.pause(lim, 25, NOW)
    limits.pause(limits.clean(lim), 25, NOW)


def test_a_reset_far_in_the_future_is_not_believed() -> None:
    lim = limits.from_event({"unifiedWindows": {"seven_day": {"utilization": 0.9, "resetsAt": NOW + 30 * 86400}}}, NOW)
    assert lim["windows"]["seven_day"]["resets_at"] == NOW + 7 * 86400
    assert limits.clean({"windows": {"seven_day": {"used": 0.9, "resets_at": time.time() + 30 * 86400}}}) == {}
