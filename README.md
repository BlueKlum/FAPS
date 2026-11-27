# FAPS – Synchronised Agent Nets

Tooling for the 02264 FAPS project. A Synchronised Agent Net (SAN) is read from JSON
(format: [models/README.md](models/README.md)), translated into a plain place/transition
net Q_S (Section 4.2 of the report), and written as PNML together with the properties of
Section 4 as TAPAAL queries. `san verify` runs these queries with TAPAAL's `verifypn`.

Models in `models/`: `example_fig1` (Fig. 1), `metro` and `metro_faulty` (Fig. 4),
`container_terminal` (Fig. 5).

## Setup

Requires Python 3.10+ and [TAPAAL](https://www.tapaal.net) 4.0.4.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
$env:SAN_VERIFYPN = "C:\path\to\tapaal-4.0.4-win64"   # TAPAAL directory or bin\verifypn64.exe
```

## Properties

The properties of Section 4.1, checked as the CTL formulas of Table 5:

| Property | CTL formula | Query |
|---|---|---|
| M^k_f reachable | `EF final` | `FinalReachable` |
| Boundedness | `AG ⋀_τ ⋀_{p∈P_τ} p ≤ k_τ` | `Bounded` |
| Soundness 1: option to complete | `AG EF final` | `OptionToComplete` |
| Soundness 2: proper completion | `AG (¬final≥ ∨ rest0)` | `ProperCompletion` |
| Soundness 3: t not dead (liveness) | `EF fireable(entry(τ, t))` | `Live__τ__t` |
| Transfer n agents over a | `EF (have_σ = 1 ∧ c_a ≥ n)` on Q^a_S | `Transfer__τ__src__dst__n` |

A system is sound when soundness 1–3 hold. `FinalReachable`, `Bounded` and the transfer
queries are reported but are not part of soundness.

## Reproducing the results

Each command translates the model, runs every query through `verifypn` and prints the
verdicts. It exits with 0 if the system is sound, 2 if it is not, and 1 on errors.

```powershell
san verify models\example_fig1.json -k X=1,Y=1
san verify models\example_fig1.json -k X=1,Y=3
san verify models\container_terminal.json
san verify models\metro.json -p K=1,n=2
san verify models\metro_faulty.json -p K=1,n=2
```

Expected results:

| Model | Setting | Final reachable | Option to complete | Proper completion | Bounded | Live | Sound |
|---|---|:-:|:-:|:-:|:-:|:-:|:-:|
| example_fig1 | X=1, Y=1 | ✓ | ✗ | ✓ | ✓ | 4/5 | no |
| example_fig1 | X=1, Y=3 | ✓ | ✗ | ✓ | ✓ | 5/5 | no |
| container_terminal | default (5, 5, 1, 2) | ✓ | ✗ | ✓ | ✓ | 23/23 | no |
| metro | K=1, n=0 | ✓ | ✓ | ✓ | ✓ | 38/68 | no |
| metro | (K, n) ∈ {(1,1), (1,2), (1,3), (2,1), (2,2), (2,4), (3,3)} | ✓ | ✓ | ✓ | ✓ | 68/68 | yes |
| metro_faulty | K=1, n=2 | ✓ | ✗ | ✓ | ✓ | 68/68 | no |

The metro rows are `san verify models\metro.json -p K=<K>,n=<n>`. The container-terminal
row is for the model at commit `7ac1475`.

The transfer property is checked with `--transfer TYPE:SOURCE:TARGET:N` for the synch-arc
(SOURCE, TARGET) of net TYPE. The example from Section 4.1, whether a crane can load three
containers onto a truck in one step, gives TRUE:

```powershell
san verify models\container_terminal.json --transfer Container:cleared:loadTruck:3
```

Useful options: `-v` lists every liveness query, `--raw` prints the `verifypn` output, and
`--keep DIR` keeps the generated net and queries. To produce the files only, for example
to open them in the TAPAAL GUI:

```powershell
san translate models\metro.json -p K=1,n=2 -o out\metro.pnml   # writes metro.pnml + metro.queries.xml
```

`pytest` runs the tests, including the TAPAAL checks when `verifypn` is found.
