# FAPS – Synchronised Agent Nets

Tooling for the 02264 FAPS project: parse **Synchronised Agent Nets (SAN)**, check
them directly on their reachability graph, and translate them into a plain
place/transition net (Section 4.6 of the report) that can be exported as PNML for TAPAAL.

## Layout

```
models/                     SAN models in JSON (format: models/README.md)
  example_fig1.json         running example, Fig. 1 / Examples 1-7
  container_terminal.json   container terminal, Fig. 4
  metro.json                driverless metro, Fig. 3 (parameters K, n)
  metro_faulty.json         metro faulty variant (steward shutdown not synchronised)
  pnml/                     exported P/T nets + TAPAAL queries (default populations)
src/san/
  model.py                  Arc, Transition, AgentNet, AgentSystem   (Def. 1, 4)
  parser.py                 JSON -> AgentSystem
  validation.py             well-formedness, |Part(l)| >= 2, i/o places (Def. 1, 2, 4)
  steps.py                  steps and Sync(l)                         (Def. 4)
  semantics.py              bindings, firing rule, step rule          (Def. 3, 5)
  ptnet.py                  plain P/T net with weights + read arcs
  translate.py              S -> Q_S with lock / acq / syh / rel      (Sec. 4.6, Table 1)
  analysis/reachability.py  RG(S, k)                                  (Def. 6)
  analysis/properties.py    boundedness, dead transitions, soundness  (Sec. 4)
  export/pnml.py            PNML for TAPAAL (read arcs -> self-loops)
  export/dot.py             Graphviz rendering of RG (cf. Fig. 2)
  export/queries.py         Section 4 properties as TAPAAL (MCC XML) queries
  tapaal.py                 run verifypn and collect verdicts
  cli.py                    `san` command line
tests/                      tests based on the examples in the report
```

## Setup

```sh
python -m venv .venv
.venv\Scripts\activate          # Windows  (source .venv/bin/activate elsewhere)
pip install -e ".[dev]"
pytest
```

## Usage

```sh
san info models/example_fig1.json                    # structure, steps, validation
san check models/example_fig1.json -k X=1,Y=3        # RG + soundness, with counterexample
san check models/example_fig1.json --witness         # also print a shortest complete run
san translate models/container_terminal.json -o out/ct.pnml   # P/T net for TAPAAL
san rg models/example_fig1.json -o out/rg.dot        # reachability graph as DOT
san check models/metro.json -p K=2,n=2               # set model parameters
san verify models/metro.json -p K=3,n=3              # verify with TAPAAL (see below)
```

### Verifying with TAPAAL

`san translate` writes `<name>.pnml` plus `<name>.queries.xml`: the properties of Section 4
as MCC-XML queries, which TAPAAL's GUI and `verifypn` can both read. `san verify` translates
the model, runs every query through `verifypn` and reports the verdicts. Point it at TAPAAL
once per shell:

```powershell
$env:SAN_VERIFYPN = "C:\path\to\tapaal-4.0.4-win64"   # the directory or bin\verifypn64.exe
san verify models\metro_faulty.json
```

| Query | Formula on Q_S | Section |
|-------|----------------|---------|
| `FinalReachable` | EF (lock=1 ∧ ⋀ o_τ = k_τ) | Def. 6 |
| `OptionToComplete` | AG EF final | 4.3 (1) |
| `ProperCompletion` | AG (lock=1 ∧ ⋀ o_τ ≥ k_τ → all other places empty) | 4.3 (2) |
| `Bounded` | AG ⋀ p ≤ k_τ | 4.1 |
| `Live__τ__t` | EF is-fireable(entry transitions of the steps containing t) | 4.2, 4.3 (3) |

There is no deadlock query: a step whose synch-arcs can all bind 0 agents is always enabled,
so a stuck marking need not be a deadlock. `OptionToComplete` is the right check.

`models/pnml/` holds the exported nets and queries for the default populations. Regenerate a
file with `san translate models/<name>.json -o models/pnml/<name>.pnml`.

Without installing, run `python -m san ...` from `src/`.

`san check` exits with code 0 if the system is sound, 2 if it is not, and 1 on errors.

## Notes

* The test `test_translation_preserves_reachable_markings` checks the correctness claim of
  Section 4.6: the stable markings of Q_S (`lock = 1`) are exactly the vertices of RG(S, k).
* Queries on the TAPAAL net must include `lock = 1` so that they only look at stable markings.
* Explicit exploration grows quickly: the container terminal with population (5, 5, 1, 2) has
  about 274k markings and takes about 12 s in Python, against 0.4 s in TAPAAL.

## Analysis results

Produced on 2026-11-23 with `san check` (explicit reachability graph) and `san verify`
(TAPAAL 4.0.4, `verifypn64`). For every row below, both tools give the same verdict on every
property, and this is also covered by `tests/test_tapaal.py`.

### Summary

