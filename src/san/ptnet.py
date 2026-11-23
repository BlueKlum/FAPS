"""A plain place/transition net with weighted arcs and read arcs.

This is the target of the translation in :mod:`san.translate`. It also has a
small explicit-state simulator, used to cross-check the translation in tests.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

Marking = tuple[int, ...]


@dataclass
class PTNet:
    name: str
    places: dict[str, int] = field(default_factory=dict)  # place -> initial tokens
    transitions: list[str] = field(default_factory=list)
    pre: dict[str, dict[str, int]] = field(default_factory=dict)  # t -> {p: weight}
    post: dict[str, dict[str, int]] = field(default_factory=dict)  # t -> {p: weight}
    read: dict[str, set[str]] = field(default_factory=dict)  # t -> places tested (>= 1)

    # ------------------------------------------------------------- construction
    def add_place(self, name: str, tokens: int = 0) -> None:
        if name in self.places:
            raise ValueError(f"duplicate place {name!r}")
        self.places[name] = tokens

    def add_transition(self, name: str) -> None:
        if name in self.pre:
            raise ValueError(f"duplicate transition {name!r}")
        self.transitions.append(name)
        self.pre[name], self.post[name], self.read[name] = {}, {}, set()

    def add_input(self, place: str, transition: str, weight: int = 1) -> None:
        self._check(place, transition)
        self.pre[transition][place] = self.pre[transition].get(place, 0) + weight

    def add_output(self, transition: str, place: str, weight: int = 1) -> None:
        self._check(place, transition)
        self.post[transition][place] = self.post[transition].get(place, 0) + weight

    def add_read(self, place: str, transition: str) -> None:
        self._check(place, transition)
        self.read[transition].add(place)

    def _check(self, place: str, transition: str) -> None:
        if place not in self.places:
            raise KeyError(f"unknown place {place!r}")
        if transition not in self.pre:
            raise KeyError(f"unknown transition {transition!r}")

    # ---------------------------------------------------------------- semantics
    @property
    def place_order(self) -> list[str]:
        return list(self.places)

    def initial_marking(self) -> Marking:
        return tuple(self.places.values())

    def enabled(self, marking: Marking, t: str) -> bool:
        idx = {p: i for i, p in enumerate(self.places)}
        return all(marking[idx[p]] >= w for p, w in self.pre[t].items()) and all(
            marking[idx[p]] >= 1 for p in self.read[t]
        )

    def fire(self, marking: Marking, t: str) -> Marking:
        idx = {p: i for i, p in enumerate(self.places)}
        new = list(marking)
        for p, w in self.pre[t].items():
            new[idx[p]] -= w
        for p, w in self.post[t].items():
            new[idx[p]] += w
        return tuple(new)

    def reachable_markings(self, max_states: int | None = None) -> set[Marking]:
        """Explicit BFS over the reachable markings (only sensible for bounded nets)."""
        start = self.initial_marking()
        seen = {start}
        queue = deque([start])
        while queue:
            m = queue.popleft()
            for t in self.transitions:
                if self.enabled(m, t):
                    m2 = self.fire(m, t)
                    if m2 not in seen:
                        seen.add(m2)
                        if max_states is not None and len(seen) > max_states:
                            raise RuntimeError(f"more than {max_states} reachable markings")
                        queue.append(m2)
        return seen

    def stats(self) -> dict[str, int]:
        return {
            "places": len(self.places),
            "transitions": len(self.transitions),
            "arcs": sum(len(v) for v in self.pre.values())
            + sum(len(v) for v in self.post.values()),
            "read_arcs": sum(len(v) for v in self.read.values()),
        }
