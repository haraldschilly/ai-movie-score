"""Claude-Kontingent im Studio-Chat.

Mit Claude-Abo (Pro/Max) gibt es zwei Grenzen: ein 5-Stunden-Fenster und ein Wochenlimit.
Das Agent SDK meldet nach einer Anfrage, wie viel davon verbraucht ist (`RateLimitEvent`,
im Rohfeld `unifiedWindows`). Das Studio zeigt das klein im Chat an und lässt eine **Reserve**
übrig: Ist ein Fenster zu mehr als 100 − STUDIO_RESERVE Prozent verbraucht, macht der Chat
Pause, bis das Fenster neu beginnt. So bleibt für die Erwachsenen noch etwas übrig.

    STUDIO_RESERVE=25   (Standard) Pause ab 75 % eines Fensters
    STUDIO_RESERVE=0    keine Reserve, nur die echte Grenze von Anthropic

Mit `ANTHROPIC_API_KEY` gibt es keine Fenster; dann zeigt das Studio nur das Modell.

Das Event kommt nur nach der ersten Anfrage einer Sitzung und wenn sich etwas ändert. Ist der
Stand älter als STALE, verbindet sich der Chat vor der nächsten Runde neu (mit derselben
Sitzung), damit eine frische Meldung kommt.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any

DEFAULT_RESERVE = 25
STALE = 10 * 60  # seconds
LABELS = {
    "five_hour": "5 Std",
    "seven_day": "Woche",
    "seven_day_opus": "Woche Opus",
    "seven_day_sonnet": "Woche Sonnet",
}
# how long a window lasts at most: a window reported without a reset time ends after that
LENGTH = {"five_hour": 5 * 3600}
WEEK = 7 * 86400
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def reserve() -> int:
    """Percent of each window the chat leaves alone (STUDIO_RESERVE, 0–90)."""
    raw = os.environ.get("STUDIO_RESERVE", "").strip()
    try:
        value = int(raw) if raw else DEFAULT_RESERVE
    except ValueError:
        return DEFAULT_RESERVE
    return max(0, min(value, 90))


def from_event(raw: dict[str, Any], now: float) -> dict[str, Any]:
    """The windows of one RateLimitEvent (`RateLimitInfo.raw`), in our own small format."""
    windows = raw.get("unifiedWindows")
    if not isinstance(windows, dict) or not windows:
        # older CLI: only the window that triggered the event
        kind = raw.get("rateLimitType")
        windows = {kind: {"utilization": raw.get("utilization"), "resetsAt": raw.get("resetsAt"),
                          "status": raw.get("status")}} if kind else {}
    out: dict[str, dict[str, Any]] = {}
    for name, w in windows.items():
        if name not in LABELS or not isinstance(w, dict):
            continue
        status = w.get("status") if isinstance(w.get("status"), str) else None
        used = w.get("utilization")
        if type(used) not in (int, float):
            if status != "rejected":
                continue
            used = 1.0  # Anthropic's own limit reached, even if the event names no number
        resets = w.get("resetsAt")
        out[name] = {
            "used": max(0.0, float(used)),
            # never open-ended: without a reset time the window ends after its length at the latest
            "resets_at": int(resets) if type(resets) in (int, float) else int(now + LENGTH.get(name, WEEK)),
            "status": status,
        }
    return {"windows": out, "at": now}


def merge(old: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, Any]:
    """Newer windows replace older ones; a window the new event does not name stays."""
    windows = dict((old or {}).get("windows") or {})
    windows.update(new.get("windows") or {})
    return {"windows": windows, "at": new.get("at") or (old or {}).get("at")}


def percent(used: float) -> int:
    """Whole percent, rounded half up: the same number the studio shows (JS Math.round)."""
    return int(used * 100 + 0.5)


def pause(limits: dict[str, Any] | None, reserve_pct: int, now: float) -> dict[str, Any] | None:
    """{"window", "until", "used"} if the chat should wait, else None.

    A window whose reset time has passed no longer counts (it started over). `rejected`
    (Anthropic's own limit) always pauses, even without a reserve."""
    worst = None
    windows = (limits or {}).get("windows") if isinstance(limits, dict) else None
    for name, w in (windows if isinstance(windows, dict) else {}).items():
        if not isinstance(w, dict) or type(w.get("used")) not in (int, float):
            continue  # a hand-edited chat.json must not lock the chat
        until = w.get("resets_at")
        if type(until) not in (int, float):
            until = int((limits.get("at") or now) + LENGTH.get(name, WEEK))
        if until <= now:
            continue
        over = w.get("status") == "rejected" or (reserve_pct > 0 and percent(w["used"]) >= 100 - reserve_pct)
        # the window that frees up last decides how long the pause is
        if over and (worst is None or until > worst["until"]):
            worst = {"window": name, "until": until, "used": w["used"]}
    return worst


def when(ts: int | None, now: float) -> str:
    """'um 17:30' today, else 'am Montag um 9:00' (local time of this computer)."""
    if not ts:
        return "später"
    t, today = datetime.fromtimestamp(ts), datetime.fromtimestamp(now)
    clock = f"{t.hour}:{t.minute:02d}"
    if t.date() == today.date():
        return f"um {clock}"
    if (t.date() - today.date()).days == 1:
        return f"morgen um {clock}"
    return f"am {WEEKDAYS[t.weekday()]} um {clock}"


def pause_text(p: dict[str, Any], now: float) -> str:
    week = p["window"] != "five_hour"
    return (
        f"Claude macht jetzt Pause, damit vom Claude-Kontingent{' dieser Woche' if week else ''} noch etwas "
        f"für die Erwachsenen übrig bleibt. Weiter geht es {when(p['until'], now)}. "
        "Das Studio funktioniert trotzdem: abspielen, mischen und im Code ändern geht weiter."
    )