| Model | Population k | \|RG\| markings / edges | Final reachable | Option to complete | Proper completion | Bounded | Live transitions | Sound |
|---|---|---:|:-:|:-:|:-:|:-:|:-:|:-:|
| example_fig1 | X=1, Y=1 | 7 / 14 | ✓ | ✗ (2 stuck) | ✓ | ✓ | 4/5 | **no** |
| example_fig1 | X=1, Y=3 | 21 / 56 | ✓ | ✗ (12 stuck) | ✓ | ✓ | 5/5 | **no** |
| container_terminal | 5 containers, 5 trucks, 1 ship, 2 cranes | 274,008 / 1,528,704 | ✓ | ✗ (191,586 stuck) | ✓ | ✓ | 23/23 | **no** |
| metro | K=1, n=2 | 4,111 / 13,698 | ✓ | ✓ | ✓ | ✓ | 68/68 | **yes** |
| metro_faulty | K=1, n=2 | 5,880 / 20,507 | ✓ | ✗ (288 stuck) | ✓ | ✓ | 68/68 | **no** |

Proper completion and boundedness hold for every model, as Lemma 1 predicts: every
transition preserves the number of agents, so no place can exceed k_τ and a marking that
covers M^k_f must equal it.

### Example (Fig. 1)

* **k = (1, 1):** reproduces Fig. 2 exactly (7 markings, stuck markings `p2 q1` and `p3 q1`).
  The counterexample is the one step `α{t1, u1}` with binding (0, 0), which leaves the
  Y-agent behind in `q1`. `u2` is dead because it needs two Y-agents. L = {αβ}.
* **k = (1, 3):** `u2` becomes live, but the system is still unsound for the same reason.
  The reachability graph stays below the bound of 30 from Proposition 1.

### Container terminal (Fig. 4)

Not sound. The shortest path to a stuck marking has only two steps:

```
startLoading{Ship.startLoading} ; depart{Ship.depart}
-> Container: yard(5) | Truck: depot(5) | Ship: sailed | Crane: ready(2)
```

The ship can sail before any container has been loaded, and then `loadShip` and `heavyLift`
can never fire again, so the containers can never reach `onShip`. Two other causes are
confirmed by stuck markings in the reachability graph:

* **Cranes leave early** (18,711 stuck markings): `startShift`, `startShift`, `endShift`,
  `endShift` sends both cranes off duty with every container still in the yard.
* **Trucks leave empty** (456 stuck markings): `loadTruck` with binding (0, 0) lets each of
  the 5 trucks drive off empty, and once all trucks are at `end`, no container can leave
  `cleared`.

All three come from local transitions (`depart`, `endShift`) and zero bindings (`loadTruck`)
that do not check whether containers are still waiting. All 23 transitions are live.

### Metro (Fig. 3)

Validated against the report. `tests/test_metro.py` replays Table 2 row by row (every
firing, binding and marking of all six agent types) and confirms that its 40 firings are
the shortest complete run with exactly one door alarm.

| K | n | \|RG\| markings | Explicit | TAPAAL | Sound | Note |
|---|---|---:|---:|---:|:-:|---|
| 1 | 0 | 69 | 0.1 s | 0.1 s | no | 30 dead transitions (see below) |
| 1 | 1 | 871 | 0.1 s | 0.1 s | yes | |
| 1 | 2 | 4,111 | 0.2 s | 0.1 s | yes | setting of Table 2 |
| 1 | 3 | 13,037 | 0.8 s | 0.2 s | yes | |
| 2 | 1 | 12,873 | 0.9 s | 0.2 s | yes | |
| 2 | 2 | 63,899 | 4.7 s | 1.0 s | yes | |
| 2 | 4 | – | – | 10.9 s | yes | TAPAAL only |
| 3 | 3 | – | – | 18.2 s | yes | TAPAAL only |

With **n = 0** the final marking is always reachable, but 30 transitions are dead. These are
every passenger, obstruction, alarm and steward transition, plus the Train's `closeDoor1/2`
and `lockDoors1/2`, which are only reachable after an obstruction. This matches the caption
of Fig. 3 ("for n = 0 the obstruction transitions are omitted"). For n ≥ 1 the model is
sound for every population checked, including several trains sharing the track.

### Metro, faulty variant

The Steward's `shutdown` is a local transition (`goOffDuty`), as described in the report.
The system is not sound (288 stuck markings). The shortest counterexample (14 steps) is:

```
setup ; onDuty (Control) ; onDuty (Steward) ; goOffDuty ; install ; arrive ; dispatch ;
open (0,0) ; approach (1,1) ; warn ; stepIn ; obstructed ; obstructed ; doorAlarm
-> Train: alarm | Control: alarmRaised | Steward: final | Door: frontBusy, rearFree | ...
```

The steward has gone off duty, so `callSteward` and `reactivate` can never fire and the train
stays in `alarm` forever. All transitions are still live, so only the option to complete
fails.

### Reproducing

```powershell
$env:SAN_VERIFYPN = "C:\path\to\tapaal-4.0.4-win64"
san check  models\container_terminal.json           # explicit, with counterexample
san verify models\metro.json -p K=3,n=3             # TAPAAL
pytest                                              # includes the cross-checks
```

## Next steps

* Synchronisation-based properties (Section 4.4) and LTLf checking on the RG (Proposition 2).
