"""Properties of Section 4, checked on an explicit reachability graph."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field

from san.analysis.reachability import Edge, ReachabilityGraph


# ------------------------------------------------------------------ helpers
def can_reach(rg: ReachabilityGraph, targets: Iterable[int]) -> set[int]:
    """States from which some state in ``targets`` is reachable (backward BFS)."""
    preds: list[list[int]] = [[] for _ in rg.states]
    for e in rg.edges:
        preds[e.dst].append(e.src)
    seen = set(targets)
    queue = deque(seen)
    while queue:
        j = queue.popleft()
        for i in preds[j]:
            if i not in seen:
                seen.add(i)
                queue.append(i)
    return seen


def shortest_path(rg: ReachabilityGraph, targets: Iterable[int], start: int | None = None) -> list[Edge] | None:
    """Shortest edge sequence from ``start`` (default M^k_0) to any target state."""
    targets = set(targets)
    start = rg.initial if start is None else start
    if start in targets:
        return []
    parent: dict[int, Edge] = {}
    seen = {start}
    queue = deque([start])
    while queue:
        i = queue.popleft()
        for e in rg.successors(i):
            if e.dst in seen:
                continue
            seen.add(e.dst)
            parent[e.dst] = e
            if e.dst in targets:
                path = [e]
                while path[-1].src != start:
                    path.append(parent[path[-1].src])
                return path[::-1]
            queue.append(e.dst)
    return None


def shortest_run_with_label_count(
    rg: ReachabilityGraph, label: str, count: int
) -> list[Edge] | None:
    """Shortest run M^k_0 -> M^k_f containing exactly ``count`` steps labelled ``label``.

    BFS on the product of RG(S, k) with a counter 0..count.
    """
    if rg.final is None:
        return None
    start = (rg.initial, 0)
    parent: dict[tuple[int, int], tuple[tuple[int, int], Edge]] = {}
    seen = {start}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        state, c = node
        if state == rg.final and c == count:
            path: list[Edge] = []
            while node != start:
                node, e = parent[node]
                path.append(e)
            return path[::-1]
        for e in rg.successors(state):
            c2 = c + (e.step.label == label)
            nxt = (e.dst, c2)
            if c2 <= count and nxt not in seen:
                seen.add(nxt)
                parent[nxt] = (node, e)
                queue.append(nxt)
    return None


def trace(path: Iterable[Edge]) -> list[str]:
    """Labels of the steps of a path with silent steps removed."""
    return [e.step.label for e in path if e.step.label is not None]


# --------------------------------------------------------------- properties
def is_bounded(rg: ReachabilityGraph) -> bool:
    """Section 4.1: every place of type tau holds at most k_tau agents."""
    sem = rg.semantics
    for m in rg.states:
        for tau, local in zip(sem.types, m):
            if any(c > rg.population[tau] for c in local):
                return False
    return True


def stuck_states(rg: ReachabilityGraph) -> list[int]:
    """Markings from which the final marking is not reachable (Definition 6)."""
    if rg.final is None:
        return list(range(len(rg)))
    ok = can_reach(rg, [rg.final])
    return [i for i in range(len(rg)) if i not in ok]


def dead_transitions(rg: ReachabilityGraph) -> list[tuple[str, str]]:
    """Section 4.2: transitions that occur in no step of any edge of RG(S, k)."""
    fired = {tt for e in rg.edges for tt in e.step.transitions}
    system = rg.semantics.system
    return [
        (tau, t) for tau, net in system.nets.items() for t in net.transitions if (tau, t) not in fired
    ]


@dataclass
class SoundnessReport:
    option_to_complete: bool
    proper_completion: bool
    no_dead_transitions: bool
    stuck: list[int] = field(default_factory=list)
    improper: list[int] = field(default_factory=list)
    dead: list[tuple[str, str]] = field(default_factory=list)

    @property
    def sound(self) -> bool:
        return self.option_to_complete and self.proper_completion and self.no_dead_transitions


def check_soundness(rg: ReachabilityGraph) -> SoundnessReport:
    """Section 4.3: option to complete, proper completion, absence of dead transitions."""
    stuck = stuck_states(rg)
    final = rg.final_marking
    improper = [
        i
        for i, m in enumerate(rg.states)
        if m != final
        and all(c >= f for loc, floc in zip(m, final) for c, f in zip(loc, floc))
    ]
    dead = dead_transitions(rg)
    return SoundnessReport(
        option_to_complete=not stuck,
        proper_completion=not improper,
        no_dead_transitions=not dead,
        stuck=stuck,
        improper=improper,
        dead=dead,
    )
