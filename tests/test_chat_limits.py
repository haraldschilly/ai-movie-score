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
    studio_chat.limits = limits.from_event(RAW, NOW)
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
