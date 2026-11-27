"""TAPAAL / verifypn queries (MCC XML property format) for the properties of Section 4.1.

The CTL formulas are those of Table 5 of the report, with the marking predicates

    stable  := lock = 1
    final   := stable and AND_tau o_tau = k_tau
    final>= := stable and AND_tau o_tau >= k_tau
    rest0   := AND_tau AND_{p in P_tau, p != o_tau} p = 0

All queries refer to the translated net Q_S (see :mod:`san.translate`), except the
transfer query, which refers to Q^a_S (:func:`san.translate.translate_transfer`).

Deadlock queries are deliberately absent: a step whose synch-arcs may all carry 0
agents is always enabled (in S and in Q_S), so "stuck" must be checked as AG EF final.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from san.model import AgentSystem, Arc
from san.steps import enumerate_steps
from san.translate import LOCK, counter_id, entry_transitions, place_id, watched_have_id

MCC_NS = "http://mcc.lip6.fr/"


@dataclass
class Query:
    id: str
    description: str
    formula: ET.Element
    expected_for_sound: bool | None  # verdict a sound system must get; None: not a soundness condition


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
    final_geq = _and(
        stable, *(_cmp("ge", place_id(tau, net.final), pop[tau]) for tau, net in system.nets.items())
    )
    rest0 = _and(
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
        Query("FinalReachable", "M^k_f reachable: EF final", EF(final), None),
        Query(
            "OptionToComplete",
            "Soundness 1, option to complete: AG EF final",
            AG(EF(final)),
            True,
        ),
        Query(
            "ProperCompletion",
            "Soundness 2, proper completion: AG (not final>= or rest0)",
            AG(_or(_not(final_geq), rest0)),
            True,
        ),
        Query("Bounded", "Boundedness: AG AND_tau AND_p p <= k_tau", AG(bounded), None),
    ]

    for (tau, t), names in entry_transitions(system).items():
        if not names:
            continue
        fireable = _el("is-fireable", *(_leaf("transition", n) for n in names))
        queries.append(
            Query(
                f"Live__{tau}__{t}",
                f"Soundness 3, absence of dead transitions (liveness): {tau}.{t} is not dead",
                EF(fireable),
                True,
            )
        )
    return queries


def transfer_query(system: AgentSystem, tau: str, arc: Arc, n: int) -> Query:
    """Transfer n agents over the synch-arc ``arc`` of net ``tau``: EF (have_sigma = 1 and c_a >= n).

    Checked on Q^a_S. ``have_sigma`` is the place of the watched copy of a step containing
    the transition of ``arc``; there is one such place per step, so the formula takes the
    disjunction over them.
    """
    t = arc.target if arc.target in system.nets[tau].transitions else arc.source
    haves = [
        _cmp("eq", watched_have_id(step), 1)
        for step in enumerate_steps(system)
        if (tau, t) in step.transitions
    ]
    formula = EF(_and(_or(*haves), _cmp("ge", counter_id(tau, arc), n)))
    return Query(
        f"Transfer__{tau}__{arc.source}__{arc.target}__{n}",
        f"Transfer {n} agents over the synch-arc ({arc.source}, {arc.target}) of {tau}",
        formula,
        None,
    )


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
