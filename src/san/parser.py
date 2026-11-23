"""Parse agent systems from the JSON model format (see models/README.md)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from san.model import SYNCH, AgentNet, AgentSystem, Arc, Transition


class ModelError(ValueError):
    """Raised when a model file is structurally or semantically invalid."""


def load_system(
    path: str | Path, *, check: bool = True, params: dict[str, int] | None = None
) -> AgentSystem:
    """Load an agent system from a JSON file.

    ``params`` overrides values of the model's ``parameters`` (e.g. ``{"K": 2}``).
    With ``check=True`` (default) the system must also pass :func:`san.validation.validate`
    (well-formedness, |Part(l)| >= 2 for synchronising labels, ...).
    """
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ModelError(f"{path}: invalid JSON: {exc}") from exc
    if isinstance(data, dict):
        data.setdefault("name", path.stem)
    return parse_system(data, check=check, params=params)


def parse_system(
    data: dict[str, Any], *, check: bool = True, params: dict[str, int] | None = None
) -> AgentSystem:
    if not isinstance(data, dict):
        raise ModelError("model must be a JSON object")
    nets_data = data.get("nets")
    if not isinstance(nets_data, dict) or not nets_data:
        raise ModelError("model needs a non-empty 'nets' object")

    parameters = _parse_parameters(data.get("parameters", {}), params)
    nets = {tau: _parse_net(tau, nd, parameters) for tau, nd in nets_data.items()}

    sigma = data.get("synchronising", [])
    if not isinstance(sigma, list) or not all(isinstance(s, str) for s in sigma):
        raise ModelError("'synchronising' must be a list of label strings")

    raw_population = data.get("population", {})
    if not isinstance(raw_population, dict):
        raise ModelError("'population' must be an object mapping agent type to count")
    population: dict[str, int] = {}
    for tau, k in raw_population.items():
        if tau not in nets:
            raise ModelError(f"population refers to unknown agent type {tau!r}")
        population[tau] = evaluate(k, parameters, f"population of {tau!r}")

    system = AgentSystem(
        name=str(data.get("name", "agent_system")),
        nets=nets,
        synchronising=frozenset(sigma),
        population=population,
        description=str(data.get("description", "")),
        parameters=parameters,
    )

    if check:
        from san.validation import validate

        errors = [i for i in validate(system) if i.severity == "error"]
        if errors:
            raise ModelError("invalid agent system:\n" + "\n".join(f"  - {e}" for e in errors))
    return system


# ---------------------------------------------------------------- parameters
_EXPR_RE = re.compile(r"^\s*(?:(\d+)\s*\*?\s*)?([A-Za-z_]\w*)?\s*$")


def _parse_parameters(raw: Any, overrides: dict[str, int] | None) -> dict[str, int]:
    if not isinstance(raw, dict):
        raise ModelError("'parameters' must map parameter names to integers")
    params = dict(raw)
    if overrides:
        unknown = set(overrides) - set(params)
        if unknown:
            raise ModelError(f"unknown parameters {sorted(unknown)}; model declares {sorted(params)}")
        params.update(overrides)
    for name, value in params.items():
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise ModelError(f"parameter {name!r} must be a non-negative integer")
    return params


def evaluate(expr: Any, params: dict[str, int], where: str) -> int:
    """Evaluate a count: an integer, or a string ``"c"``, ``"P"``, ``"cP"`` or ``"c*P"``."""
    if isinstance(expr, int) and not isinstance(expr, bool):
        if expr < 0:
            raise ModelError(f"{where}: must be non-negative, got {expr}")
        return expr
    if isinstance(expr, str):
        m = _EXPR_RE.match(expr)
        if m and (m.group(1) or m.group(2)):
            coeff = int(m.group(1)) if m.group(1) else 1
            if m.group(2) is None:
                return coeff
            if m.group(2) not in params:
                raise ModelError(f"{where}: unknown parameter {m.group(2)!r} in {expr!r}")
            return coeff * params[m.group(2)]
    raise ModelError(f"{where}: {expr!r} is not a count (integer, 'K', '2K' or '2*K')")


# ---------------------------------------------------------------------- nets
def _parse_net(tau: str, nd: Any, params: dict[str, int]) -> AgentNet:
    where = f"net {tau!r}"
    if not isinstance(nd, dict):
        raise ModelError(f"{where}: must be an object")

    places = nd.get("places")
    if not isinstance(places, list) or not all(isinstance(p, str) for p in places):
        raise ModelError(f"{where}: 'places' must be a list of strings")
    if len(set(places)) != len(places):
        raise ModelError(f"{where}: duplicate place names")

    tdata = nd.get("transitions", {})
    if not isinstance(tdata, dict):
        raise ModelError(f"{where}: 'transitions' must map transition name to label (or null)")
    transitions: dict[str, Transition] = {}
    for name, label in tdata.items():
        if label is not None and not isinstance(label, str):
            raise ModelError(f"{where}: label of {name!r} must be a string or null")
        if name in places:
            raise ModelError(f"{where}: {name!r} is both a place and a transition")
        transitions[name] = Transition(name, label)

    if not places and not transitions:
        raise ModelError(f"{where}: P and T cannot both be empty")

    arcs: list[Arc] = []
    seen: set[tuple[str, str]] = set()
    for raw in nd.get("arcs", []):
        src, dst, ann = _parse_arc(where, raw)
        if ann != SYNCH:
            ann = evaluate(ann, params, f"{where}: annotation of {src}->{dst}")
        forward = src in places and dst in transitions
        backward = src in transitions and dst in places
        if not (forward or backward):
            raise ModelError(f"{where}: arc {src}->{dst} must connect a place and a transition")
        if (src, dst) in seen:
            raise ModelError(f"{where}: duplicate arc {src}->{dst}")
        seen.add((src, dst))
        if ann == 0:
            continue  # a parameterised weight of 0 means the arc is absent
        arcs.append(Arc(src, dst, ann))

    initial, final = nd.get("initial"), nd.get("final")
    for role, p in (("initial", initial), ("final", final)):
        if p not in places:
            raise ModelError(f"{where}: {role} place {p!r} is not a place of the net")

    return AgentNet(tau, list(places), transitions, arcs, initial, final)


def _parse_arc(where: str, raw: Any) -> tuple[Any, Any, Any]:
    if isinstance(raw, dict):
        src, dst, ann = raw.get("from"), raw.get("to"), raw.get("annotation", 1)
    elif isinstance(raw, list) and len(raw) in (2, 3):
        src, dst = raw[0], raw[1]
        ann = raw[2] if len(raw) == 3 else 1
    else:
        raise ModelError(
            f"{where}: arc {raw!r} must be [source, target] or [source, target, annotation]"
        )
    if not isinstance(src, str) or not isinstance(dst, str):
        raise ModelError(f"{where}: arc endpoints must be strings: {raw!r}")
    if ann == 0 or (isinstance(ann, int) and not isinstance(ann, bool) and ann < 0):
        raise ModelError(f"{where}: annotation of {src}->{dst} must be an integer >= 1 or '*'")
    if isinstance(ann, bool) or not isinstance(ann, (int, str)):
        raise ModelError(f"{where}: annotation of {src}->{dst} must be an integer >= 1 or '*'")
    return src, dst, ann
