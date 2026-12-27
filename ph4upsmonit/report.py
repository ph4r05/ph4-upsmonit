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


def _alarm_lines(status):
    alarm = defvalkey(status or {}, "ups.alarm")
    return [f"⚠️ Alarm: {alarm}"] if alarm else []


def _low_limits(status):
    """When the UPS reports a low battery, e.g., (low at 10% or 5 min)"""
    charge, runtime = defvalkey(status, "battery.charge.low"), defvalkey(status, "battery.runtime.low")
    limits = [f"{charge:g}%"] if isinstance(charge, float) else []
    limits += [f"{runtime / 60:.0f} min"] if isinstance(runtime, float) else []
    return f' (low at {" or ".join(limits)})' if limits else ""


def _runtime(seconds):
    return f"lasts {seconds / 60:.0f} min"


def _num(value):
    return f"{value:g}" if isinstance(value, float) else str(value)


def ups_report(ups_name, status, age=None):
    icon, text = ups_verdict(status)
    lines = [f"{icon} {ups_name} - {text}"] + _alarm_lines(status)
    details = ups_details(status)
    if details:
        lines.append(details)
    if age is not None and age > 60:
        lines.append(f"⚠️ data is {age / 60:.0f} min old")
    return "\n".join(lines)


def ups_long_report(ups_name, status, age=None):
    """All values that matter, the most important first. Missing values are left out."""
    status = status or {}
    icon, text = ups_verdict(status)
    on_battery = "OB" in str(defvalkey(status, "ups.status"))

    def value(prefix, key, unit):
        return f"{prefix}{_num(status[key])}{unit}" if defvalkey(status, key) is not None else None

    runtime = defvalkey(status, "battery.runtime")
    time_left = None
    if isinstance(runtime, float):
        time_left = f"{runtime / 60:.0f} min left{_low_limits(status)}" if on_battery else _runtime(runtime)

    load, nominal = defvalkey(status, "ups.load"), defvalkey(status, "ups.realpower.nominal")
    watts = None
    if isinstance(load, float) and isinstance(nominal, float):
        watts = f"about {nominal * load / 100:.0f} of {nominal:.0f} W"

    test, state = defvalkey(status, "ups.test.result"), defvalkey(status, "ups.status")
    checked = defvalkey(status, "meta.dt_check")
    if checked:
        checked = f"checked {checked.split(', ')[-1]}" + (f" ({age:.0f} s ago)" if age is not None else "")

    rows = [
        (value("Battery ", "battery.charge", "%"), time_left),
        (value("Load ", "ups.load", "%"), watts),
        (
            value("Input ", "input.voltage", " V"),
            value("output ", "output.voltage", " V"),
            value("battery ", "battery.voltage", " V"),
        ),
        (f"Self-test: {test}" if test else None,),
        (f"Raw state {state}" if state else None, checked),
    ]
    lines = [f"{icon} {ups_name} - {text}"] + _alarm_lines(status)
    lines += [", ".join(filter(None, row)) for row in rows if any(row)]
    if age is not None and age > 60:
        lines.append(f"⚠️ data is {age / 60:.0f} min old")
    return "\n".join(lines)


def duration(seconds):
    if seconds < 60:
        return f"{seconds:.0f} s"
    if seconds < 2 * 60 * 60:
        return f"{seconds / 60:.0f} min"
    return f"{seconds / 3600:.1f} h"


def no_data_report(ups_name, status, missing, last_state=None):
    error = defvalkey(status or {}, "meta.error")
    lines = [f"❌ {ups_name} - NO DATA from the UPS for {duration(missing)}"]
    if error:
        lines.append(f"Error: {error}")
    if last_state:
        lines.append("Last known state: " + " ".join(ups_verdict({"ups.status": last_state})))
    lines.append("You will not get alerts about its power until the data is back.")
    return "\n".join(lines)


def summary_line(statuses):
    """statuses: name -> status"""
    bad = [name for name, status in statuses.items() if ups_verdict(status)[0] != "✅"]
    if not bad:
        return f"✅ All {len(statuses)} UPS OK" if len(statuses) != 1 else "✅ UPS OK"
    return f'❗ Check: {", ".join(bad)}'


def event_line(notif, message):
    return f'{defvalkey(EVENT_ICONS, notif, "⚠️")} {notif}: {message}'
