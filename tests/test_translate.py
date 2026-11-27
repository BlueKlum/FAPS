import xml.etree.ElementTree as ET

from san import load_system, translate
from san.export import to_pnml
from san.translate import LOCK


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


def test_pnml_export(fig1):
    q = translate(fig1)
    root = ET.fromstring(ET.tostring(to_pnml(q).getroot()))
    ns = {"p": "http://www.pnml.org/version-2009/grammar/pnml"}
    page = root.find("p:net/p:page", ns)
    assert page is not None
    assert len(page.findall("p:place", ns)) == len(q.places)
    assert len(page.findall("p:transition", ns)) == len(q.transitions)
