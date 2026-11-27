# Models

Each file describes one agent system `S = (Σ, (N_τ)_{τ∈Θ})` (Definition 4) in JSON.

```jsonc
{
  "name": "example_fig1",
  "synchronising": ["alpha"],          // Σ ⊆ Λ; all other labels are local
  "population": {"X": 1, "Y": 1},      // default population k (override with --population)
  "nets": {
    "X": {                             // agent type τ ∈ Θ
      "places": ["p1", "p2", "p3"],
      "initial": "p1",                 // i_τ, no incoming arcs
      "final": "p3",                   // o_τ, no outgoing arcs
      "transitions": {"t1": "alpha", "t2": "beta", "v": null},  // name -> label, null = silent ε
      "arcs": [
        ["p1", "t1"],                  // annotation 1 (default)
        ["q1", "u2", 2],               // moves exactly 2 agents
        ["q1", "u1", "*"]              // synch-arc: any number of agents, chosen by the binding
      ]
    }
  }
}
```

### Parameters

A model can declare integer `parameters`. Arc annotations and population entries may
then be written as `"K"`, `"2K"` or `"2*K"`, as in Fig. 3:

```jsonc
"parameters": {"K": 1, "n": 2},
"population": {"Train": "K", "Door": "2K", "Passenger": "n"},
"arcs": [["locked", "shutdown", "2K"]]
```

Override them on the command line with `-p K=2,n=3`. An arc whose weight evaluates
to 0 is left out, so for `n = 0` the `n`-annotated arcs disappear. Prefer `-p` over
`-k` for parameterised models: the population and the arc weights must agree, or the
final marking is unreachable.

### Names

Place and transition names only need to be unique within their own net; the tool
qualifies them with the agent type (place `X_p1` in the PNML net), so the disjointness required by
Definition 4 holds automatically.

| File | Scenario |
|------|----------|
| `example_fig1.json` | Running example of Fig. 1 (Examples 1–7) |
| `container_terminal.json` | Container terminal, Fig. 4 |
| `metro.json` | Driverless metro, Fig. 3 (parameters `K` trains, `n` passengers) |
| `metro_faulty.json` | Metro with a non-synchronising steward shutdown (cannot always complete) |
