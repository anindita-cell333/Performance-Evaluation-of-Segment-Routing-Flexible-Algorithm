# SR-MPLS Flexible Algorithm Project

## Complete Technical Documentation

Course project for CSE705, Computer Communication and Networks. This manual describes the Python simulator, experiment pipeline, generated evidence, Go API, React dashboard, CLI demonstration, verification commands, and known limits.

## 1. Project overview

Segment Routing Flexible Algorithm (Flex-Algo) lets an IGP calculate additional paths using a selected metric and constraints. This project models an SR-MPLS network with a default IGP algorithm and up to four Flex-Algos. It measures path delay, IGP cost, reachability after pruning, Prefix-SID state, LFIB entries, and SPF invocation counts.

Python contains the authoritative network and routing logic. The React/Vite dashboard displays saved results and sends live simulation requests to a Go HTTP API. Go validates requests and invokes the Python JSON bridge. The dashboard does not calculate routes independently.

## 2. Repository map

| Location | Responsibility |
|---|---|
| `src/flexalgo/topology.py` | Link and topology data, seeded connected graph generation, link attributes and support flags |
| `src/flexalgo/fad.py` | Flexible Algorithm Definitions and registry |
| `src/flexalgo/pruning.py` | Router and link pruning, component discovery |
| `src/flexalgo/spf.py` | NetworkX Dijkstra on the already-pruned graph and deterministic tie breaking |
| `src/flexalgo/sid.py` | Prefix-SID and Adjacency-SID allocation |
| `src/flexalgo/state.py` | Per-router LFIB and SPF accounting |
| `src/flexalgo/metrics.py` | Delay, cost, and reachability metrics |
| `src/flexalgo/experiments.py` | Seed generation, experiments, validation fixture, CSV export |
| `src/flexalgo/stats.py` | Sample statistics and confidence intervals |
| `src/flexalgo/plotting.py` | Nine figures in PNG and PDF formats |
| `src/flexalgo/segments.py` | Optional segment-list compression evaluation |
| `src/flexalgo/failures.py` | Optional single-link failure study |
| `src/flexalgo/zoo.py` | Optional GML parsing and geographic delay mapping |
| `src/flexalgo/bridge.py` | JSON command line bridge used by Go |
| `tests/` | Unit tests, invariants, independent shortest-path oracle and bridge tests |
| `run_all.py` | One-command test, experiment and document generation pipeline |
| `demo.py` | Interactive console simulation and topology figure |
| `results/` | Raw per-seed CSVs and aggregate CSV summaries |
| `figures/` | Generated experiment and demo figures |
| `report/` | Report source, metadata, metrics, tables, LaTeX and PDF |
| `slides/` | Presentation source and PowerPoint deck |
| `backend/` | Go API, subprocess runner, API documentation and Go tests |
| `frontend/src/` | React dashboard pages, visual components, API client and styles |

## 3. Model and algorithms

### Topology

Generated experimental topologies have at least 10 routers. The simulator creates a connected Waxman-style graph with seeded randomness. Each link has a positive integer IGP cost, positive delay in milliseconds, and colour `red`, `blue`, or `none`. Red and blue sets are disjoint. Each Flex-Algo has its own set of participating routers. A router that lacks support is excluded from that algorithm's SPF topology.

The six-router topology is a deliberately small hand-check validation fixture. It is not an experimental generated network.

### Algorithm definitions

| Algorithm | Metric | Constraint |
|---|---|---|
| Algo 0 | IGP cost | No colour exclusion, all routers |
| 128 | Delay | Exclude red links |
| 129 | IGP cost | Exclude red links |
| 130 | Delay | Exclude blue links |
| 131 | IGP cost | Exclude blue links |

The configured experiment counts refer to additional Flex-Algos. One means Algo 0 plus 128. Two means Algo 0 plus 128 and 129. Four means Algo 0 plus 128?131. The algorithm-count experiment also includes zero as a baseline row.

Project code constructs each pruned topology before SPF. NetworkX is imported only in `spf.py` for shortest-path calculations. Topology generation, pruning, breadth-first connectivity, SID allocation, state accounting and experiment logic are implemented by this project.

### Stable path choice

When multiple equal-metric shortest paths exist, the implementation applies a deterministic lowest-next-hop rule to select a reproducible path. The route's primary optimization metric remains the metric in its FAD.

## 4. SID and router-state conventions

For a topology with N routers, algorithm offset k and router ID r, Prefix-SID is:

`16000 + k * N + r`

Offsets are 0 for Algo 0 and 1, 2, 3, 4 for algorithms 128, 129, 130 and 131 respectively. Only routers participating in an algorithm receive that algorithm's Prefix-SID. Allocation checks for label collisions.

Adjacency-SIDs are allocated as directed adjacency labels starting at 24000. A bidirectional physical link therefore has two directed adjacency labels.

