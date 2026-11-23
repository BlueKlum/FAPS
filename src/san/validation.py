"""Static checks on agent systems (Definitions 1, 2 and 4)."""

from __future__ import annotations

from dataclasses import dataclass

from san.model import AgentSystem


@dataclass(frozen=True)
class Issue:
    severity: str  # "error" or "warning"
    where: str
    message: str

    def __str__(self) -> str:
        return f"[{self.severity}] {self.where}: {self.message}"


def validate(system: AgentSystem) -> list[Issue]:
    issues: list[Issue] = []
    for tau, net in system.nets.items():
        where = f"net {tau}"
        # Definition 1: the initial place has empty preset, the final place empty postset.
        if any(a.target == net.initial for a in net.arcs):
            issues.append(Issue("error", where, f"initial place {net.initial!r} has incoming arcs"))
        if any(a.source == net.final for a in net.arcs):
            issues.append(Issue("error", where, f"final place {net.final!r} has outgoing arcs"))
        # Definition 2: well-formedness f^-(t) = f^+(t).
        for t in net.transitions:
            fm, fp = net.f_minus(t), net.f_plus(t)
            if fm != fp:
                issues.append(
                    Issue("error", f"{where}.{t}", f"not well-formed: f-(t)={fm} but f+(t)={fp}")
                )
            if not net.inputs(t) and not net.outputs(t):
                issues.append(Issue("warning", f"{where}.{t}", "transition has no arcs"))

    # Definition 4: |Part(l)| >= 2 for every synchronising label.
    for label in sorted(system.synchronising):
        part = system.participants(label)
        if len(part) < 2:
            issues.append(
                Issue(
                    "error",
                    f"label {label}",
                    f"synchronising label needs >= 2 participating nets, has {part}",
                )
            )
    return issues


def is_well_formed(system: AgentSystem) -> bool:
    return not any(i.severity == "error" for i in validate(system))
