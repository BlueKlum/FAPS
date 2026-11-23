"""Graphviz rendering of a reachability graph (cf. Fig. 2)."""

from __future__ import annotations

from san.analysis.properties import stuck_states
from san.analysis.reachability import ReachabilityGraph


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def rg_to_dot(rg: ReachabilityGraph, *, show_self_loops: bool = False) -> str:
    stuck = set(stuck_states(rg))
    lines = ["digraph RG {", "  rankdir=LR;", '  node [shape=box, fontname="Helvetica"];']
    lines.append('  start [shape=point]; start -> s0;')
    for i in range(len(rg)):
        attrs = [f'label="{_esc(rg.fmt(i))}"']
        if i == rg.final:
            attrs.append("peripheries=2")
        elif i in stuck:
            attrs.append("style=dashed")
        lines.append(f"  s{i} [{', '.join(attrs)}];")
    for e in rg.edges:
        if e.is_self_loop and not show_self_loops:
            continue
        label = e.step.label if e.step.label is not None else "eps"
        binding = [b for b in e.binding if b]
        if binding:
            label += ", " + " ".join(str(b) for b in binding)
        style = "bold" if e.step.is_synchronised else ("dashed" if e.step.label is None else "solid")
        lines.append(f'  s{e.src} -> s{e.dst} [label="{_esc(label)}", style={style}];')
    lines.append("}")
    return "\n".join(lines)
