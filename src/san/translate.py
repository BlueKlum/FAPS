"""Translate an agent system S into a plain P/T net Q_S (Section 4.2, Table 2).

* Every place of every agent net becomes a place ``<type>_<place>``.
* A global place ``lock`` (initially 1 token) makes every step atomic.
* A *plain* step (no synch-pairs) becomes one transition that consumes the numeric
  input of the step, produces its numeric output and reads ``lock``.
* Any other step sigma becomes
    - ``acq``: consumes the numeric input and ``lock``, produces ``have``;
    - ``syh`` for every synch-pair (p, q): moves one agent p -> q, reads ``have``;
    - ``rel``: consumes ``have``, produces the numeric output and returns ``lock``.
  The number of ``syh`` firings is the binding.

An agent may be moved on again within one lock cycle: with synch-arcs (p, t), (t, q),
(q, t) and (t, r), the moves p -> q and q -> r send one agent from p to r. As the report
argues, this is harmless. A step contains one transition per net, so both moves belong
to the same t. Their net effect, one agent out of p and one into r, is the balanced
binding b(p, t) = b(t, r) = 1, and that binding is enabled whenever p was marked. So the
stable markings reachable in Q_S are still exactly the vertices of RG(S, k).
Self-loops (p, t), (t, p) get no ``syh`` transition, since moving p -> p does nothing.

Moves do matter when bindings are counted. The transfer property therefore uses its own
net, built by :func:`translate_transfer`.
"""

from __future__ import annotations

import re
from collections import Counter

from san.model import AgentSystem, Arc
from san.ptnet import PTNet
from san.steps import Step, enumerate_steps

LOCK = "lock"

_ID_RE = re.compile(r"[^A-Za-z0-9_]")


def _sanitize(s: str) -> str:
    return _ID_RE.sub("_", s)


def place_id(tau: str, place: str) -> str:
    return _sanitize(f"{tau}_{place}")


def step_id(step: Step) -> str:
    label = step.label if step.label is not None else "eps"
    body = "__".join(f"{tau}_{t}" for tau, t in step.transitions)
    return _sanitize(f"{label}__{body}")


def numeric_pre(system: AgentSystem, step: Step) -> Counter[str]:
    out: Counter[str] = Counter()
    for tau, t in step.transitions:
        for arc in system.nets[tau].inputs(t):
            if not arc.is_synch:
                out[place_id(tau, arc.source)] += arc.weight
    return out


def numeric_post(system: AgentSystem, step: Step) -> Counter[str]:
    out: Counter[str] = Counter()
    for tau, t in step.transitions:
        for arc in system.nets[tau].outputs(t):
            if not arc.is_synch:
                out[place_id(tau, arc.target)] += arc.weight
    return out


def synch_pairs(system: AgentSystem, step: Step) -> list[tuple[str, str]]:
    """Pairs (p, q), p != q, with some t in the step having synch-arcs (p, t) and (t, q)."""
    pairs: list[tuple[str, str]] = []
    for tau, t in step.transitions:
        net = system.nets[tau]
        for a_in in net.synch_inputs(t):
            for a_out in net.synch_outputs(t):
                if a_in.source != a_out.target:
                    pair = (place_id(tau, a_in.source), place_id(tau, a_out.target))
                    if pair not in pairs:
                        pairs.append(pair)
    return pairs


def entry_transition(system: AgentSystem, step: Step) -> str:
    """The Q_S transition whose firing starts ``step``: t_sigma if plain, else acq_sigma.

    Since rel_sigma can always complete a started step, ``step`` occurs in RG(S, k)
    exactly if this transition is fireable in some reachable marking of Q_S.
    """
    sid = step_id(step)
    return sid if not synch_pairs(system, step) else f"acq__{sid}"


def entry_transitions(system: AgentSystem) -> dict[tuple[str, str], list[str]]:
    """For every agent transition (tau, t): the Q_S transitions starting a step containing it."""
    out: dict[tuple[str, str], list[str]] = {
        (tau, t): [] for tau, net in system.nets.items() for t in net.transitions
    }
    for step in enumerate_steps(system):
        name = entry_transition(system, step)
        for tt in step.transitions:
            out[tt].append(name)
    return out


WATCH = "watch"
MOVED = "moved"


def counter_id(tau: str, arc: Arc) -> str:
    return _sanitize(f"c__{tau}__{arc.source}__{arc.target}")


def watched_have_id(step: Step) -> str:
    return f"have_w__{step_id(step)}"


