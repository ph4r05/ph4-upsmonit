import pytest

from ph4upsmonit.report import event_line, summary_line, ups_report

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
