"""Firing semantics of agent systems (Definitions 3 and 5).

A global marking is stored as a tuple of per-type count vectors, in the order of
``system.types`` and, inside a type, in the order of ``net.places``. This makes
markings hashable so they can be used as reachability-graph vertices.
"""

from __future__ import annotations

from collections.abc import Iterator
from itertools import product

from san.model import AgentNet, AgentSystem
from san.steps import Step, enumerate_steps

LocalMarking = tuple[int, ...]
GlobalMarking = tuple[LocalMarking, ...]
Binding = tuple[int, ...]
"""Binding of one transition: counts on its synch input arcs, then on its synch output arcs."""
StepBinding = tuple[Binding, ...]
"""Binding theta of a step: one :data:`Binding` per transition of the step, in step order."""


def compositions(n: int, k: int) -> Iterator[tuple[int, ...]]:
    """All ways to write ``n`` as an ordered sum of ``k`` non-negative integers."""
    if k == 0:
        if n == 0:
            yield ()
        return
    if k == 1:
        yield (n,)
        return
    for first in range(n + 1):
        for rest in compositions(n - first, k - 1):
            yield (first, *rest)


class Semantics:
    def __init__(self, system: AgentSystem) -> None:
        self.system = system
        self.types = system.types
        self.type_index = {tau: i for i, tau in enumerate(self.types)}
        self.place_index = {
            tau: {p: i for i, p in enumerate(net.places)} for tau, net in system.nets.items()
        }
        self.steps = enumerate_steps(system)

    # ----------------------------------------------------------------- markings
    def initial_marking(self, population: dict[str, int]) -> GlobalMarking:
        return self._marking_at(population, lambda net: net.initial)

    def final_marking(self, population: dict[str, int]) -> GlobalMarking:
        return self._marking_at(population, lambda net: net.final)

    def _marking_at(self, population, place_of) -> GlobalMarking:
        out = []
        for tau in self.types:
            net = self.system.nets[tau]
            m = [0] * len(net.places)
            m[self.place_index[tau][place_of(net)]] = population.get(tau, 0)
            out.append(tuple(m))
        return tuple(out)

    def count(self, marking: GlobalMarking, tau: str, place: str) -> int:
        return marking[self.type_index[tau]][self.place_index[tau][place]]

    def format_marking(self, marking: GlobalMarking) -> str:
        parts = []
        for tau, m in zip(self.types, marking):
            net = self.system.nets[tau]
            tokens = [p if c == 1 else f"{p}({c})" for p, c in zip(net.places, m) if c]
            parts.append(f"{tau}: {', '.join(tokens) if tokens else '-'}")
        return " | ".join(parts)

    # --------------------------------------------------------- single transition
    def bindings(self, tau: str, t: str, m: LocalMarking) -> Iterator[tuple[Binding, LocalMarking]]:
        """Yield every balanced binding ``b`` with ``m[t, b>`` together with the successor ``m'``."""
        net = self.system.nets[tau]
        idx = self.place_index[tau]

        # Numeric arcs: their weight is fixed, check them once.
        for arc in net.inputs(t):
            if not arc.is_synch and m[idx[arc.source]] < arc.weight:
                return

        s_in = net.synch_inputs(t)
        s_out = net.synch_outputs(t)
        ranges = [range(m[idx[a.source]] + 1) for a in s_in]
        for ins in product(*ranges):
            for outs in compositions(sum(ins), len(s_out)):
                yield ins + outs, self._fire(net, idx, t, m, ins, outs)

    @staticmethod
    def _fire(net: AgentNet, idx, t: str, m: LocalMarking, ins, outs) -> LocalMarking:
        new = list(m)
        si = so = 0
        for arc in net.inputs(t):
            if arc.is_synch:
                new[idx[arc.source]] -= ins[si]
                si += 1
            else:
                new[idx[arc.source]] -= arc.weight
        for arc in net.outputs(t):
            if arc.is_synch:
                new[idx[arc.target]] += outs[so]
                so += 1
            else:
                new[idx[arc.target]] += arc.weight
        return tuple(new)

    # ---------------------------------------------------------------------- steps
    def step_firings(
        self, step: Step, marking: GlobalMarking
    ) -> Iterator[tuple[StepBinding, GlobalMarking]]:
        """All (theta, M') with M[step, theta>M' (Definition 5)."""
        options = []
        for tau, t in step.transitions:
            opts = list(self.bindings(tau, t, marking[self.type_index[tau]]))
            if not opts:
                return
            options.append(opts)
        for combo in product(*options):
            new = list(marking)
            for (tau, _), (_, m_tau) in zip(step.transitions, combo):
                new[self.type_index[tau]] = m_tau
            yield tuple(b for b, _ in combo), tuple(new)

    def successors(
        self, marking: GlobalMarking
    ) -> Iterator[tuple[Step, StepBinding, GlobalMarking]]:
        for step in self.steps:
            for theta, succ in self.step_firings(step, marking):
                yield step, theta, succ
