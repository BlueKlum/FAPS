"""TAPAAL / verifypn queries (MCC XML property format) for the properties of Section 4.

All queries refer to the translated net Q_S (see :mod:`san.translate`). Markings of
Q_S that are in the middle of a step have ``lock = 0``, so state properties are
restricted to stable markings with ``lock = 1``.

Deadlock queries are deliberately absent: a step whose synch-arcs may all carry 0
agents is always enabled (in S and in Q_S), so "stuck" must be checked as AG EF final.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from san.model import AgentSystem
from san.translate import LOCK, entry_transitions, place_id

MCC_NS = "http://mcc.lip6.fr/"


@dataclass
class Query:
    id: str
    description: str
    formula: ET.Element
    expected_for_sound: bool  # the verdict a sound system must get


# ----------------------------------------------------------- formula helpers
def _el(tag: str, *children: ET.Element) -> ET.Element:
    e = ET.Element(tag)
    e.extend(children)
    return e


def _cmp(op: str, place: str, value: int) -> ET.Element:
    tokens = _el("tokens-count", _leaf("place", place))
    return _el(f"integer-{op}", tokens, _leaf("integer-constant", str(value)))


def _leaf(tag: str, text: str) -> ET.Element:
    e = ET.Element(tag)
    e.text = text
    return e


def _and(*xs: ET.Element) -> ET.Element:
    return xs[0] if len(xs) == 1 else _el("conjunction", *xs)


def _or(*xs: ET.Element) -> ET.Element:
    return xs[0] if len(xs) == 1 else _el("disjunction", *xs)


def _not(x: ET.Element) -> ET.Element:
    return _el("negation", x)


def EF(x: ET.Element) -> ET.Element:
    return _el("exists-path", _el("finally", x))


def AG(x: ET.Element) -> ET.Element:
    return _el("all-paths", _el("globally", x))


# ------------------------------------------------------------------- queries
def build_queries(system: AgentSystem, population: dict[str, int] | None = None) -> list[Query]:
    pop = system.resolve_population(population)
    stable = _cmp("eq", LOCK, 1)
    final = _and(
        stable, *(_cmp("eq", place_id(tau, net.final), pop[tau]) for tau, net in system.nets.items())
    )
    final_covered = _and(
        stable, *(_cmp("ge", place_id(tau, net.final), pop[tau]) for tau, net in system.nets.items())
    )
    others_empty = _and(
        *(
            _cmp("eq", place_id(tau, p), 0)
            for tau, net in system.nets.items()
            for p in net.places
            if p != net.final
        )
    )
    bounded = _and(
        *(
            _cmp("le", place_id(tau, p), pop[tau])
            for tau, net in system.nets.items()
            for p in net.places
        )
    )

    queries = [
        Query("FinalReachable", "The final marking M^k_f is reachable", EF(final), True),
        Query(
            "OptionToComplete",
            "Soundness 1: from every reachable marking the final marking is reachable",
            AG(EF(final)),
            True,
        ),
        Query(
            "ProperCompletion",
            "Soundness 2: a stable marking covering M^k_f equals M^k_f",
            AG(_or(_not(final_covered), others_empty)),
            True,
        ),
        Query("Bounded", "Section 4.1: no place of type tau holds more than k_tau agents", AG(bounded), True),
    ]

    for (tau, t), names in entry_transitions(system).items():
        if not names:
            continue
        fireable = _el("is-fireable", *(_leaf("transition", n) for n in names))
        queries.append(
            Query(
                f"Live__{tau}__{t}",
                f"Soundness 3 / liveness: {tau}.{t} occurs in some step of RG(S,k)",
                EF(fireable),
                True,
            )
        )
    return queries


def queries_to_xml(queries: list[Query]) -> ET.ElementTree:
    root = ET.Element("property-set", xmlns=MCC_NS)
    for q in queries:
        prop = ET.SubElement(root, "property")
        ET.SubElement(prop, "id").text = q.id
        ET.SubElement(prop, "description").text = q.description
        ET.SubElement(prop, "formula").append(q.formula)
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    return tree


def write_queries(queries: list[Query], path: str | Path) -> None:
    queries_to_xml(queries).write(str(path), encoding="utf-8", xml_declaration=True)
