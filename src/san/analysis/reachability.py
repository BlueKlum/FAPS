"""Reachability graph RG(S, k) (Definition 6)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from san.model import AgentSystem
from san.semantics import GlobalMarking, Semantics, StepBinding
from san.steps import Step


@dataclass(frozen=True)
class Edge:
    src: int
    step: Step
    binding: StepBinding
    dst: int

    @property
    def is_self_loop(self) -> bool:
        return self.src == self.dst


@dataclass
class ReachabilityGraph:
    semantics: Semantics
    population: dict[str, int]
    states: list[GlobalMarking] = field(default_factory=list)
    index: dict[GlobalMarking, int] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    out_edges: list[list[int]] = field(default_factory=list)
    final_marking: GlobalMarking = ()
    initial: int = 0

    @property
    def final(self) -> int | None:
        """Index of the final marking M^k_f, or None if it is not reachable."""
        return self.index.get(self.final_marking)

    def add_state(self, m: GlobalMarking) -> tuple[int, bool]:
        if m in self.index:
            return self.index[m], False
        i = len(self.states)
        self.states.append(m)
        self.index[m] = i
        self.out_edges.append([])
        return i, True

    def successors(self, i: int) -> list[Edge]:
        return [self.edges[e] for e in self.out_edges[i]]

    def fmt(self, i: int) -> str:
        return self.semantics.format_marking(self.states[i])

    def __len__(self) -> int:
        return len(self.states)


def build_reachability_graph(
    system: AgentSystem,
    population: dict[str, int] | None = None,
    *,
    max_states: int | None = 1_000_000,
    keep_self_loops: bool = True,
) -> ReachabilityGraph:
    """Explore RG(S, k) breadth-first from M^k_0."""
    sem = Semantics(system)
    pop = system.resolve_population(population)
    rg = ReachabilityGraph(sem, pop, final_marking=sem.final_marking(pop))
    rg.add_state(sem.initial_marking(pop))

    queue = deque([0])
    while queue:
        i = queue.popleft()
        for step, theta, succ in sem.successors(rg.states[i]):
            j, new = rg.add_state(succ)
            if new:
                if max_states is not None and len(rg) > max_states:
                    raise RuntimeError(
                        f"reachability graph exceeds {max_states} states; "
                        "use a smaller population or raise max_states"
                    )
                queue.append(j)
            if i == j and not keep_self_loops:
                continue
            rg.out_edges[i].append(len(rg.edges))
            rg.edges.append(Edge(i, step, theta, j))
    return rg
