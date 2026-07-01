"""
diagnostics.py — Windows System Diagnostics Skill
===================================================
Comprehensive system health checks for the Gilli voice assistant.
Analyses CPU, RAM, disk, battery, network, event logs, and startup
programs, then compiles a spoken natural-language summary.

Dependencies:
    - psutil (required)
    - pywin32 / win32evtlog (optional, for Windows event log reading)

All public functions return a plain-text string suitable for TTS output.
"""

from __future__ import annotations

import socket
import winreg
from typing import Optional

import psutil


# ── Helpers ──────────────────────────────────────────────────────────

def _fmt_bytes(nbytes: float) -> str:
    """Convert a byte count to a human-readable string (e.g. '3.2 gigs')."""
    gig = 1 << 30
    meg = 1 << 20
    if nbytes >= gig:
        value = nbytes / gig
        return f"{value:.1f} gigs" if value != int(value) else f"{int(value)} gigs"
    value = nbytes / meg
    return f"{value:.0f} megs"


def _top_procs_by(key: str, count: int = 3) -> list[dict]:
    """Return the top *count* processes sorted by *key* ('cpu' or 'memory').

    Each entry is ``{'name': str, 'value': float}`` where *value* is a
    percentage (CPU%) or byte count (memory RSS).
    """
    procs: list[dict] = []
    for p in psutil.process_iter(['name', 'cpu_percent', 'memory_info']):
        try:
            info = p.info
            name = info.get('name') or 'Unknown'
            if key == 'cpu':
                val = info.get('cpu_percent') or 0.0
            else:
                mem_info = info.get('memory_info')
                val = mem_info.rss if mem_info else 0
            procs.append({'name': name, 'value': val})
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    procs.sort(key=lambda x: x['value'], reverse=True)
    return procs[:count]


# ── Individual Check Functions ───────────────────────────────────────

def check_cpu() -> str:
    """Analyse current CPU usage and report the top 3 CPU-hogging processes.

    Returns a spoken-language summary string.
    """
    try:
        # interval=1 gives a blocking 1-second sample for accuracy
        usage: float = psutil.cpu_percent(interval=1)
        status = "which is pretty high" if usage > 80 else "which is normal"

        top = _top_procs_by('cpu', 3)
        hogs = ", ".join(
            f"{p['name']} at {p['value']:.0f} percent" for p in top if p['value'] > 0
        )
        summary = f"Your CPU is running at {usage:.0f} percent, {status}."
        if hogs:
            summary += f" The top consumers are {hogs}."
        return summary
    except Exception as exc:
        return f"I couldn't check the CPU. Error: {exc}"


def check_ram() -> str:
    """Analyse RAM usage and report the top 3 memory-hogging processes.

    Returns a spoken-language summary string.
    """
    try:
        mem = psutil.virtual_memory()
        total = _fmt_bytes(mem.total)
        available = _fmt_bytes(mem.available)
        used = _fmt_bytes(mem.used)
        pct = mem.percent
        status = "which is quite high" if pct > 85 else "which looks fine"

        top = _top_procs_by('memory', 3)
        hogs = ", ".join(
            f"{p['name']} using {_fmt_bytes(p['value'])}" for p in top
        )
        summary = (
            f"RAM usage is at {pct:.0f} percent, {status}. "
            f"You have {total} total, {used} used, and {available} available."
        )
        if hogs:
            summary += f" The biggest memory consumers are {hogs}."
        return summary
    except Exception as exc:
        return f"I couldn't check RAM. Error: {exc}"


def check_disk() -> str:
    """Check free space on ALL mounted drives and flag critically low ones.

    Returns a spoken-language summary string.
    """
    try:
        parts = psutil.disk_partitions(all=False)
        drive_reports: list[str] = []
        warnings: list[str] = []

        for part in parts:
            try:
                usage = psutil.disk_usage(part.mountpoint)
            except PermissionError:
                continue
            drive = part.device.rstrip("\\")
            total = _fmt_bytes(usage.total)
            free = _fmt_bytes(usage.free)
            free_pct = 100 - usage.percent  # percent free

            drive_reports.append(
                f"{drive} has {free} free out of {total}, "
                f"that's {free_pct:.0f} percent free"
            )
            if free_pct < 10:
                warnings.append(
                    f"{drive} has only {free_pct:.0f} percent free space "
                    "which is critically low, you should clear some space"
                )

        summary = "For your drives: " + ". ".join(drive_reports) + "."
        if warnings:
            summary += " Warning: " + ". ".join(warnings) + "."
        return summary
    except Exception as exc:
        return f"I couldn't check disk space. Error: {exc}"


