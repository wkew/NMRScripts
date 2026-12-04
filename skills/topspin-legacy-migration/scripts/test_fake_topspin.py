"""Tests for fake_topspin.py. Run with: python -m pytest -q

The last two tests replay this repository's whisky Jython driver as a worked
example. They are skipped when the skill is copied without the repository.
"""

import os
from pathlib import Path

import pytest

from fake_topspin import FakeTopSpin

DATA = "C:/data"


def dataset(expno, procno="1", name="sample"):
    return (name, str(expno), str(procno), DATA)


def test_parameter_axes_and_status_follow_topspin_syntax():
    fake = FakeTopSpin(
        datasets={dataset(1): {"dim": 2, "params": {"SI": "4096", "1 SI": "1024"},
                               "status": {"SI": "2048", "1 SI": "512"}}},
        current=dataset(1),
    )
    # Axis 0 is the acquisition axis (F2 in 2D); "1 SI" is F1.
    assert fake.GETPAR("SI") == fake.GETPAR("SI", 2) == fake.GETPAR("2 SI") == "4096"
    assert fake.GETPAR("SI", 1) == fake.GETPAR("1 SI") == "1024"
    assert fake.GETPARSTAT("SI") == fake.GETPAR("status SI") == fake.GETPAR("2s SI") == "2048"
    assert fake.GETPAR("1s SI") == fake.parameter(dataset(1), "1s SI") == "512"


def test_undefined_parameter_returns_none():
    fake = FakeTopSpin(datasets={dataset(1): {}}, current=dataset(1))
    assert fake.GETPAR("CODEX_UNDEFINED_54670") is None
    fake.strict_parameters = True
    with pytest.raises(KeyError, match="CODEX_UNDEFINED_54670"):
        fake.GETPAR("CODEX_UNDEFINED_54670")


def test_putpar_rejects_a_non_string_without_writing():
    fake = FakeTopSpin(datasets={dataset(1): {"params": {"SI": "8192"}}}, current=dataset(1))
    with pytest.raises(TypeError, match="coerced to String"):
        fake.PUTPAR("SI", 2048)
    assert fake.GETPAR("SI") == "8192"
    assert fake.writes() == []


def test_failed_selection_and_command_are_recorded():
    fake = FakeTopSpin(datasets={dataset(1): {}}, current=dataset(1), failing_commands={"efp"})
    assert fake.RE(list(dataset(99))) is None
    assert fake.events[-1]["found"] is False
    assert fake.CURDATA() == list(dataset(1))  # selection unchanged
    assert fake.XCMD("efp").getResult() == -1
    assert fake.XCMD("apk0f").getResult() == 0
    assert fake.XCMD("zg", wait=0).getResult() is None  # undefined without waiting
    assert fake.commands() == ["efp", "apk0f", "zg"]


def test_missing_dataset_name_updates_descriptor_but_retains_read_context():
    selected = dataset(1)
    absent = dataset(1, name="absent")
    fake = FakeTopSpin(datasets={selected: {"params": {"SI": "8192"}}}, current=selected)
    assert fake.RE(list(absent)) is None
    assert fake.events[-1]["found"] is False
    assert fake.CURDATA() == list(absent)
    assert fake.GETPAR("SI") == "8192"
    assert absent not in fake.datasets
    fake.RE(list(selected))
    assert fake.CURDATA() == list(selected)


def test_script_replay_records_order_and_writes(tmp_path):
    script = tmp_path / "legacy.py"
    script.write_text(
        "import sys\n"
        "name, expno, procno, disk = CURDATA()\n"
        "lb = float(GETPAR('LB'))\n"
        "PUTPAR('LB', str(lb * 2))\n"
        "if XCMD('efp').getResult() == -1:\n"
        "    MSG('failed'); EXIT()\n"
        "APK0()\n"
        "MSG(sys.argv[1])\n",
        encoding="utf-8",
    )
    fake = FakeTopSpin(datasets={dataset(1): {"params": {"LB": "0.3"}}}, current=dataset(1))
    fake.run_script(script, args=["done"])
    assert fake.commands() == ["efp", "apk0"]
    assert fake.writes() == [(dataset(1), "LB", "0.6")]
    assert fake.events[-1] == {"op": "MSG", "dataset": dataset(1), "message": "done", "title": None}

    failing = FakeTopSpin(datasets={dataset(1): {"params": {"LB": "0.3"}}}, current=dataset(1),
                          failing_commands={"efp"})
    failing.run_script(script, args=["done"])
    assert failing.commands() == ["efp"]
    assert [e["op"] for e in failing.events][-2:] == ["MSG", "EXIT"]


