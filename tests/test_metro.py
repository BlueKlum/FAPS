"""Validation of the metro model (Fig. 3) against the report, in particular Table 2."""

import re
from collections import Counter

import pytest

from san import load_system
from san.analysis import (
    build_reachability_graph,
    check_soundness,
    shortest_run_with_label_count,
)
from san.validation import validate
from tests.conftest import MODELS

METRO = MODELS / "metro.json"

# Table 2: shortest complete run with exactly one door alarm (K = 1, n = 2).
# firing, passenger binding, Track, Train, Door, Control, Steward, Passenger
TABLE2 = [
    ("setup", None, "free1, free2, free3", "depot", "init(2)", "init", "init", "init(2)"),
    ("install", None, "free1, free2, free3", "depot", "locked(2)", "init", "init", "init(2)"),
    ("onDuty", None, "free1, free2, free3", "depot", "locked(2)", "monitoring", "init", "init(2)"),
    ("onDuty", None, "free1, free2, free3", "depot", "locked(2)", "monitoring", "patrolling", "init(2)"),
    ("arrive", None, "free1, free2, free3", "depot", "locked(2)", "monitoring", "patrolling", "init, platform"),
    ("arrive", None, "free1, free2, free3", "depot", "locked(2)", "monitoring", "patrolling", "platform(2)"),
    ("leaveStation", None, "free1, free2, free3", "depot", "locked(2)", "monitoring", "patrolling", "platform, exited"),
    ("dispatch", None, "stopped1, free2, free3", "stopped", "locked(2)", "monitoring", "patrolling", "platform, exited"),
    ("open", (0, 0), "stopped1, free2, free3", "doorsOpen", "frontFree, rearFree", "monitoring", "patrolling", "platform, exited"),
    ("warn", None, "stopped1, free2, free3", "closing0", "frontFree, rearFree", "monitoring", "patrolling", "platform, exited"),
    ("closeDoor", None, "stopped1, free2, free3", "closing0", "frontClosed, rearFree", "monitoring", "patrolling", "platform, exited"),
    ("closeDoor", None, "stopped1, free2, free3", "closing0", "frontClosed, rearClosed", "monitoring", "patrolling", "platform, exited"),
    ("lockDoors", None, "stopped1, free2, free3", "doorsLocked", "locked(2)", "monitoring", "patrolling", "platform, exited"),
    ("grantDeparture", None, "cleared1, free2, free3", "cleared", "locked(2)", "monitoring", "patrolling", "platform, exited"),
    ("move", None, "free1, stopped2, free3", "stopped", "locked(2)", "monitoring", "patrolling", "platform, exited"),
    ("open", (0, 0), "free1, stopped2, free3", "doorsOpen", "frontFree, rearFree", "monitoring", "patrolling", "platform, exited"),
    ("warn", None, "free1, stopped2, free3", "closing0", "frontFree, rearFree", "monitoring", "patrolling", "platform, exited"),
    ("closeDoor", None, "free1, stopped2, free3", "closing0", "frontClosed, rearFree", "monitoring", "patrolling", "platform, exited"),
    ("closeDoor", None, "free1, stopped2, free3", "closing0", "frontClosed, rearClosed", "monitoring", "patrolling", "platform, exited"),
    ("lockDoors", None, "free1, stopped2, free3", "doorsLocked", "locked(2)", "monitoring", "patrolling", "platform, exited"),
    ("grantDeparture", None, "free1, cleared2, free3", "cleared", "locked(2)", "monitoring", "patrolling", "platform, exited"),
    ("move", None, "free1, free2, stopped3", "stopped", "locked(2)", "monitoring", "patrolling", "platform, exited"),
    ("open", (0, 0), "free1, free2, stopped3", "doorsOpen", "frontFree, rearFree", "monitoring", "patrolling", "platform, exited"),
    ("approach", (1, 1), "free1, free2, stopped3", "doorsOpen", "frontFree, rearFree", "monitoring", "patrolling", "wantIn, exited"),
    ("warn", None, "free1, free2, stopped3", "closing0", "frontFree, rearFree", "monitoring", "patrolling", "wantIn, exited"),
    ("closeDoor", None, "free1, free2, stopped3", "closing0", "frontClosed, rearFree", "monitoring", "patrolling", "wantIn, exited"),
    ("stepIn", None, "free1, free2, stopped3", "closing0", "frontClosed, rearBusy", "monitoring", "patrolling", "passingIn, exited"),
    ("obstructed", None, "free1, free2, stopped3", "closing1", "frontClosed, rearBusy", "monitoring", "patrolling", "passingIn, exited"),
    ("obstructed", None, "free1, free2, stopped3", "closing2", "frontClosed, rearBusy", "monitoring", "patrolling", "passingIn, exited"),
    ("doorAlarm", None, "free1, free2, stopped3", "alarm", "frontClosed, rearBusy", "alarmRaised", "patrolling", "passingIn, exited"),
    ("pass", None, "free1, free2, stopped3", "alarm", "frontClosed, rearFree", "alarmRaised", "patrolling", "onboard, exited"),
    ("callSteward", None, "free1, free2, stopped3", "alarm", "frontClosed, rearFree", "awaitingSteward", "enRoute", "onboard, exited"),
    ("arriveAtTrain", None, "free1, free2, stopped3", "alarm", "frontClosed, rearFree", "awaitingSteward", "atTrain", "onboard, exited"),
    ("reactivate", None, "free1, free2, stopped3", "closing0", "frontClosed, rearFree", "monitoring", "patrolling", "onboard, exited"),
    ("closeDoor", None, "free1, free2, stopped3", "closing0", "frontClosed, rearClosed", "monitoring", "patrolling", "onboard, exited"),
    ("lockDoors", None, "free1, free2, stopped3", "doorsLocked", "locked(2)", "monitoring", "patrolling", "onboard, exited"),
    ("grantDeparture", None, "free1, free2, cleared3", "cleared", "locked(2)", "monitoring", "patrolling", "onboard, exited"),
    ("withdraw", None, "free1, free2, free3", "parked", "locked(2)", "monitoring", "patrolling", "onboard, exited"),
    ("unload", (1, 1), "free1, free2, free3", "parked", "locked(2)", "monitoring", "patrolling", "exited(2)"),
    ("shutdown", None, "final(3)", "final", "final(2)", "final", "final", "final(2)"),
]
COLUMNS = ["Track", "Train", "Door", "Control", "Steward", "Passenger"]


