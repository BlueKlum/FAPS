import xml.etree.ElementTree as ET

import pytest

from san import load_system, translate
from san.analysis import build_reachability_graph
from san.export import to_pnml
from san.translate import LOCK, place_id
from tests.conftest import MODELS


def _stable_projection(system, q):
    """Stable reachable markings of Q_S, projected to the agent places."""
    order = q.place_order
    lock = order.index(LOCK)
    cols = [[order.index(place_id(tau, p)) for p in net.places] for tau, net in system.nets.items()]
    return {
        tuple(tuple(m[c] for c in col) for col in cols)
        for m in q.reachable_markings(max_states=200_000)
        if m[lock] == 1
    }


def test_example7_structure(fig1):
    q = translate(fig1, {"X": 1, "Y": 3})
    names = set(q.transitions)
    assert "beta__X_t2" in names
    assert "alpha__X_t1__Y_u2" in names  # plain synchronised step
    assert {"acq__alpha__X_t1__Y_u1", "rel__alpha__X_t1__Y_u1"} <= names
    assert "syh__alpha__X_t1__Y_u1__Y_q1__Y_q2" in names
    assert q.pre["alpha__X_t1__Y_u2"] == {"X_p1": 1, "Y_q1": 2}
    assert q.post["alpha__X_t1__Y_u2"] == {"X_p2": 1, "Y_q2": 2}
    assert q.places[LOCK] == 1 and q.places["Y_q1"] == 3


@pytest.mark.parametrize(
    "model, population",
    [
        ("example_fig1.json", {"X": 1, "Y": 1}),
        ("example_fig1.json", {"X": 1, "Y": 3}),
        ("example_fig1.json", {"X": 2, "Y": 2}),
        ("container_terminal.json", {"Container": 2, "Truck": 1, "Ship": 1, "Crane": 2}),
    ],
)
def test_translation_preserves_reachable_markings(model, population):
    """Correctness claim of Section 4.6: stable markings of Q_S = vertices of RG(S, k)."""
    system = load_system(MODELS / model)
    rg = build_reachability_graph(system, population)
    q = translate(system, population)
    assert _stable_projection(system, q) == set(rg.states)


def test_translation_preserves_reachable_markings_metro():
    system = load_system(MODELS / "metro.json", params={"K": 1, "n": 1})
    rg = build_reachability_graph(system)
    assert _stable_projection(system, translate(system)) == set(rg.states)


def test_pnml_export(fig1):
    q = translate(fig1)
    root = ET.fromstring(ET.tostring(to_pnml(q).getroot()))
    ns = {"p": "http://www.pnml.org/version-2009/grammar/pnml"}
    page = root.find("p:net/p:page", ns)
    assert page is not None
    assert len(page.findall("p:place", ns)) == len(q.places)
    assert len(page.findall("p:transition", ns)) == len(q.transitions)