def check_battery() -> str:
    """Check battery percentage, charging status, and estimated time remaining.

    Returns a spoken-language summary string.
    """
    try:
        battery = psutil.sensors_battery()
        if battery is None:
            return "I don't see a battery. This might be a desktop computer."

        pct = battery.percent
        plugged = battery.power_plugged
        secs_left: Optional[int] = battery.secsleft

        charging_str = "and charging" if plugged else "and not plugged in"
        status = "which is getting low, you might want to plug in" if pct < 20 else ""

        summary = f"Your battery is at {pct:.0f} percent {charging_str}."
        if status:
            summary += f" {pct:.0f} percent {status}."

        if secs_left and secs_left > 0 and not plugged:
            mins = secs_left // 60
            if mins >= 60:
                hours = mins // 60
                remaining_mins = mins % 60
                summary += f" Estimated time remaining is about {hours} hours and {remaining_mins} minutes."
            else:
                summary += f" Estimated time remaining is about {mins} minutes."

        return summary
    except Exception as exc:
        return f"I couldn't check the battery. Error: {exc}"


def check_network() -> str:
    """Test internet connectivity by attempting a TCP connection to google.com:80.

    Returns a spoken-language summary string.
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3)
        sock.connect(("google.com", 80))
        sock.close()
        return "Your internet connection looks good."
    except OSError:
        return (
            "I couldn't reach the internet. "
            "You might be offline or your connection is having issues."
        )
    except Exception as exc:
        return f"I ran into a problem checking the network. Error: {exc}"


def check_startup_programs() -> str:
    """List programs that auto-start with Windows via the Run registry keys.

    Checks both HKCU and HKLM Run keys. Flags if more than 8 items
    are found (potential boot-time bloat).

    Returns a spoken-language summary string.
    """
    reg_paths: list[tuple[int, str]] = [
        (winreg.HKEY_CURRENT_USER,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"),
        (winreg.HKEY_LOCAL_MACHINE,
         r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"),
    ]

    items: list[str] = []
    try:
        for hive, subkey in reg_paths:
            try:
                key = winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ)
            except FileNotFoundError:
                continue
            try:
                idx = 0
                while True:
                    try:
                        name, _value, _type = winreg.EnumValue(key, idx)
                        items.append(name)
                        idx += 1
                    except OSError:
                        break
            finally:
                winreg.CloseKey(key)

        count = len(items)
        if count == 0:
            return "I didn't find any startup programs in the registry."

        names = ", ".join(items[:10])  # cap the spoken list for TTS brevity
        summary = f"I found {count} startup programs: {names}."
        if count > 10:
            summary = f"I found {count} startup programs. Some of them are: {names}, and more."
        if count > 8:
            summary += (
                f" Having {count} startup items might be slowing down your boot time. "
                "You could disable some you don't need."
            )
        return summary
    except Exception as exc:
        return f"I couldn't check startup programs. Error: {exc}"


def _check_event_log_errors() -> str:
    """Read the last 50 System event-log entries and report errors.

    Uses ``win32evtlog`` from pywin32 — if it isn't installed the
    check is skipped gracefully.

    Returns a spoken-language summary string.
    """
    try:
        import win32evtlog  # type: ignore[import-untyped]  # lazy import
    except ImportError:
        return (
            "I couldn't check the Windows event log because the pywin32 "
            "package isn't installed. You can install it with pip install pywin32."
        )

    try:
        server = None  # local machine
        log_type = "System"
        hand = win32evtlog.OpenEventLog(server, log_type)
        flags = (
            win32evtlog.EVENTLOG_BACKWARDS_READ
            | win32evtlog.EVENTLOG_SEQUENTIAL_READ
        )

        error_count = 0
        warning_count = 0
        error_sources: list[str] = []
        events_read = 0
        max_events = 50

        while events_read < max_events:
            events = win32evtlog.ReadEventLog(hand, flags, 0)
            if not events:
                break
            for event in events:
                if events_read >= max_events:
                    break
                events_read += 1
                etype = event.EventType
                if etype == win32evtlog.EVENTLOG_ERROR_TYPE:
                    error_count += 1
                    src = event.SourceName
                    if src and src not in error_sources:
                        error_sources.append(src)
                elif etype == win32evtlog.EVENTLOG_WARNING_TYPE:
                    warning_count += 1

        win32evtlog.CloseEventLog(hand)

        if error_count == 0 and warning_count == 0:
            return "The recent Windows event log looks clean, no errors or warnings."

        summary = (
            f"In the last {events_read} system event log entries, "
            f"I found {error_count} errors and {warning_count} warnings."
        )
        if error_sources:
            top_sources = ", ".join(error_sources[:5])
            summary += f" Error sources include {top_sources}."
        return summary
    except Exception as exc:
        return f"I ran into a problem reading the event log. Error: {exc}"


# ── Top Resource Hogs ────────────────────────────────────────────────

def _top_resource_hogs() -> str:
    """List top 5 processes by CPU and top 5 by memory.

    Returns a spoken-language summary string.
    """
    try:
        cpu_top = _top_procs_by('cpu', 5)
        mem_top = _top_procs_by('memory', 5)

        cpu_list = ", ".join(
            f"{p['name']} at {p['value']:.0f} percent" for p in cpu_top if p['value'] > 0
        )
        mem_list = ", ".join(
            f"{p['name']} using {_fmt_bytes(p['value'])}" for p in mem_top
        )

        parts: list[str] = []
        if cpu_list:
            parts.append(f"Top CPU users are {cpu_list}")
        if mem_list:
            parts.append(f"Top memory users are {mem_list}")

        return ". ".join(parts) + "." if parts else "I couldn't identify any resource hogs."
    except Exception as exc:
        return f"I couldn't check resource usage. Error: {exc}"


# ── Main Diagnostics Runner ─────────────────────────────────────────

def run_diagnostics() -> str:
    """Run ALL system diagnostics and compile a spoken summary.

    Prioritises issues and warnings first, then reports healthy stats.
    Designed to produce ~30-60 seconds of natural TTS speech.

    Returns:
        A plain-text, natural-language summary string.
    """
    # Collect every section's result along with a severity flag.
    # severity: 0 = info/healthy, 1 = warning/issue
    results: list[tuple[int, str]] = []

    # ── CPU ───────────────────────────────────────────────
    cpu_text = check_cpu()
    severity = 1 if "high" in cpu_text.lower() else 0
    results.append((severity, cpu_text))

    # ── RAM ───────────────────────────────────────────────
    ram_text = check_ram()
    severity = 1 if "high" in ram_text.lower() else 0
    results.append((severity, ram_text))

    # ── Disk ──────────────────────────────────────────────
    disk_text = check_disk()
    severity = 1 if "warning" in disk_text.lower() or "critical" in disk_text.lower() else 0
    results.append((severity, disk_text))

    # ── Battery ───────────────────────────────────────────
    battery_text = check_battery()
    severity = 1 if "low" in battery_text.lower() else 0
    results.append((severity, battery_text))

    # ── Network ───────────────────────────────────────────
    net_text = check_network()
    severity = 1 if "couldn't" in net_text.lower() or "offline" in net_text.lower() else 0
    results.append((severity, net_text))

    # ── Startup Programs ──────────────────────────────────
    startup_text = check_startup_programs()
    severity = 1 if "slowing" in startup_text.lower() else 0
    results.append((severity, startup_text))

    # ── Event Log ─────────────────────────────────────────
    evtlog_text = _check_event_log_errors()
    severity = 1 if "error" in evtlog_text.lower() and "no errors" not in evtlog_text.lower() else 0
    results.append((severity, evtlog_text))

    # ── Top Resource Hogs ─────────────────────────────────
    hogs_text = _top_resource_hogs()
    results.append((0, hogs_text))

    # Sort so warnings/issues come first
    results.sort(key=lambda r: r[0], reverse=True)

    spoken_parts = [r[1] for r in results]
    full_report = "Here's what I found. " + " ".join(spoken_parts)

    return full_report
