# Verification & Audit Log

## 1. Requirement Traceability Matrix (Checklist Item B)

| Requirement | Implementation (`src/flexalgo/`) | Automated Test (`tests/`) | Figure / Table | Report Section |
| :--- | :--- | :--- | :--- | :--- |
| >=10 routers (N=20 baseline) | `topology.py:generate_waxman_topology` | `test_topology_and_fad.py` | Table I, Fig. 1 | Sec. III-A |
| Per-link cost, delay, colour | `topology.py:Link` | `test_topology_and_fad.py` | Table I | Sec. III-A |
| Own BFS connectivity | `topology.py:is_connected_bfs` | `test_topology_and_fad.py` | Table I-B | Sec. III-A |
| Per-router per-algo support flag | `topology.py:Topology.supports` | `test_sid_and_state.py` | Fig. 1 | Sec. III-A |
| Two metric types (IGP, delay) | `fad.py:FlexAlgoDefinition` | `test_topology_and_fad.py` | Table II | Sec. III-A |
| Exclude-colour constraint | `pruning.py:prune_topology` | `test_pruning_and_spf.py` | Table II | Sec. II, III-B |
| Pruning before SPF | `pruning.py:prune_topology` -> `spf.py` | `test_pruning_and_spf.py` | Listing 1 | Sec. III-B |
| NetworkX only in `spf.py` | `spf.py:compute_all_spf` | `run_all.py:verify_compliance_and_outputs` | Table I-B | Sec. III-D |
| Prefix-SID per router per algo | `sid.py:allocate_sids` | `test_sid_and_state.py` | Table II | Sec. III-B |
| LFIB & SPF counts per router | `state.py:compute_router_states` | `test_sid_and_state.py`, `test_pruning_and_spf.py` | Table VI, Fig. 5, Fig. 6 | Sec. III-B, IV, V |
| Three independent sweeps | `experiments.py:run_all_experiments` | `test_experiments_and_plotting.py` | Tables IV–V, Figs. 2–4 | Sec. III-C, IV |
| >=10 seeds (n=15) & 95% t-CI | `experiments.py`, `stats.py:summarize_samples` | `test_metrics_and_invariants.py` | Figs. 2–5, Fig. 9 | Sec. III-C, IV |
| Delay reduction & cost penalty | `metrics.py:compute_algorithm_metrics` | `test_metrics_and_invariants.py` | Table IV, Fig. 2, Fig. 7 | Sec. IV, V |
| Dual reachability denominators | `metrics.py:compute_algorithm_metrics` | `test_pruning_and_spf.py` | Table V, Fig. 3, Fig. 8 | Sec. III-C, IV, V |
| Hand-checkable 6-node baseline | `experiments.py:build_validation_6node_topology` | `test_pruning_and_spf.py` | Table III | Sec. III-E |
| Bellman-Ford cross-check | `_bellman_ford_all_pairs` | `test_pruning_and_spf.py` | — | Sec. III-E |
| Engineering recommendation | `report/build_report.py` | — | — | Sec. VI |
| Bonus B1 (SIDs saved) | `segments.py:encode_path_algo0` | `test_bonus.py` | Table VII, Fig. 9a | Sec. VII |
| Bonus B2 (1-link failures) | `failures.py:evaluate_single_link_failures` | `test_bonus.py` | Table VII, Fig. 9b | Sec. VII |
| Bonus B3 (GML loader) | `zoo.py:parse_gml_to_topology` | `test_bonus.py` | — | Sec. VII (honest note) |
| 6–8 page IEEE report | `report/build_report.py` -> `report/report.pdf` | `run_all.py` (page count 6) | All tables/figs | Pages 1–6 |
| 10–14 slide deck + notes | `slides/build_slides.py` -> `slides/presentation.pptx` | `run_all.py` (13 slides) | Slides 1–13 | Slides 1–13 |
| Live CLI demo (<30 s) | `demo.py` | Direct execution (1.37 s) | `figures/demo_paths.png` | Slide 12 |

---

## 2. Three-Pass Audit Log