def test_script_replay_propagates_explicit_exit_status(tmp_path):
    script = tmp_path / "legacy.py"
    script.write_text("import sys\nsys.exit(2)\n", encoding="utf-8")
    with pytest.raises(SystemExit) as error:
        FakeTopSpin().run_script(script)
    assert error.value.code == 2


def test_dialogs_need_scripted_answers():
    fake = FakeTopSpin(answers=[0])
    assert fake.CONFIRM("Delete?", "Really?") == 0
    with pytest.raises(RuntimeError, match="scripted answer"):
        fake.CONFIRM("Again?")


# ----- worked example: this repository's whisky driver -------------------

WHISKY = Path(os.environ.get("WHISKY_SCRIPT",
                             Path(__file__).resolve().parents[3] / "solvent-suppression" / "py" / "whisky.py"))


def whisky_fake(root, spdb24, expnos=(10, 11, 12, 13)):
    """Experiments 10-13 of one sample. Only those in ``expnos`` exist on disk and in the fake."""
    params = {
        10: {"P 1": "9.8", "O1P": "4.70", "PLdB 22": "60"},
        11: {"P 23": "50000", "SPdB 23": "55", "O3P": "3.6"},
        12: {"O2P": "40", "P 24": "12000"},
        13: {"SPdB 24": spdb24},
    }
    key = lambda expno: ("whisky", str(expno), "1", str(root))
    for expno in expnos:
        (root / "whisky" / str(expno) / "pdata" / "1").mkdir(parents=True)
    return FakeTopSpin(datasets={key(e): {"params": params[e]} for e in expnos}, current=key(13)), key


@pytest.mark.skipif(not WHISKY.exists(), reason="whisky.py is not alongside this skill")
def test_whisky_final_copies_calibrations_then_acquires(tmp_path):
    fake, key = whisky_fake(tmp_path, spdb24="20")
    fake.run_script(WHISKY, args=["final"])
    target = key(13)
    assert fake.current == target  # selection restored after reading experiments 10-12
    written = {name: value for ds, name, value in fake.writes() if ds == target}
    assert written["O1P"] == "3.6" and written["O3P"] == "4.70"  # as whisky.py assigns them: O1P <- expno 11 O3P, O3P <- expno 10 O1P
    assert written["P 0"] == written["P 1"] == "9.8" and written["PCPD 2"] == "12000"
    assert fake.commands() == ["pulse_whiskey 12.5KHZ", "pulsec180_whiskey 12000us", "zgwait", "fp", "apk0f"]


@pytest.mark.skipif(not WHISKY.exists(), reason="whisky.py is not alongside this skill")
def test_whisky_final_stops_before_acquisition_on_low_attenuation(tmp_path):
    fake, _ = whisky_fake(tmp_path, spdb24="5")
    fake.run_script(WHISKY, args=["final"])
    assert "zgwait" not in fake.commands()
    assert any(e["op"] == "MSG" and "SPdB24" in e["message"] for e in fake.events)


@pytest.mark.skipif(not WHISKY.exists(), reason="whisky.py is not alongside this skill")
def test_whisky_final_checks_experiments_exist_before_selecting(tmp_path):
    # In TopSpin, RE to a missing experiment opens a modal chooser, which would block automation.
    fake, key = whisky_fake(tmp_path, spdb24="20", expnos=(10, 12, 13))
    fake.run_script(WHISKY, args=["final"])
    assert [e["target"] for e in fake.events if e["op"] == "RE"] == [key(10), key(13)]  # never key(11)
    assert fake.writes() == [] and fake.commands() == []
    assert any(e["op"] == "MSG" and "experiment 11" in e["message"] for e in fake.events)
