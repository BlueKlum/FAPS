"""TAPAAL queries: structure always, verdicts against the explicit checker when verifypn is available."""

import pytest

from san import load_system
from san.analysis import build_reachability_graph, check_soundness
from san.export.queries import build_queries, queries_to_xml
from san.translate import entry_transitions, translate
from tests.conftest import MODELS


def test_every_agent_transition_has_an_entry(fig1):
    entries = entry_transitions(fig1)
    q = translate(fig1)
    assert entries[("Y", "u1")] == ["acq__alpha__X_t1__Y_u1"]
    assert entries[("X", "t1")] == ["acq__alpha__X_t1__Y_u1", "alpha__X_t1__Y_u2"]
    assert all(n in q.transitions for names in entries.values() for n in names)


def test_queries_xml(fig1):
    queries = build_queries(fig1)
    ids = [q.id for q in queries]
    assert ids[:4] == ["FinalReachable", "OptionToComplete", "ProperCompletion", "Bounded"]
    assert len(ids) == 4 + 5  # one liveness query per agent transition
    queries_to_xml(queries)


def _verifypn():
    from san.tapaal import find_verifypn

    try:
        return find_verifypn()
    except FileNotFoundError:
        return None


@pytest.mark.skipif(_verifypn() is None, reason="verifypn not found (set SAN_VERIFYPN)")
@pytest.mark.parametrize(
    "model, params, population",
    [
        ("example_fig1.json", None, {"X": 1, "Y": 1}),
        ("example_fig1.json", None, {"X": 1, "Y": 3}),
        ("container_terminal.json", None, {"Container": 2, "Truck": 2, "Ship": 1, "Crane": 2}),
        ("metro.json", {"K": 1, "n": 2}, None),
        ("metro.json", {"K": 1, "n": 0}, None),
        ("metro_faulty.json", {"K": 1, "n": 2}, None),
    ],
)
def test_tapaal_agrees_with_explicit_checker(model, params, population):
    from san.tapaal import verify

    system = load_system(MODELS / model, params=params)
    rg = build_reachability_graph(system, population)
    report = check_soundness(rg)
    results, output = verify(system, population)
    verdict = {r.query.id: r.verdict for r in results}
    assert None not in verdict.values(), output

    assert verdict["FinalReachable"] == (rg.final is not None)
    assert verdict["OptionToComplete"] == report.option_to_complete
    assert verdict["ProperCompletion"] == report.proper_completion
    assert verdict["Bounded"] is True
    dead = {f"Live__{tau}__{t}" for tau, t in report.dead}
    assert {k for k, v in verdict.items() if k.startswith("Live__") and not v} == dead
