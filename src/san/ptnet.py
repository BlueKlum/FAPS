"""A plain place/transition net with weighted arcs and read arcs.

This is the target of the translation in :mod:`san.translate`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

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

    def stats(self) -> dict[str, int]:
        return {
            "places": len(self.places),
            "transitions": len(self.transitions),
            "arcs": sum(len(v) for v in self.pre.values())
            + sum(len(v) for v in self.post.values()),
            "read_arcs": sum(len(v) for v in self.read.values()),
        }
