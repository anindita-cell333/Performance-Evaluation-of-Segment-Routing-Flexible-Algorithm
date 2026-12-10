# Dashboard Verification & Three-Pass Audit Log

## Ready for Demonstration: **YES** (Technical & Functional)
*(Note: Student name/ID/GitHub placeholders in `report/meta.yaml` still await student input before final course submission, and appear verbatim in the Overview header until filled.)*

---

## Pass 1 — Integration & Correctness Audit
- **Objective:** Verify every number, path, SID, LFIB count, SPF run, and experiment metric in the dashboard comes directly from the authoritative Python simulator or saved `results/*.csv` files—zero frontend approximations or fabricated results.
- **Commands & Checks Run:**
  - Verified `POST /api/simulate` (`seed=42, num_routers=12, num_flex_algos=2, excluded_pct=0.15, support_pct=0.75`) against `demo.py`:
    - Algo 0 path `R3 -> R9`: `[3, 10, 4, 9]`, delay `26.36 ms`, IGP cost `76` (**EXACT MATCH**).
    - Algo 128 path `R3 -> R9`: `[3, 6, 1, 9]`, delay `8.26 ms`, IGP cost `136`, dest Prefix-SID `16021`, `sids_saved = 2` (**EXACT MATCH**).
    - Router `R3` state: `prefix_lfib_entries = 27`, `adj_lfib_entries = 2`, `spf_runs = 3` (**EXACT MATCH**).
  - Verified `GET /api/overview` `key_metrics.a128_15pct_red_pct` (`11.16`) against `results/summary_sweep_strictness.csv` (**EXACT MATCH**).
  - Verified NetworkX isolation rule (`src/flexalgo/bridge.py` does NOT import `networkx`; `src/flexalgo/spf.py` remains the sole importer).
- **Result:** **PASS** (0 fabricated values).

---

## Pass 2 — Functional & Automated Test Audit
- **Objective:** Run Python tests, Go API tests, frontend strict TypeScript check + production build, and error-path tests (invalid inputs, unreachable paths, missing results, subprocess failures/timeouts).
- **Commands & Observed Results:**
  1. `pytest -v --cov=src/flexalgo --cov-report=term-missing --cov-fail-under=85` → **17 passed** (`95.65%` coverage, including `tests/test_bridge.py`).
  2. `ruff check src tests run_all.py demo.py report/build_report.py slides/build_slides.py` → **All checks passed** (0 warnings).
  3. `cd backend && go test -v ./... && go vet ./...` → **PASS** (`TestHealthOverviewSweepsAndArtifacts`, `TestSimulateValidationErrorsAndSubprocessFailures` covering HTTP 400/502/504, `TestMissingResultsHandlingAndRealPythonIntegration` covering missing `results/` 404 + live Python `simulate` & `validate-6node`).
     - *Defect found & fixed during Pass 2:* Go 1.22 `http.ServeMux` normalizes `/../` traversal URLs with `307` before handler execution; updated `handlers_test.go` to test both URL-encoded `..%2F..%2Fetc%2Fpasswd` (`400`) and raw `/../../etc/passwd` (non-`200`).
  4. `cd frontend && npm run build` (`tsc --noEmit && vite build`) → **PASS** (`38` modules transformed, `0` TS errors).
     - *Defect found & fixed during Pass 2:* Fixed `ChartSeries | null` type predicate in `frontend/src/pages/ExperimentsPage.tsx`.
- **Result:** **PASS**.

---

## Pass 3 — Visual & Live Demo Review (Desktop 1280×860 & Mobile 390×844)
- **Objective:** Inspect every tab in a real headless Chromium browser (`Playwright` via system Edge/Chrome), verify zero console/network errors, check mobile responsiveness, run the full README demo flow, and capture screenshots (`screenshots/`).
- **Defects Found & Fixed During Visual Inspection:**
  1. *Mobile horizontal overflow on `1. Overview`:* Fixed by adding `min-width: 0` on `.card` and grid children plus `overflow-wrap: anywhere` on `.mono`/`code` in `frontend/src/styles/dashboard.css`. Verified `document.documentElement.scrollWidth <= window.innerWidth` (`False` overflow on both Overview and Demo Mode at `390×844`).
  2. *Pipeline Step 3 text tightness:* Widened `.pipeline-step` `min-width` to `175px` and enabled `overflow-wrap: anywhere` so `nx.single_source_dijkstra` stays cleanly inside its card (`04_validation_desktop.png`).
  3. *Active sweep pill hover contrast:* Hovering over an active `.btn-pill.active` button caused `.btn:hover` to lighten the background behind white text; fixed specificity with `.btn.btn-pill.active:hover:not(:disabled)` (`03b_experiments_bonus.png`).
- **Final Browser Audit Output (after all fixes):**
  - `console_errors`: `[]`
  - `page_errors`: `[]`
  - `failed_requests`: `[]`
  - `mobile_overflow (overview / demo)`: `False / False`
  - Live checks verified: `R2 -> R9` (`src_unsupported`), `R3 -> R9` (`Reachable`, `8.26 ms`), `Run Live Python 6-Node Check` (`ALL 3 ALGORITHMS MATCH`), `Demo Mode` `50%` support toggle & `Reset Demo Defaults`.
- **Captured Screenshots (`screenshots/`):**
  - `01_overview_desktop.png`, `02_explorer_desktop.png`, `02b_explorer_unreachable.png`, `03_experiments_strictness.png`, `03b_experiments_bonus.png`, `04_validation_desktop.png`, `05_demo_desktop.png`, `05b_demo_50pct.png`, `06_overview_mobile.png`, `07_demo_mobile.png`.

---

## Remaining Limitations
- The **Overview** and **Experiment Explorer** tabs rely on saved CSVs from `python run_all.py`; if `results/` is deleted, those tabs show clear actionable alerts while **Interactive Network Explorer** and **Demo Mode** continue working via live Python runs.
- `run_all.py` has not been re-packaged into `submission.zip` with the new `frontend/`/`backend/` folders in order to preserve the original standalone Python course submission archive as requested.
