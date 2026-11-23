"""Data model for agent nets and agent systems (Definitions 1 and 4)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Union

SYNCH = "*"
"""Annotation of a synch-arc: any number of agents (including 0) may move along it."""

Annotation = Union[int, str]
"""An arc annotation: an integer ``a >= 1`` or :data:`SYNCH`."""


@dataclass(frozen=True)
class Arc:
    source: str
    target: str
    annotation: Annotation = 1

    @property
    def is_synch(self) -> bool:
        return self.annotation == SYNCH

    @property
    def weight(self) -> int:
        """Numeric annotation, or 0 for a synch-arc (it does not count in f^- / f^+)."""
        return 0 if self.is_synch else int(self.annotation)


@dataclass(frozen=True)
class Transition:
    name: str
    label: str | None = None  # None is the silent label epsilon

    @property
    def is_silent(self) -> bool:
        return self.label is None


@dataclass
class AgentNet:
    """Agent net N_tau = (P, T, F, omega, lambda, i, o) of one agent type tau."""

    agent_type: str
    places: list[str]
    transitions: dict[str, Transition]
    arcs: list[Arc]
    initial: str
    final: str

    _pre: dict[str, list[Arc]] = field(init=False, repr=False)
    _post: dict[str, list[Arc]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._pre = {t: [] for t in self.transitions}
        self._post = {t: [] for t in self.transitions}
        for arc in self.arcs:
            if arc.target in self.transitions:
                self._pre[arc.target].append(arc)
            elif arc.source in self.transitions:
                self._post[arc.source].append(arc)

    def inputs(self, t: str) -> list[Arc]:
        """Arcs (p, t) entering ``t``."""
        return self._pre[t]

    def outputs(self, t: str) -> list[Arc]:
        """Arcs (t, p) leaving ``t``."""
        return self._post[t]

    def synch_inputs(self, t: str) -> list[Arc]:
        return [a for a in self._pre[t] if a.is_synch]

    def synch_outputs(self, t: str) -> list[Arc]:
        return [a for a in self._post[t] if a.is_synch]

    def f_minus(self, t: str) -> int:
        """Sum of numeric annotations entering ``t`` (Definition 2)."""
        return sum(a.weight for a in self._pre[t])

    def f_plus(self, t: str) -> int:
        """Sum of numeric annotations leaving ``t`` (Definition 2)."""
        return sum(a.weight for a in self._post[t])

    def with_label(self, label: str | None) -> list[Transition]:
        """T^l_tau: the transitions of this net carrying ``label``."""
        return [t for t in self.transitions.values() if t.label == label]

    @property
    def labels(self) -> set[str]:
        return {t.label for t in self.transitions.values() if t.label is not None}


@dataclass
class AgentSystem:
    """Agent system S = (Sigma, (N_tau)_{tau in Theta}) (Definition 4)."""

    name: str
    nets: dict[str, AgentNet]
    synchronising: frozenset[str]
    population: dict[str, int] = field(default_factory=dict)
    description: str = ""
    parameters: dict[str, int] = field(default_factory=dict)

    @property
    def types(self) -> list[str]:
        """Theta, in declaration order."""
        return list(self.nets)

    @property
    def labels(self) -> set[str]:
        """Lambda: every non-silent label used by some transition, plus Sigma."""
        out: set[str] = set(self.synchronising)
        for net in self.nets.values():
            out |= net.labels
        return out

    @property
    def local_labels(self) -> set[str]:
        return self.labels - self.synchronising

    def participants(self, label: str) -> list[str]:
        """Part(l): the agent types having at least one l-transition."""
        return [tau for tau, net in self.nets.items() if net.with_label(label)]

    def resolve_population(self, override: dict[str, int] | None = None) -> dict[str, int]:
        """Population k for every type: the override, else the model's default, else 0."""
        pop = {tau: self.population.get(tau, 0) for tau in self.nets}
        if override:
            unknown = set(override) - set(self.nets)
            if unknown:
                raise ValueError(f"unknown agent types in population: {sorted(unknown)}")
            pop.update(override)
        if any(v < 0 for v in pop.values()):
            raise ValueError("population counts must be non-negative")
        return pop
