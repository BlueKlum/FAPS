"""Explicit-state model checking directly on the agent-system semantics."""

from san.analysis.properties import (
    SoundnessReport,
    check_soundness,
    dead_transitions,
    is_bounded,
    shortest_path,
    shortest_run_with_label_count,
    stuck_states,
    trace,
)
from san.analysis.reachability import Edge, ReachabilityGraph, build_reachability_graph

__all__ = [
    "Edge",
    "ReachabilityGraph",
    "build_reachability_graph",
    "SoundnessReport",
    "check_soundness",
    "dead_transitions",
    "is_bounded",
    "shortest_path",
    "shortest_run_with_label_count",
    "stuck_states",
    "trace",
]