Per-router Prefix LFIB counts include remote Prefix-SIDs that are reachable in supported active algorithms. The router's own Prefix-SID is excluded. Unreachable destinations and unsupported algorithms contribute zero. Total LFIB adds local adjacency entries. SPF runs count the actual source SPF invocations: one for Algo 0 and one for each supported Flex-Algo. This is an operation count, not measured wall-clock CPU time on a router.

## 5. Metrics and denominators

For an ordered source-destination pair reachable in both Algo 0 and a Flex-Algo:

- Absolute delay reduction: `d0 - dFlex` milliseconds.
- Relative delay reduction: `100 * (d0 - dFlex) / d0` percent.
- IGP cost penalty: `100 * (cFlex - c0) / c0` percent.

Delay and cost comparisons use only the comparable ordered pairs reachable under both algorithms. The implementation defines relative reduction as zero if baseline delay is zero. Generated link delays are positive.

Reachability has two denominators:

- Participant reachability: reachable ordered pairs divided by all ordered pairs among routers participating in that algorithm.
- Network-wide reachability: reachable ordered pairs divided by all ordered pairs among every router in the topology.

The network-wide value makes partial deployment losses visible. Means and confidence intervals for pair metrics are computed across independent seeded topology runs. For n greater than one, standard deviation is the sample standard deviation. The reported 95% confidence interval half-width is Student-t critical value times sample standard deviation divided by square root of n.

## 6. Experiments and generated outputs

The experiment generator uses master seed `20260705` to produce 15 distinct run seeds. The principal baseline uses N=20, two additional Flex-Algos, 15% excluded links per colour and 100% support.

Each main factor is varied independently while other parameters stay at baseline:

| Factor | Required comparison values | Other generated values |
|---|---|---|
| Additional Flex-Algos | 1, 2, 4 | Includes 0-algorithm baseline in saved sweep; finer summary values may also be present |
| Exclusion fraction per colour | 5%, 15%, 30% | Full curve also includes 0%, 10%, 20% |
| Router support | 50%, 75%, 100% | Full curve also includes 40%, 60%, 85% |

Every main setting uses 15 seeds. Additional heatmap and optional bonus analyses are exported as separate data products.

`results/raw_*.csv` contain run-level observations. `results/summary_*.csv` contain grouped means, sample standard deviations, and 95% Student-t confidence interval half-widths. Figures F1?F9 are available as 300 DPI PNG and vector PDF. `report/report_metrics.json` supplies metric snapshots to the report and dashboard. Generated report tables and slides should be regenerated from CSVs rather than manually edited.

### Optional extensions

- B1 encodes paths as Algo-0 segment lists and checks forwarding behavior, estimating SIDs saved.
- B2 evaluates reachability loss when individual links fail.
- B3 provides a GML parser and geographic delay mapping. A live Topology Zoo measurement was unavailable in the audited environment, so no external topology result is claimed. An embedded synthetic fixture exercises the parser.

## 7. Six-router validation case

The fixture includes alternative routes from router 0 to router 3. Algo 0 uses the low-IGP-cost red route `0 -> 5 -> 3`, with cost 4 and delay 2 ms. With red excluded, Algo 128 uses `0 -> 4 -> 3`, with delay 4 ms. Algo 129 uses `0 -> 1 -> 2 -> 3`, with IGP cost 6 and delay 30 ms. Algo 128 has five participants because router 5 does not support it. Expected ordered reachable pairs are 30 for Algo 0, 20 for 128 and 30 for 129. This fixture validates that metric choice, exclusions and deployment support affect routes and reachability.

Run the saved and live case through the dashboard's Implementation & Validation tab or use:

```powershell
python -m flexalgo.bridge validate-6node
```

## 8. Installation and reproduction

Prerequisites: Python 3.10+, Go 1.22+, and Node.js/npm for frontend development. From PowerShell at the project root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
```

Regenerate tests, data, figures, report and slides with:

```powershell
python run_all.py
```

The runner executes pytest with coverage enforcement (at least 85%), Ruff lint, all experiments, plotting, report generation, slide generation and output consistency assertions. Generated CSVs and documents are overwritten from current code and configuration.

Focused checks:

```powershell
python -m pytest -v --cov=src/flexalgo --cov-report=term-missing --cov-fail-under=85
python -m ruff check src tests run_all.py demo.py report/build_report.py slides/build_slides.py
```

Go backend:

```powershell
cd backend
go test ./...
go vet ./...
```

Frontend:

```powershell
cd frontend
npm install
npm run typecheck
npm run build
```

The frontend package currently provides TypeScript checking and build scripts. It does not define separate frontend test or lint scripts.

## 9. CLI demonstration

From the project root:

```powershell
python demo.py
python demo.py --seed 7 --algos 4 --excluded 0.15 --support 0.75 --routers 12
python demo.py --help
```

The demonstration prints topology link attributes, active algorithms, paths and delays, reachability and per-router LFIB/SPF counts. It writes a route comparison figure to `figures/demo_paths.png` unless `--out-fig` changes the location. Routers can be selected with `--src` and `--dst`.

## 10. Dashboard operation

### Production single-server mode

```powershell
cd frontend
npm install
npm run build
cd ../backend
go run ./cmd/server
```

Open `http://localhost:8080`. The Go server serves `frontend/dist` when available and defaults to port 8080. Use Ctrl+C in its terminal to stop it.

