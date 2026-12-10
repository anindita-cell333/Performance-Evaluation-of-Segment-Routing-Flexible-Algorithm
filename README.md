# Performance Evaluation of Segment Routing Flexible Algorithm (Flex-Algo)

**Course:** CSE705 — Computer Communication and Networks (Project 8)  
**Author(s):** `[ADD STUDENT NAME(S) IN report/meta.yaml]`  
**Repository:** `[ADD GITHUB URL IN report/meta.yaml]`

---

## 1. Quick Start & One-Command Reproduction

### Install Dependencies (Python 3.10+)
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
pip install -e . --no-deps
```

### Reproduce Everything (Tests, Experiments, Figures, Report, Slides)
```bash
python run_all.py
```
This single command:
1. Runs `pytest` with coverage enforcement (`>= 85%` on `src/flexalgo/`).
2. Runs `ruff` lint checks with zero warnings.
3. Executes all 15-seed independent parameter sweeps and bonus studies (`results/*.csv`).
4. Generates figures `F1`–`F9` in both 300-DPI PNG and vector PDF (`figures/`).
5. Compiles the 6-page IEEE two-column report (`report/report.pdf` + `report/report.tex`) directly from the CSVs.
6. Generates the 13-slide presentation deck with speaker notes (`slides/presentation.pptx`).
7. Runs automated compliance, NaN/Inf, denominator, page-count, and CSV-consistency assertions.

### Live Interactive CLI Demo
```bash
# Default scenario (N=12, seed=42, 2 Flex-Algos, 15% excluded, 75% support; < 2 seconds)
python demo.py

# Custom flags
python demo.py --seed 7 --algos 4 --excluded 0.15 --support 0.75 --routers 12
```

---

## 2. Folder Structure

| Path | Purpose |
| :--- | :--- |
| `src/flexalgo/topology.py` | Connected Waxman-style topology generator, link attributes, colours, support flags, own BFS |
| `src/flexalgo/fad.py` | `FlexAlgoDefinition` dataclass and standard FAD registry (Algo 0, 128–131) |
| `src/flexalgo/pruning.py` | Pure-Python router/link pruning and BFS connected-component solver |
| `src/flexalgo/spf.py` | **Only** module importing `networkx`; runs `nx.single_source_dijkstra` on pruned graphs + deterministic tie-break |
| `src/flexalgo/sid.py` | Unique SRGB Prefix-SID (`16000 + offset*N + r`) and Adjacency-SID allocation |
| `src/flexalgo/state.py` | Per-router Prefix/Adjacency/Total LFIB entry accounting and SPF execution counting |
| `src/flexalgo/metrics.py` | Delay reduction (%, ms), IGP-cost penalty, and dual-denominator reachability |
| `src/flexalgo/segments.py` | **Bonus B1:** Minimum strict Algo-0 segment-list encoder and ECMP forwarding verifier |
| `src/flexalgo/failures.py` | **Bonus B2:** Exhaustive single-link failure reachability-loss evaluator |
| `src/flexalgo/zoo.py` | **Bonus B3:** Pure-Python GML parser and Haversine delay mapper + embedded offline fixture |
| `src/flexalgo/experiments.py` | Independent sweeps (`n=15` seeds, master seed `20260705`), validation, and CSV export |
| `src/flexalgo/stats.py` | Sample mean, sample standard deviation, and 95% Student-$t$ confidence intervals |
| `src/flexalgo/plotting.py` | Colour-blind-safe Okabe-Ito Matplotlib figure generator (`F1`–`F9`, PNG + PDF) |
| `tests/` | `pytest` suite (14 test functions, Bellman-Ford oracle cross-check, 93% coverage) |
| `results/` | Raw per-seed CSVs and aggregated summary CSVs |
| `figures/` | Publication-ready PNG (300 dpi) and PDF figures `F1`–`F9` |
| `report/` | `meta.yaml`, `build_report.py`, `report.pdf` (6 pages IEEE), `report.tex`, `references.bib` |
| `slides/` | `build_slides.py` and `presentation.pptx` (13 slides + speaker notes + viva demo cues) |
| `demo.py` | Fast CLI live simulator walkthrough |
| `VERIFICATION.md` | Three-pass audit log and requirement traceability matrix |

---

## 3. Compliance with the NetworkX Rule

`networkx` is imported **only** in `src/flexalgo/spf.py` and invoked exclusively via `nx.single_source_dijkstra(g, source=src, weight="weight")` on an already-pruned subgraph built from our own filtered node and edge tuples. Topology generation, BFS connectivity/component counting, FAD pruning, lowest-next-hop shortest-path DAG tie-breaking, SID allocation, LFIB/SPF counting, segment-list encoding, failure simulation, and GML parsing are all implemented in our own code.

---

## 4. Key Modeling Assumptions & Honest Limitations

- **Baseline Settings:** $N=20$ routers, mean degree $3.80$, IGP cost $\in [1, 50]$, distance-based delay $\times$ jitter $[0.65, 1.55]$, `#algos=2` (`128, 129` + Algo `0`), `excluded=15%` (disjoint red & blue sets), `support=100%`, $n=15$ seeds (master seed `20260705`).
- **LFIB Convention:** Primary LFIB counts remote reachable Prefix-SIDs across supported algorithms (self SIDs and unreachable destinations excluded; unsupported algorithms contribute `0`). Total LFIB adds local Adjacency-SIDs (`degree(R)`).
- **Internet Topology Zoo (Bonus B3):** Probing `https://topology-zoo.org/files/Abilene.gml` timed out in this environment; no Topology Zoo measurements were fabricated. The pure-Python GML parser and Haversine delay mapper are verified on an embedded 11-node synthetic WAN GML fixture (`EMBEDDED_SAMPLE_GML`).
- **Student Input Required Before Submission:** Edit `report/meta.yaml` to replace `[ADD STUDENT NAME ...]`, `[ADD STUDENT ID ...]`, `[ADD EMAIL ...]`, and `[ADD GITHUB REPOSITORY URL]`, then re-run `python run_all.py`.

---

## 5. Full-Stack Evaluation Dashboard (`backend/` + `frontend/`)

The dashboard pairs a **Go** standard-library HTTP API (`backend/`) with a **TypeScript + React + Vite** frontend (`frontend/`). Python remains the authoritative simulation engine via `src/flexalgo/bridge.py` (which reuses existing modules without duplicating logic or importing `networkx`).

### Prerequisite
- Run `python run_all.py` at least once before starting the dashboard so `results/*.csv`, `figures/`, and `report/report_metrics.json` exist for the **Overview** and **Experiment Explorer** tabs. (If `results/` is missing or older than `src/flexalgo/*.py`, the dashboard displays a clear missing/stale warning banner, while **Interactive Network Explorer** and **Demo Mode** still run live Python simulations.)

### Local Development Mode (Two Terminals)
```bash
# Terminal 1 — Start Go API on http://localhost:8080
cd backend
go run ./cmd/server

# Terminal 2 — Install & start Vite dev server on http://localhost:5173 (proxies /api -> 8080)
cd frontend
npm install
npm run dev
```

### Production Single-Server Build (Port 8080)
```bash
cd frontend
npm run build
cd ../backend
go build -o flexalgo-server.exe ./cmd/server
./flexalgo-server.exe -port 8080
# Open http://localhost:8080
```

### Dashboard & Integration Test Commands
```bash
# Python tests (core + bonus + bridge) & lint
pytest -v --cov=src/flexalgo --cov-report=term-missing
ruff check src tests run_all.py demo.py report/build_report.py slides/build_slides.py

# Go backend unit & Python-integration tests
cd backend && go test -v ./... && go vet ./...

# Frontend strict TypeScript check & production build
cd frontend && npm run build
```

### Live Presentation Demo Script (Dashboard Tab 5: Demo Mode)
1. Open **5. Demo Mode** (defaults to `N=12`, `seed=42`, `2 Flex-Algos`, `15% excluded`, `75% support`, pair `R3 → R9`).
   - *Talking point:* Grey dashed diamonds mark routers that do not support Algo 128; red dashed links (`✕`) are pruned by `exclude-any {red}`.
2. Point to **Side-by-Side Comparison: Algo 0 vs. Algo 128**:
   - *Talking point:* Algo 0 follows `R3 → R10 → R4 → R9` (`26.36 ms`, cost `76`), whereas Algo 128 takes `R3 → R6 → R1 → R9` (`8.26 ms`, cost `136`), cutting delay by **18.10 ms** using one Prefix-SID (`16021`) and saving **2 SIDs** vs. an explicit Algo-0 stack.
3. Click **Router Support % → 50%**, then **100%**:
   - *Talking point:* Watch participant and network-wide reachability respond live as unsupported transit routers are removed or restored, and observe how LFIB entries and SPF runs scale per router.
4. Click **Excluded-Colour % → 30%**, then click **Reset Demo Defaults** to restore the baseline cleanly.
5. Switch briefly to **3. Experiment Explorer** and **4. Implementation & Validation** to show the 15-seed 95% Student-$t$ CI curves, CSV download, and live 6-node hand-checkable verification.