def _parse_cell(cell: str) -> Counter:
    out: Counter = Counter()
    for token in cell.split(","):
        m = re.fullmatch(r"\s*(\w+)(?:\((\d+)\))?\s*", token)
        out[m.group(1)] += int(m.group(2) or 1)
    return out


def _as_counters(sem, marking) -> dict[str, Counter]:
    return {
        tau: Counter({p: c for p, c in zip(sem.system.nets[tau].places, m) if c})
        for tau, m in zip(sem.types, marking)
    }


def _step_name(step) -> str:
    if step.label is not None:
        return step.label
    ((_, t),) = step.transitions  # silent steps are named after their transition
    return t


@pytest.fixture(scope="module")
def metro():
    return load_system(METRO)


@pytest.fixture(scope="module")
def metro_rg(metro):
    return build_reachability_graph(metro)


def test_metro_is_valid(metro):
    assert not [i for i in validate(metro) if i.severity == "error"]
    assert metro.resolve_population() == {
        "Train": 1, "Track": 3, "Control": 1, "Steward": 1, "Door": 2, "Passenger": 2,
    }


def test_metro_parameter_scaling():
    system = load_system(METRO, params={"K": 2, "n": 3})
    assert system.resolve_population()["Door"] == 4
    shutdown = {a.source: a.weight for a in system.nets["Door"].inputs("shutdown")}
    assert shutdown == {"locked": 4}


def test_table2_replay(metro):
    """Every row of Table 2 is a step of the model and yields exactly the tabled marking."""
    from san import Semantics

    sem = Semantics(metro)
    marking = sem.initial_marking(metro.resolve_population())
    for n, (name, binding, *cells) in enumerate(TABLE2, 1):
        expected = {tau: _parse_cell(c) for tau, c in zip(COLUMNS, cells)}
        matches = [
            (step, theta, succ)
            for step, theta, succ in sem.successors(marking)
            if _step_name(step) == name
            and _as_counters(sem, succ) == expected
            and (binding is None or binding in theta)
        ]
        assert matches, f"row {n} ({name}) of Table 2 is not a step of the model"
        marking = matches[0][2]
    assert marking == sem.final_marking(metro.resolve_population())


def test_table2_is_shortest_run_with_one_alarm(metro_rg):
    path = shortest_run_with_label_count(metro_rg, "doorAlarm", 1)
    assert path is not None
    assert len(path) == len(TABLE2) == 40


def test_metro_sound(metro_rg):
    report = check_soundness(metro_rg)
    assert report.sound, (report.dead, len(report.stuck))


def test_faulty_metro_deadlocks():
    """Faulty variant: the steward's shutdown is local, so the steward can leave too early."""
    rg = build_reachability_graph(load_system(MODELS / "metro_faulty.json"))
    report = check_soundness(rg)
    assert not report.option_to_complete
    stuck = [rg.states[i] for i in report.stuck]
    sem = rg.semantics
    # The deadlock: a door alarm was raised while the steward has already gone off duty.
    assert any(
        sem.count(m, "Steward", "final") == 1 and sem.count(m, "Control", "alarmRaised") == 1
        for m in stuck
    )