### Development mode

Start each process in its own terminal:

```powershell
cd backend
go run ./cmd/server
```

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite forwards `/api` requests to the Go API on port 8080. Stop each service with Ctrl+C.

### Pages and workflow

1. Overview displays metadata, saved baseline and experiment summaries, and artifact links.
2. Interactive Network Explorer accepts seed, router count, number of Flex-Algos, exclusion and support settings. It visualizes the topology, active algorithm, selected endpoints, paths and state.
3. Experiment Explorer switches among saved sweeps, charts summary results, shows raw run data and downloads allowlisted CSVs.
4. Implementation & Validation displays saved six-router validation and offers live validation through Python.
5. Demo Mode provides seeded scenarios, algorithm and endpoint selection, support and exclusion controls, and a reset to default parameters.

Overview and experiment pages need generated saved results. The interactive explorer and demo make live Python simulations through the API.

## 11. Go HTTP API

Base URL: `http://localhost:8080`.

| Method and endpoint | Function |
|---|---|
| `GET /api/health` | Reports server/Python status and saved artifact freshness |
| `GET /api/overview` | Returns metadata, baseline, metric snapshots, artifact links and dataset descriptors |
| `GET /api/experiments/sweeps?sweep=KEY` | Returns one allowlisted aggregate sweep |
| `GET /api/experiments/raw?dataset=KEY&limit=200&offset=0` | Returns paginated CSV rows |
| `GET /api/experiments/download/KEY` | Downloads an allowlisted CSV |
| `GET /api/validation` | Returns saved validation and audit information |
| `GET /api/validation?live=1` | Executes the live Python validation fixture |
| `POST /api/simulate` | Runs a live simulation through the bridge |
| `GET /api/artifacts/NAME` | Serves whitelisted deliverables |

Simulation JSON example:

```json
{"seed":42,"num_routers":12,"num_flex_algos":2,"excluded_pct":0.15,"support_pct":0.75}
```

Bounds: seed 0?2147483647, routers 10?30, active additional algorithms 0/1/2/4, excluded fraction 0?0.45 and support fraction 0?1. Unknown JSON fields are rejected. Invalid input returns HTTP 400. Python subprocess failure returns 502. The runner has a 15-second timeout and returns 504 on timeout. Dataset and artifact paths are allowlisted. See `backend/API.md` for endpoint payload details.

## 12. Troubleshooting

- **Port 8080 already in use:** Stop the existing Go server or choose another port using the server `-port` option. Check API health at `/api/health`.
- **Port 5173 already in use:** Vite selects a different port or reports the conflict. Open the address shown by Vite.
- **Saved results missing/stale:** Activate the project environment and run `python run_all.py` from the root.
- **Live simulations fail:** Ensure Python dependencies are installed and the Go server can find Python. The server supports `FLEXALGO_PYTHON` and `FLEXALGO_ROOT` environment variables. Inspect Go server logs for subprocess errors.
- **Frontend API requests fail in development:** Start Go on port 8080. Vite's development proxy expects that target.
- **PDF/slides seem outdated:** Regenerate with `python run_all.py` and reopen the files from `report/` and `slides/`.

## 13. Limitations and responsible interpretation

This is a simulation, not router firmware, a production network controller, or a real hardware benchmark. Generated Waxman-style networks do not represent a specific operator's network. The SPF count represents algorithm invocations rather than measured CPU time. Delay comparisons are conditional on common reachable pairs; reachability metrics disclose partitions separately. The optional topology-zoo study lacks a downloaded real topology measurement in this environment. Recommendations should be applied only after checking the desired endpoints in a target network.

## 14. Submission checklist

- Confirm student names, IDs, email addresses, repository URL and LLM credit in `report/meta.yaml` and generated documents.
- Run `python run_all.py` after final changes.
- Build the frontend with `npm run build`.
- Rebuild `submission.zip` after all code and output changes.
- Check report figures, captions, limitations and links. Review every presentation slide and speaker notes.
- Prepare to explain pruning, equal-cost tie breaking, SID allocation, LFIB convention, SPF counts, the two reachability denominators and experiment error bars.

## Appendix A. Useful commands

```powershell
python run_all.py
python demo.py
python demo.py --seed 7 --algos 4 --excluded 0.15 --support 0.75 --routers 12
python -m flexalgo.bridge validate-6node
cd backend; go test ./...; go vet ./...
cd frontend; npm run typecheck; npm run build
```

Documentation prepared from repository sources and generated outputs on December 6, 2026.