def find_synch_arc(system: AgentSystem, tau: str, source: str, target: str) -> tuple[str, Arc]:
    """The synch-arc (source, target) of net ``tau`` and the transition it is incident to."""
    if tau not in system.nets:
        raise ValueError(f"unknown agent type {tau!r}")
    net = system.nets[tau]
    for arc in net.arcs:
        if arc.source == source and arc.target == target:
            if not arc.is_synch:
                raise ValueError(f"arc ({source}, {target}) of {tau} is not a synch-arc")
            t = target if target in net.transitions else source
            return t, arc
    raise ValueError(f"net {tau} has no arc ({source}, {target})")


def translate_transfer(
    system: AgentSystem, tau: str, arc: Arc, population: dict[str, int] | None = None
) -> PTNet:
    """Build Q^a_S for the transfer property on the synch-arc ``arc`` of net ``tau``.

    Q^a_S is Q_S plus a *watched* copy of every step sigma that contains the transition t
    of ``arc``. The copy can start only once (it consumes the token in ``watch``):

    * ``acq_w`` consumes the numeric input of sigma, ``lock`` and ``watch``, produces ``have_w``;
    * ``syh_w`` for every pair (p, q) of synch-arcs (p, t'), (t', q) of a t' in sigma,
      *including* p = q, moves one agent from p into the sink ``moved`` and reads ``have_w``.
      If the pair belongs to t and uses ``arc``, it also adds a token to ``c_a``.

    Agents moved by ``syh_w`` cannot be moved again, so at most m(p) agents leave every
    source place p, and every sequence of moves is a balanced binding that is enabled in
    the stable marking before ``acq_w``. Hence ``EF (have_w = 1 and c_a >= n)`` holds iff
    some step of RG(S, k) containing t has b_t(arc) >= n. The watched copy is never
    released, so Q^a_S is only meant for this query.
    """
    t = arc.target if arc.target in system.nets[tau].transitions else arc.source
    q = translate(system, population)
    counter = counter_id(tau, arc)
    q.add_place(WATCH, 1)
    q.add_place(MOVED, 0)
    q.add_place(counter, 0)

    for step in enumerate_steps(system):
        if (tau, t) not in step.transitions:
            continue
        sid = step_id(step)
        have = watched_have_id(step)
        acq = f"acq_w__{sid}"
        q.add_place(have, 0)
        q.add_transition(acq)
        for p, w in numeric_pre(system, step).items():
            q.add_input(p, acq, w)
        q.add_input(LOCK, acq)
        q.add_input(WATCH, acq)
        q.add_output(acq, have)

        for tau2, t2 in step.transitions:
            net = system.nets[tau2]
            for a_in in net.synch_inputs(t2):
                for a_out in net.synch_outputs(t2):
                    src = place_id(tau2, a_in.source)
                    name = f"syh_w__{sid}__{src}__{place_id(tau2, a_out.target)}"
                    q.add_transition(name)
                    q.add_input(src, name)
                    q.add_output(name, MOVED)
                    q.add_read(have, name)
                    if tau2 == tau and t2 == t and arc in (a_in, a_out):
                        q.add_output(name, counter)
    return q


def translate(system: AgentSystem, population: dict[str, int] | None = None) -> PTNet:
    """Build Q_S. ``population`` only sets the initial marking (M^k_0 plus the lock token)."""
    pop = system.resolve_population(population)
    q = PTNet(name=_sanitize(system.name))

    for tau, net in system.nets.items():
        for p in net.places:
            q.add_place(place_id(tau, p), pop[tau] if p == net.initial else 0)
    q.add_place(LOCK, 1)

    for step in enumerate_steps(system):
        sid = step_id(step)
        pre, post = numeric_pre(system, step), numeric_post(system, step)
        pairs = synch_pairs(system, step)

        if not pairs:
            q.add_transition(sid)
            for p, w in pre.items():
                q.add_input(p, sid, w)
            for p, w in post.items():
                q.add_output(sid, p, w)
            q.add_read(LOCK, sid)
            continue

        have = f"have__{sid}"
        acq, rel = f"acq__{sid}", f"rel__{sid}"
        q.add_place(have, 0)

        q.add_transition(acq)
        for p, w in pre.items():
            q.add_input(p, acq, w)
        q.add_input(LOCK, acq)
        q.add_output(acq, have)

        for p, r in pairs:
            syh = f"syh__{sid}__{p}__{r}"
            q.add_transition(syh)
            q.add_input(p, syh)
            q.add_output(syh, r)
            q.add_read(have, syh)

        q.add_transition(rel)
        q.add_input(have, rel)
        for p, w in post.items():
            q.add_output(rel, p, w)
        q.add_output(rel, LOCK)

    return q
