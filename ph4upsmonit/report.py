"""Messages for people. The icon and the verdict go first, so that a phone notification shows what is wrong."""

from ph4monitlib import defvalkey

# https://networkupstools.org/docs/developer-guide.chunked/new-drivers.html#_status_data
STATUS_PROBLEMS = {
    "RB": "REPLACE BATTERY",
    "OVER": "OVERLOADED",
    "ALARM": "ALARM",
    "BYPASS": "on bypass, no battery protection",
    "OFF": "output is OFF",
    "FSD": "forced shutdown",
}
EVENT_ICONS = {
    "ONLINE": "✅",
    "COMMOK": "✅",
    "ONBATT": "🔋",
    "LOWBATT": "🚨",
    "FSD": "🚨",
    "SHUTDOWN": "🚨",
}


def ups_verdict(status):
    """Returns (icon, text)"""
    state = defvalkey(status or {}, "ups.status")
    if not state:
        error = defvalkey(status or {}, "meta.error")
        return "❌", "NO DATA from the UPS" + (f": {error}" if error else "")

    flags = str(state).split()
    problems = [text for flag, text in STATUS_PROBLEMS.items() if flag in flags]
    if "LB" in flags:
        icon, text = "🚨", "BATTERY LOW" + (", on battery" if "OB" in flags else "")
    elif "OB" in flags:
        icon, text = "🔋", "ON BATTERY, mains power is out"
    elif "OL" in flags:
        icon, text = "✅", "on mains" + (", charging" if "CHRG" in flags else "")
    else:
        icon, text = "⚠️", f"state {state}"
    if problems and icon == "✅":
        icon = "⚠️"
    return icon, ", ".join(problems + [text] if icon == "⚠️" else [text] + problems)


def ups_details(status):
    status = status or {}
    charge, runtime = defvalkey(status, "battery.charge"), defvalkey(status, "battery.runtime")
    load, voltage = defvalkey(status, "ups.load"), defvalkey(status, "input.voltage")
    parts = []
    if charge is not None:
        parts.append(f"battery {_num(charge)}%")
    if isinstance(runtime, float):
        parts.append(
            f"{runtime / 60:.0f} min left" if "OB" in str(defvalkey(status, "ups.status")) else _runtime(runtime)
        )
    if load is not None:
        parts.append(f"load {_num(load)}%")
    if voltage is not None:
        parts.append(f"input {_num(voltage)} V")
    return ", ".join(parts)


def _runtime(seconds):
    return f"lasts {seconds / 60:.0f} min"


def _num(value):
    return f"{value:g}" if isinstance(value, float) else str(value)


def ups_report(ups_name, status, age=None):
    icon, text = ups_verdict(status)
    lines = [f"{icon} {ups_name} - {text}"]
    details = ups_details(status)
    if details:
        lines.append(details)
    if age is not None and age > 60:
        lines.append(f"⚠️ data is {age / 60:.0f} min old")
    return "\n".join(lines)


def summary_line(statuses):
    """statuses: name -> status"""
    bad = [name for name, status in statuses.items() if ups_verdict(status)[0] != "✅"]
    if not bad:
        return f"✅ All {len(statuses)} UPS OK" if len(statuses) != 1 else "✅ UPS OK"
    return f'❗ Check: {", ".join(bad)}'


def event_line(notif, message):
    return f'{defvalkey(EVENT_ICONS, notif, "⚠️")} {notif}: {message}'
