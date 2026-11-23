from san import Semantics, enumerate_steps
from san.analysis import (
    build_reachability_graph,
    check_soundness,
    is_bounded,
    shortest_path,
    stuck_states,
    trace,
)


def _steps(system):
    return {frozenset(s.transitions) for s in enumerate_steps(system)}


def test_example4_steps(fig1):
    assert _steps(fig1) == {
        frozenset({("X", "t1"), ("Y", "u1")}),
        frozenset({("X", "t1"), ("Y", "u2")}),
        frozenset({("X", "t2")}),
        frozenset({("Y", "v")}),
    }


def test_example3_bindings(fig1):
    sem = Semantics(fig1)
    m = (3, 0, 0)  # Y: q1=3
    results = dict(sem.bindings("Y", "u1", m))
    assert set(results) == {(0, 0), (1, 1), (2, 2), (3, 3)}
    assert results[(2, 2)] == (1, 2, 0)
    assert results[(0, 0)] == m
    # u2 needs two agents in q1
    assert list(sem.bindings("Y", "u2", (1, 0, 0))) == []
    assert dict(sem.bindings("Y", "u2", (3, 0, 0))) == {(): (1, 2, 0)}


def test_example5_step(fig1):
    sem = Semantics(fig1)
    m0 = sem.initial_marking({"X": 1, "Y": 3})
    step = next(s for s in sem.steps if s.transitions == (("X", "t1"), ("Y", "u1")))
    firings = dict(sem.step_firings(step, m0))
    assert firings[((), (2, 2))] == ((0, 1, 0), (1, 2, 0))


def test_example6_reachability_graph(fig1):
    rg = build_reachability_graph(fig1, {"X": 1, "Y": 1})
    assert len(rg) == 7  # Fig. 2
    assert rg.final is not None
    stuck = {rg.fmt(i) for i in stuck_states(rg)}
    assert stuck == {"X: p2 | Y: q1", "X: p3 | Y: q1"}
    path = shortest_path(rg, [rg.final])
    assert trace(path) == ["alpha", "beta"]
    assert is_bounded(rg)
    report = check_soundness(rg)
    assert not report.option_to_complete
    assert report.proper_completion


def test_proposition1_bound(fig1):
    # |RG| <= C(3,1) * C(5,3) = 30 for k = (1, 3)
    rg = build_reachability_graph(fig1, {"X": 1, "Y": 3})
    assert len(rg) <= 30
