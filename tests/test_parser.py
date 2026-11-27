import copy

import pytest

from san import ModelError, load_system, parse_system
from tests.conftest import MODELS

BASE = {
    "synchronising": ["a"],
    "nets": {
        "X": {
            "places": ["i", "o"],
            "initial": "i",
            "final": "o",
            "transitions": {"t": "a"},
            "arcs": [["i", "t"], ["t", "o"]],
        },
        "Y": {
            "places": ["i", "o"],
            "initial": "i",
            "final": "o",
            "transitions": {"t": "a"},
            "arcs": [["i", "t", "*"], ["t", "o", "*"]],
        },
    },
}


@pytest.mark.parametrize("path", sorted(MODELS.glob("*.json")), ids=lambda p: p.name)
def test_all_models_load(path):
    system = load_system(path)
    assert system.nets


def test_fig1_structure(fig1):
    assert fig1.types == ["X", "Y"]
    assert fig1.synchronising == {"alpha"}
    assert fig1.nets["Y"].transitions["v"].is_silent
    # Example 2
    assert fig1.nets["Y"].f_minus("u2") == fig1.nets["Y"].f_plus("u2") == 2
    assert fig1.nets["Y"].f_minus("u1") == fig1.nets["Y"].f_plus("u1") == 0


def test_valid_base():
    parse_system(BASE)


def test_not_well_formed():
    data = copy.deepcopy(BASE)
    data["nets"]["X"]["arcs"] = [["i", "t", 2], ["t", "o", 1]]
    with pytest.raises(ModelError, match="not well-formed"):
        parse_system(data)


def test_sync_label_needs_two_participants():
    data = copy.deepcopy(BASE)
    data["nets"]["Y"]["transitions"] = {"t": "b"}
    with pytest.raises(ModelError, match="participating"):
        parse_system(data)


@pytest.mark.parametrize(
    "arc, msg",
    [
        (["i", "o"], "place and a transition"),
        (["i", "t", 0], "annotation"),
        (["i", "t", "?"], "annotation"),
        (["i", "nope"], "place and a transition"),
    ],
)
def test_bad_arcs(arc, msg):
    data = copy.deepcopy(BASE)
    data["nets"]["X"]["arcs"].append(arc)
    with pytest.raises(ModelError, match=msg):
        parse_system(data)


def test_initial_place_with_preset_rejected():
    data = copy.deepcopy(BASE)
    data["nets"]["X"]["transitions"]["back"] = None
    data["nets"]["X"]["arcs"] += [["o", "back"], ["back", "i"]]
    with pytest.raises(ModelError, match="initial place"):
        parse_system(data)


def test_metro_parameter_scaling():
    system = load_system(MODELS / "metro.json", params={"K": 2, "n": 3})
    assert system.resolve_population()["Door"] == 4
    shutdown = {a.source: a.weight for a in system.nets["Door"].inputs("shutdown")}
    assert shutdown == {"locked": 4}
