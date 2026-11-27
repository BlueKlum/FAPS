"""Command line interface: ``san translate|verify <model.json>``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from san.export import build_queries, write_pnml, write_queries
from san.parser import ModelError, load_system
from san.tapaal import verify, verify_transfer
from san.translate import find_synch_arc, translate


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


def _transfer(text: str) -> tuple[str, str, str, int]:
    """Parse ``TYPE:SOURCE:TARGET:N``, the synch-arc (SOURCE, TARGET) of net TYPE."""
    parts = text.split(":")
    if len(parts) != 4 or not parts[3].isdigit():
        raise argparse.ArgumentTypeError(f"bad transfer {text!r}, expected TYPE:SOURCE:TARGET:N")
    return parts[0], parts[1], parts[2], int(parts[3])


def cmd_translate(args) -> int:
    system = load_system(args.model, params=_assignments(args.param))
    q = translate(system, _assignments(args.population))
    out = Path(args.output or Path(args.model).with_suffix(".pnml").name)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_pnml(q, out)
    print(f"wrote {out}  {q.stats()}")
    if not args.no_queries:
        qpath = out.with_suffix(".queries.xml")
        queries = build_queries(system, _assignments(args.population))
        write_queries(queries, qpath)
        print(f"wrote {qpath}  ({len(queries)} queries)")
    return 0


def cmd_verify(args) -> int:
    system = load_system(args.model, params=_assignments(args.param))
    pop = system.resolve_population(_assignments(args.population))
    for tau, source, target, _ in args.transfer or []:
        find_synch_arc(system, tau, source, target)  # fail before running verifypn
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
    for tau, source, target, n in args.transfer or []:
        r, out = verify_transfer(
            system, tau, source, target, n, pop,
            verifypn=args.verifypn, workdir=args.keep, timeout=args.timeout,
        )
        if args.raw:
            print(out)
        verdict = {True: "TRUE", False: "FALSE", None: "NO ANSWER"}[r.verdict]
        print(f"  {r.query.id:<{width}}  {verdict:<9}  ({r.query.description})")
        results.append(r)
    unanswered = [r for r in results if r.verdict is None]
    if unanswered:
        print(f"  {len(unanswered)} queries unanswered (run with --raw to see verifypn output)")
        return 1
    # Soundness = conditions 1-3 of Section 4.1; the other queries only need an answer.
    print(f"SOUND: {not failed}")
    return 0 if not failed else 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="san", description="Synchronised Agent Nets toolkit")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("model", help="path to a model JSON file")
        sp.add_argument("-p", "--param", help="set model parameters, e.g. K=2,n=3")
        sp.add_argument("-k", "--population", help="override population, e.g. X=1,Y=3")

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
    sp.add_argument(
        "--transfer",
        type=_transfer,
        action="append",
        metavar="TYPE:SOURCE:TARGET:N",
        help="also check that N agents can move over the synch-arc (SOURCE, TARGET) of TYPE in one step",
    )
    sp.set_defaults(func=cmd_verify)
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
