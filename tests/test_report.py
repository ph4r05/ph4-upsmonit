import pytest

from ph4upsmonit.report import event_line, summary_line, ups_long_report, ups_report

DATA = {"battery.charge": 100.0, "battery.runtime": 3720.0, "ups.load": 20.0, "input.voltage": 232.0}


@pytest.mark.parametrize(
    "state, expected",
    [
        ("OL", "✅ a - on mains"),
        ("OL CHRG", "✅ a - on mains, charging"),
        ("OB DISCHRG", "🔋 a - ON BATTERY, mains power is out"),
        ("OB DISCHRG LB", "🚨 a - BATTERY LOW, on battery"),
        ("OL RB", "⚠️ a - REPLACE BATTERY, on mains"),
        ("OL CHRG ALARM", "⚠️ a - ALARM, on mains, charging"),
        ("OB OVER", "🔋 a - ON BATTERY, mains power is out, OVERLOADED"),
        ("WAIT", "⚠️ a - state WAIT"),
    ],
)
def test_verdict(state, expected):
    assert ups_report("a", {"ups.status": state}).splitlines()[0] == expected


def test_details():
    assert (
        ups_report("a", {"ups.status": "OL", **DATA}).splitlines()[1]
        == "battery 100%, lasts 62 min, load 20%, input 232 V"
    )
    assert "62 min left" in ups_report("a", {"ups.status": "OB", **DATA})


def test_no_data_and_old_data():
    assert ups_report("a", {"meta.error": "timeout"}) == "❌ a - NO DATA from the UPS: timeout"
    assert ups_report("a", None) == "❌ a - NO DATA from the UPS"
    assert ups_report("a", {"ups.status": "OL"}, age=600).endswith("⚠️ data is 10 min old")


def test_summary_and_event():
    ok, bad = {"ups.status": "OL"}, {"ups.status": "OB"}
    assert summary_line({"a": ok, "b": ok}) == "✅ All 2 UPS OK"
    assert summary_line({"a": ok, "b": bad}) == "❗ Check: b"
    assert event_line("ONBATT", "UPS a on battery") == "🔋 ONBATT: UPS a on battery"
    assert event_line("COMMBAD", "x") == "⚠️ COMMBAD: x"


def test_long_report():
    more = {
        "battery.voltage": 24.1,
        "output.voltage": 230.0,
        "ups.realpower.nominal": 900.0,
        "ups.test.result": "Passed",
    }
    status = {"ups.status": "OB DISCHRG", **DATA, **more, "input.voltage": 0.0, "meta.dt_check": "2026-12-27, 12:50:03"}
    assert ups_long_report("a", status, age=2).splitlines() == [
        "🔋 a - ON BATTERY, mains power is out",
        "Battery 100%, 62 min left",
        "Load 20%, about 180 of 900 W",
        "Input 0 V, output 230 V, battery 24.1 V",
        "Self-test: Passed",
        "Raw state OB DISCHRG, checked 12:50:03 (2 s ago)",
    ]
    assert ups_long_report("a", None) == "❌ a - NO DATA from the UPS"


def test_low_limits_only_on_battery():
    low = {"battery.charge.low": 10.0, "battery.runtime.low": 300.0}
    assert "62 min left (low at 10% or 5 min)" in ups_long_report("a", {"ups.status": "OB", **DATA, **low})
    assert "low at" not in ups_long_report("a", {"ups.status": "OL", **DATA, **low})
    assert "(low at 10%)" in ups_long_report("a", {"ups.status": "OB", **DATA, "battery.charge.low": 10.0})


def test_alarm_reason():
    status = {"ups.status": "OL ALARM", "ups.alarm": "Replace battery! No battery installed!"}
    for report in (ups_report, ups_long_report):
        assert report("a", status).splitlines()[:2] == [
            "⚠️ a - ALARM, on mains",
            "⚠️ Alarm: Replace battery! No battery installed!",
        ]
