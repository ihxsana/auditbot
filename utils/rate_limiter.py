"""
DB-Doctor — Client-side rate limiter per provider.

Configurable via .env (override per-environment):
    OPENROUTER_RPM=15          # requests per minute (free tier)
    OPENROUTER_RPD=1500        # requests per day (free tier)
    OPENROUTER_TPM=unlimited   # tokens per minute (placeholder; tidak di-enforce)
    9Router_RPM=0              # 0 = unlimited (local proxy, no server-side cap)
    9Router_RPD=0              # 0 = unlimited
    GROQ_RPM=0                 # 0 = unlimited (konservatif; set kalau perlu)
    GROQ_RPD=0                 # 0 = unlimited

Implementasi:
- Token-bucket sederhana untuk RPM: minimal 60/RPM detik antar request.
- Counter harian di-reset jam 00:00 UTC.
- Thread-safe via lock (cron runner + Streamlit UI mungkin akses bersamaan).
- File-backed daily counter per-provider supaya state tidak konflik antar backend.
"""

import os
import time
import json
import threading
from datetime import datetime, timezone
from pathlib import Path


# State directory: shared antara semua proses (cron + UI + test)
_STATE_DIR = Path(os.getenv("RATE_LIMIT_STATE_DIR", "/tmp/dbdoctor_rate_state"))
_STATE_DIR.mkdir(parents=True, exist_ok=True)
_LOCK = threading.Lock()


def _state_file(provider: str) -> Path:
    """State file dipisah per-provider supaya counter tidak konflik."""
    safe = provider.lower().replace("/", "_").replace(" ", "_") or "default"
    return _STATE_DIR / f"{safe}_state.json"


def _utc_day() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _load_state(provider: str = "openrouter") -> dict:
    """Load state, reset daily counter kalau hari sudah berganti (UTC)."""
    today = _utc_day()
    state_path = _state_file(provider)
    if state_path.exists():
        try:
            with state_path.open("r") as f:
                state = json.load(f)
        except (json.JSONDecodeError, OSError):
            state = {"day": today, "count": 0, "last_request_ts": 0.0}
    else:
        state = {"day": today, "count": 0, "last_request_ts": 0.0}

    if state.get("day") != today:
        # Hari baru (UTC) → reset counter
        state = {"day": today, "count": 0, "last_request_ts": 0.0}

    return state


def _save_state(state: dict, provider: str = "openrouter") -> None:
    """Atomic save: tulis ke .tmp lalu rename (no partial write)."""
    state_path = _state_file(provider)
    tmp = state_path.with_suffix(".tmp")
    try:
        with tmp.open("w") as f:
            json.dump(state, f)
        tmp.replace(state_path)
    except OSError:
        pass  # best-effort; kalau gagal save, besok mulai counter fresh


def _get_limits(provider: str = "openrouter") -> tuple[int, int]:
    """
    Baca RPM/RPD per-provider dari .env.

    Defaults:
        openrouter → 15 / 1500 (free tier konservatif)
        9router    → 0  / 0     (local proxy, no server-side cap → no client throttle)
        groq       → 0  / 0     (unlimited by default; tune via env)
    """
    if provider == "9router":
        rpm = int(os.getenv("9Router_RPM", "0"))
        rpd = int(os.getenv("9Router_RPD", "0"))
    elif provider == "omniroute":
        rpm = int(os.getenv("OMNIROUTE_RPM", "0"))
        rpd = int(os.getenv("OMNIROUTE_RPD", "0"))
    elif provider == "groq":
        rpm = int(os.getenv("GROQ_RPM", "0"))
        rpd = int(os.getenv("GROQ_RPD", "0"))
    else:  # openrouter (default)
        rpm = int(os.getenv("OPENROUTER_RPM", "15"))
        rpd = int(os.getenv("OPENROUTER_RPD", "1500"))

    if rpm < 0:
        rpm = 0  # 0 = unlimited
    return rpm, rpd


def _wait_for_slot(rpm: int, state: dict) -> float:
    """
    Hitung berapa detik harus tidur supaya request berikutnya tidak kena RPM.
    Pakai simple inter-request gap: 60/rpm detik (untuk RPM 15 → 4.0s).
    Return: detik yang di-sleep.
    """
    if rpm <= 0:
        return 0.0
    min_gap = 60.0 / rpm
    elapsed = time.time() - state["last_request_ts"]
    if elapsed >= min_gap:
        return 0.0
    sleep_for = min_gap - elapsed
    return sleep_for


class DailyLimitExceeded(Exception):
    """Raised kalau request harian sudah mencapai RPD cap."""


def acquire(provider: str = "openrouter") -> None:
    """
    Block sampai aman untuk kirim 1 request. Raise DailyLimitExceeded kalau RPD habis.

    Panggil ini SEBELUM call_llm() — ini gate, bukan decorator.
    `provider` default ke "openrouter" untuk backwards-compat.
    """
    rpm, rpd = _get_limits(provider)

    # Fast-path: RPM=0 AND RPD=0 → unlimited, skip semua overhead
    if rpm == 0 and rpd == 0:
        return

    sleep_for = 0.0
    with _LOCK:
        state = _load_state(provider)

        # 1) Cek RPD
        if rpd > 0 and state["count"] >= rpd:
            raise DailyLimitExceeded(
                f"{provider} daily cap tercapai: {state['count']}/{rpd} request. "
                f"Reset pada UTC midnight berikutnya."
            )

        # 2) Cek RPM (simple inter-request gap)
        sleep_for = _wait_for_slot(rpm, state)
        if sleep_for > 0:
            # Lepas lock saat tidur supaya proses lain tidak ikut nunggu sia-sia
            pass
    # ↑ keluar dari lock

    if sleep_for > 0:
        time.sleep(sleep_for)

    # 3) Update state setelah tidur (di dalam lock supaya atomic)
    with _LOCK:
        state = _load_state(provider)  # re-read; bisa berubah karena proses lain
        if rpd > 0 and state["count"] >= rpd:
            raise DailyLimitExceeded(
                f"{provider} daily cap tercapai: {state['count']}/{rpd} request."
            )
        state["count"] += 1
        state["last_request_ts"] = time.time()
        _save_state(state, provider)


def get_status(provider: str = "openrouter") -> dict:
    """Return current usage (untuk logging/UI). Tidak acquire slot."""
    rpm, rpd = _get_limits(provider)
    with _LOCK:
        state = _load_state(provider)
    unlimited = (rpm == 0 and rpd == 0)
    return {
        "provider": provider,
        "day": state["day"],
        "requests_today": 0 if unlimited else state["count"],
        "rpd_limit": "unlimited" if rpd <= 0 else rpd,
        "rpm_limit": "unlimited" if rpm <= 0 else rpm,
        "min_gap_seconds": 0.0 if rpm <= 0 else round(60.0 / rpm, 2),
        "throttling_disabled": unlimited,
    }


def reset_daily_counter(provider: str = "openrouter") -> None:
    """Manual reset (untuk testing). Hapus state file per-provider."""
    with _LOCK:
        path = _state_file(provider)
        if path.exists():
            path.unlink()