### Audit Pass 1 — Requirements, Rubric & Clean Build Audit
- **Timestamp:** 2026-12-06 12:08–12:11 (+06:00)
- **Clean Rebuild:** Deleted `results/`, `figures/`, `report/report.pdf`, `report/report.tex`, `report/report_metrics.json`, `report/tables/`, and `slides/presentation.pptx`; ran `python run_all.py`.
- **Defects Found & Fixed During Pass 1:**
  1. *Defect:* Initial `pytest --cov=src/flexalgo --cov-fail-under=85` reported **62.08%** because `experiments.py` and `plotting.py` lacked dedicated tests.  
     *Fix:* Added `tests/test_experiments_and_plotting.py` testing full sweep CSV export, byte-identical determinism across runs, NaN detection, and F1–F9 plotting. Coverage rose to **95.44%** (15/15 tests passed).
  2. *Defect:* `ruff` flagged `B007` unused loop variable `algo_id` in `src/flexalgo/experiments.py:509`.  
     *Fix:* Changed loop to `for f_sum in f_map.values():` and expanded `run_all.py` lint scope to include `report/build_report.py` and `slides/build_slides.py`.
- **Checks Summary (After Fixes):**
  - A1 NetworkX only in `src/flexalgo/spf.py`: **PASS**
  - A2–A3 Own logic & allowed libraries only: **PASS**
  - C1 Pytest 15/15 passed, coverage 95.44% (>= 85%): **PASS**
  - C2–C5 Bellman-Ford cross-check, invariants, determinism, finite CSVs: **PASS**
  - D1–D3 Independent sweeps, n=15 seeds, 95% t-CI, required levels: **PASS**
  - E1–E3 Figures (9 PNG+PDF), Report PDF (6 pages), Slides (13 slides): **PASS**
  - E5 `demo.py` default (1.37 s) & custom flags (1.37 s): **PASS**

### Audit Pass 2 — Scientific, Code & Presentation Audit
- **Timestamp:** 2026-12-06 12:12–12:14 (+06:00)
- **Clean Rebuild:** Deleted `results/`, `figures/`, `report/report.pdf`, `report/report.tex`, `report/report_metrics.json`, `report/tables/`, and `slides/presentation.pptx`; ran `python run_all.py` (45.52 s).
- **Defects Found & Fixed During Pass 2:**
  1. *Defect:* `report/report.tex` previously contained a one-line cross-reference stub for Sections V–IX (`See compiled PDF report...`) instead of full LaTeX text synchronized with `report/report.pdf`.  
     *Fix:* Expanded `_write_latex_outputs()` in `report/build_report.py` so `report/report.tex` renders complete Sections V–IX with CSV-derived numbers matching `report/report.pdf`.
- **Checks Summary (After Fixes):**
  - 72 tracked metrics in `report_metrics.json` verified against `results/*.csv` and PDF text: **PASS**
  - Fresh venv `pip install -e . --no-deps` + `demo.py` execution: **PASS**
  - All 13 slides in `slides/presentation.pptx` verified with speaker notes (>50 chars each) & figures: **PASS**
  - 6-page IEEE `report/report.pdf` visually inspected page-by-page (Pages 1–6): **PASS**

### Audit Pass 3 — Clean Submission & Presentation Audit (ZERO Edits, ZERO Defects)
- **Timestamp:** 2026-12-06 12:15 (+06:00)
- **Clean Rebuild:** Deleted `results/`, `figures/`, `report/report.pdf`, `report/report.tex`, `report/report_metrics.json`, `report/tables/`, and `slides/presentation.pptx`; ran `python run_all.py` (48.47 s).
- **Defects Found:** **0** (zero code, report, figure, or slide edits required during Pass 3).
- **Checks Summary:**
  - `pytest` (15/15 passed) & coverage (95.44% >= 85%): **PASS**
  - `ruff check` across `src/`, `tests/`, `run_all.py`, `demo.py`, `report/build_report.py`, `slides/build_slides.py`: **PASS**
  - NetworkX import check (`src/flexalgo/spf.py` only): **PASS**
  - All 19 CSVs finite, >=15 seeds, sweep independence, denominator bounds: **PASS**
  - All 9 figures (`F1`–`F9`) present in PNG (300 dpi) and PDF: **PASS**
  - `report/report.pdf` (6 pages IEEE 2-column) & `report/report.tex` full sections: **PASS**
  - `slides/presentation.pptx` (13 slides + speaker notes + demo cue sheet): **PASS**
  - `demo.py` default & custom flags (< 2 s): **PASS**


