"""Command line interface: ``san info|check|translate|rg <model.json>``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from san.analysis import build_reachability_graph, check_soundness, is_bounded, shortest_path, trace
from san.export import rg_to_dot, write_pnml
from san.parser import ModelError, load_system
from san.steps import enumerate_steps
from san.translate import translate
from san.validation import validate


def _assignments(text: str | None) -> dict[str, int] | None:
    """Parse ``X=1,Y=3``."""
    if not text:
        return None
    out: dict[str, int] = {}
    for part in text.split(","):
        name, _, value = part.partition("=")
        if not value:
            raise argparse.ArgumentTypeError(f"bad population entry {part!r}, expected TYPE=N")
        out[name.strip()] = int(value)
    return out


def cmd_info(args) -> int:
    system = load_system(args.model, check=False, params=_assignments(args.param))
    print(f"System {system.name}: {system.description}".rstrip(": "))
    print(f"  types:          {', '.join(system.types)}")
    print(f"  synchronising:  {', '.join(sorted(system.synchronising)) or '-'}")
    print(f"  local labels:   {', '.join(sorted(system.local_labels)) or '-'}")
    if system.parameters:
        print(f"  parameters:     {system.parameters}")
    print(f"  population:     {system.resolve_population()}")
    for tau, net in system.nets.items():
        print(f"  net {tau}: |P|={len(net.places)} |T|={len(net.transitions)} "
              f"|F|={len(net.arcs)} i={net.initial} o={net.final}")
    steps = enumerate_steps(system)
    print(f"  steps ({len(steps)}):")
    for s in steps:
        print(f"    {s}")
    issues = validate(system)
    print("  validation:     " + ("ok" if not issues else ""))
    for i in issues:
        print(f"    {i}")
    return 1 if any(i.severity == "error" for i in issues) else 0


def cmd_check(args) -> int:
    system = load_system(args.model, params=_assignments(args.param))
    rg = build_reachability_graph(system, _assignments(args.population), max_states=args.max_states)
    print(f"population {rg.population}")
    print(f"RG: {len(rg)} markings, {len(rg.edges)} edges")
    print(f"bounded:              {is_bounded(rg)}")
    report = check_soundness(rg)
    print(f"final reachable:      {rg.final is not None}")
    print(f"option to complete:   {report.option_to_complete} ({len(report.stuck)} stuck markings)")
    print(f"proper completion:    {report.proper_completion}")
    print(f"no dead transitions:  {report.no_dead_transitions}")
    for tau, t in report.dead:
        print(f"    dead: {tau}.{t}")
    print(f"SOUND:                {report.sound}")

    if report.stuck:
        path = shortest_path(rg, report.stuck)
        print("\nshortest path to a stuck marking:")
        _print_path(rg, path)
    if rg.final is not None and args.witness:
        print("\nshortest complete run:")
        _print_path(rg, shortest_path(rg, [rg.final]))
    return 0 if report.sound else 2


def _print_path(rg, path) -> None:
    print(f"  0  {rg.fmt(rg.initial)}")
    for n, e in enumerate(path, 1):
        binding = " ".join(str(b) for b in e.binding if b)
        print(f"  {n:<2} {e.step} {binding}".rstrip())
        print(f"       -> {rg.fmt(e.dst)}")
    print(f"  trace: {' '.join(trace(path)) or '(empty)'}")


def cmd_translate(args) -> int:
    system = load_system(args.model, params=_assignments(args.param))
    q = translate(system, _assignments(args.population))
    out = Path(args.output or Path(args.model).with_suffix(".pnml").name)
    write_pnml(q, out)
    print(f"wrote {out}  {q.stats()}")
    if not args.no_queries:
        from san.export.queries import build_queries, write_queries

        qpath = out.with_suffix(".queries.xml")
        queries = build_queries(system, _assignments(args.population))
        write_queries(queries, qpath)
        print(f"wrote {qpath}  ({len(queries)} queries)")
    return 0


def cmd_verify(args) -> int:
    from san.tapaal import verify

    system = load_system(args.model, params=_assignments(args.param))
    pop = system.resolve_population(_assignments(args.population))
    results, output = verify(
        system, pop, verifypn=args.verifypn, workdir=args.keep, timeout=args.timeout
    )
    if args.raw:
        print(output)
    print(f"verifypn on {system.name}, population {pop}")
    width = max(len(r.query.id) for r in results)
    failed = [r for r in results if not r.ok]
    for r in results:
        if args.verbose or not r.ok or not r.query.id.startswith("Live__"):
            verdict = {True: "TRUE", False: "FALSE", None: "NO ANSWER"}[r.verdict]
            print(f"  {r.query.id:<{width}}  {verdict:<9}  {'' if r.ok else '<-- ' + r.query.description}")
    live = [r for r in results if r.query.id.startswith("Live__")]
    print(f"  live transitions: {sum(r.ok for r in live)}/{len(live)}")
    unanswered = [r for r in results if r.verdict is None]
    if unanswered:
        print(f"  {len(unanswered)} queries unanswered (run with --raw to see verifypn output)")
        return 1
    sound = all(r.ok for r in results if r.query.id != "FinalReachable")
    print(f"SOUND: {sound}")
    return 0 if not failed else 2


def cmd_rg(args) -> int:
    system = load_system(args.model, params=_assignments(args.param))
    rg = build_reachability_graph(system, _assignments(args.population), max_states=args.max_states)
    dot = rg_to_dot(rg, show_self_loops=args.self_loops)
    if args.output:
        Path(args.output).write_text(dot, encoding="utf-8")
        print(f"wrote {args.output} ({len(rg)} markings)")
    else:
        print(dot)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="san", description="Synchronised Agent Nets toolkit")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp, population=True):
        sp.add_argument("model", help="path to a model JSON file")
        sp.add_argument("-p", "--param", help="set model parameters, e.g. K=2,n=3")
        if population:
            sp.add_argument("-k", "--population", help="override population, e.g. X=1,Y=3")

    sp = sub.add_parser("info", help="show the structure, steps and validation of a model")
    common(sp, population=False)
    sp.set_defaults(func=cmd_info)

    sp = sub.add_parser("check", help="build RG(S,k) and check boundedness/soundness")
    common(sp)
    sp.add_argument("--max-states", type=int, default=1_000_000)
    sp.add_argument("--witness", action="store_true", help="print a shortest complete run")
    sp.set_defaults(func=cmd_check)

    sp = sub.add_parser("translate", help="translate to a plain P/T net (PNML, for TAPAAL)")
    common(sp)
    sp.add_argument("-o", "--output", help="output .pnml file")
    sp.add_argument("--no-queries", action="store_true", help="do not write <output>.queries.xml")
    sp.set_defaults(func=cmd_translate)

    sp = sub.add_parser("verify", help="translate and verify the Section 4 properties with TAPAAL")
    common(sp)
    sp.add_argument("--verifypn", help="verifypn binary or TAPAAL directory (or set SAN_VERIFYPN)")
    sp.add_argument("--keep", metavar="DIR", help="keep the generated .pnml/.xml in DIR")
    sp.add_argument("--timeout", type=int, default=600, help="seconds (default 600)")
    sp.add_argument("-v", "--verbose", action="store_true", help="list every liveness query")
    sp.add_argument("--raw", action="store_true", help="print raw verifypn output")
    sp.set_defaults(func=cmd_verify)

    sp = sub.add_parser("rg", help="write the reachability graph as Graphviz DOT")
    common(sp)
    sp.add_argument("-o", "--output", help="output .dot file (default: stdout)")
    sp.add_argument("--self-loops", action="store_true", help="include silent self-loops")
    sp.add_argument("--max-states", type=int, default=100_000)
    sp.set_defaults(func=cmd_rg)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (ModelError, ValueError, RuntimeError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
