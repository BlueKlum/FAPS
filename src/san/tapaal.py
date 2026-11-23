"""Run TAPAAL's verifypn engine on a translated agent system."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from san.export.pnml import write_pnml
from san.export.queries import Query, build_queries, write_queries
from san.model import AgentSystem
from san.translate import translate

ENV_VAR = "SAN_VERIFYPN"
_RESULT_RE = re.compile(r"^FORMULA\s+(\S+)\s+(TRUE|FALSE)", re.MULTILINE)


@dataclass
class QueryResult:
    query: Query
    verdict: bool | None  # None: verifypn gave no answer

    @property
    def ok(self) -> bool:
        return self.verdict == self.query.expected_for_sound


def find_verifypn(explicit: str | None = None) -> str:
    """Locate verifypn: explicit path, then $SAN_VERIFYPN, then PATH."""
    for candidate in (explicit, os.environ.get(ENV_VAR)):
        if candidate:
            path = Path(candidate)
            if path.is_dir():  # allow pointing at the TAPAAL install directory
                for name in ("bin/verifypn64.exe", "bin/verifypn64", "bin/verifypn"):
                    if (path / name).exists():
                        return str(path / name)
            elif path.exists():
                return str(path)
            raise FileNotFoundError(f"verifypn not found at {candidate}")
    for name in ("verifypn64", "verifypn"):
        found = shutil.which(name)
        if found:
            return found
    raise FileNotFoundError(
        f"verifypn not found; pass --verifypn or set {ENV_VAR} to the TAPAAL directory or binary"
    )


def verify(
    system: AgentSystem,
    population: dict[str, int] | None = None,
    *,
    verifypn: str | None = None,
    workdir: str | Path | None = None,
    timeout: int | None = 600,
) -> tuple[list[QueryResult], str]:
    """Translate ``system``, run all queries through verifypn, return results and raw output."""
    exe = find_verifypn(verifypn)
    queries = build_queries(system, population)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(workdir) if workdir else Path(tmp)
        out.mkdir(parents=True, exist_ok=True)
        model, qfile = out / f"{system.name}.pnml", out / f"{system.name}.queries.xml"
        write_pnml(translate(system, population), model)
        write_queries(queries, qfile)
        indices = ",".join(str(i) for i in range(1, len(queries) + 1))
        proc = subprocess.run(
            [exe, "-n", "-x", indices, str(model), str(qfile)],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    output = proc.stdout + proc.stderr
    verdicts = {m.group(1): m.group(2) == "TRUE" for m in _RESULT_RE.finditer(output)}
    return [QueryResult(q, verdicts.get(q.id)) for q in queries], output
