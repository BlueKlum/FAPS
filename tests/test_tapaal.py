"""TAPAAL queries: structure always, verdicts when verifypn is available."""

import pytest

from san import load_system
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


# (model, params, population, FinalReachable, OptionToComplete, ProperCompletion, dead transitions)
CASES = [
    ("example_fig1.json", None, {"X": 1, "Y": 1}, True, False, True, {"Y.u2"}),
    ("example_fig1.json", None, {"X": 1, "Y": 3}, True, False, True, set()),
    ("metro.json", {"K": 1, "n": 2}, None, True, True, True, set()),
    ("metro_faulty.json", {"K": 1, "n": 2}, None, True, False, True, set()),
]


@pytest.mark.skipif(_verifypn() is None, reason="verifypn not found (set SAN_VERIFYPN)")
@pytest.mark.parametrize("model, params, population, final, option, proper, dead", CASES)
def test_tapaal_verdicts(model, params, population, final, option, proper, dead):
    from san.tapaal import verify

    system = load_system(MODELS / model, params=params)
    results, output = verify(system, population)
    verdict = {r.query.id: r.verdict for r in results}
    assert None not in verdict.values(), output

    assert verdict["FinalReachable"] is final
    assert verdict["OptionToComplete"] is option
    assert verdict["ProperCompletion"] is proper
    assert verdict["Bounded"] is True  # boundedness is reported but not part of soundness
    expected_dead = {"Live__" + d.replace(".", "__") for d in dead}
    assert {k for k, v in verdict.items() if k.startswith("Live__") and not v} == expected_dead


# Y has a cycle a -> t -> b -> t -> a. Moving the one agent around it inside one step must
# not count as several agents over (b, t): a step can move at most m(b) <= 1 of them.
# Z has a self-loop (p, t), (t, p) with no move transition in Q_S, but its binding is real
# and must be counted.
TRANSFER_SYSTEM = {
    "name": "transfer_cases",
    "synchronising": [],
    "population": {"Y": 1, "Z": 2},
    "nets": {
        "Y": {
            "places": ["i", "a", "b", "o"],
            "initial": "i",
            "final": "o",
            "transitions": {"enter": None, "t": "l", "exit": None},
            "arcs": [
                ["i", "enter"], ["enter", "a"],
                ["a", "t", "*"], ["t", "b", "*"], ["b", "t", "*"], ["t", "a", "*"],
                ["b", "exit"], ["exit", "o"],
            ],
        },
        "Z": {
            "places": ["i", "p", "o"],
            "initial": "i",
            "final": "o",
            "transitions": {"enter": None, "t": "m"},
            "arcs": [["i", "enter"], ["enter", "p"], ["p", "t", "*"], ["t", "p", "*"], ["t", "o", "*"]],
        },
    },
}


def test_transfer_net_structure():
    from san.parser import parse_system
    from san.translate import MOVED, WATCH, find_synch_arc, translate_transfer

    system = parse_system(TRANSFER_SYSTEM)
    _, arc = find_synch_arc(system, "Z", "t", "p")
    q = translate_transfer(system, "Z", arc)
    assert q.places[WATCH] == 1 and MOVED in q.places
    self_loop = "syh_w__m__Z_t__Z_p__Z_p"
    assert self_loop in q.transitions  # not a synch-pair of Q_S, but a real binding
    assert q.post[self_loop] == {MOVED: 1, "c__Z__t__p": 1}
    with pytest.raises(ValueError):
        find_synch_arc(system, "Z", "i", "enter")  # numeric arc


@pytest.mark.skipif(_verifypn() is None, reason="verifypn not found (set SAN_VERIFYPN)")
@pytest.mark.parametrize(
    "model, population, arc, n, expected",
    [
        ("example_fig1.json", {"X": 1, "Y": 3}, ("Y", "q1", "u1"), 3, True),  # Example 3
        ("example_fig1.json", {"X": 1, "Y": 3}, ("Y", "q1", "u1"), 4, False),
        ("example_fig1.json", {"X": 1, "Y": 1}, ("Y", "u1", "q2"), 1, True),
        (TRANSFER_SYSTEM, None, ("Y", "b", "t"), 1, True),
        (TRANSFER_SYSTEM, None, ("Y", "b", "t"), 2, False),  # no moving round the cycle
        (TRANSFER_SYSTEM, None, ("Y", "t", "a"), 2, False),
        (TRANSFER_SYSTEM, None, ("Z", "t", "p"), 2, True),  # self-loop binding (2, 2)
        (TRANSFER_SYSTEM, None, ("Z", "t", "p"), 3, False),
    ],
)
def test_transfer_verdicts(model, population, arc, n, expected):
    from san.parser import parse_system
    from san.tapaal import verify_transfer

    system = parse_system(model) if isinstance(model, dict) else load_system(MODELS / model)
    result, output = verify_transfer(system, *arc, n, population)
    assert result.verdict is expected, output
