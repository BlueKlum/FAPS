"""Steps of an agent system (Definition 4)."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

from san.model import AgentSystem


@dataclass(frozen=True)
class Step:
    """A step: a single local/silent transition, or one l-transition per net in Part(l)."""

    label: str | None
    transitions: tuple[tuple[str, str], ...]  # (agent type, transition name)

    @property
    def is_synchronised(self) -> bool:
        return len(self.transitions) > 1

    def __str__(self) -> str:
        label = self.label if self.label is not None else "eps"
        body = ", ".join(f"{tau}.{t}" for tau, t in self.transitions)
        return f"{label}{{{body}}}"


def enumerate_steps(system: AgentSystem) -> list[Step]:
    """All steps of ``system``: {t} for lambda(t) not in Sigma, plus Sync(l) for l in Sigma."""
    steps: list[Step] = []
    for tau, net in system.nets.items():
        for t in net.transitions.values():
            if t.label is None or t.label not in system.synchronising:
                steps.append(Step(t.label, ((tau, t.name),)))

    for label in sorted(system.synchronising):
        part = system.participants(label)
        choices = [[(tau, t.name) for t in system.nets[tau].with_label(label)] for tau in part]
        for combo in product(*choices):
            steps.append(Step(label, tuple(combo)))
    return steps
