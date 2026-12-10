# Flex-Algo Dashboard Go API Reference

Base URL (local dev): `http://localhost:8080`  
Backend language: Go 1.22+ (standard library `net/http`, `encoding/csv`, `encoding/json`, `os/exec`).  
Subprocess bridge: `python -m flexalgo.bridge` (strictly read-only relative to saved CSVs; bounded by a 15-second context timeout; zero arbitrary command execution or browser-supplied file paths).

---

## Endpoints

### 1. `GET /api/health`
Returns backend status, Python bridge availability, and artifact freshness (`results_present`, `missing_artifacts`, `stale_warning`).

### 2. `GET /api/overview`
Returns saved project metadata (`report/meta.yaml`), baseline parameters (`table_t1_baseline.csv`), FAD registry (`table_t2_fads.csv`), headline saved metrics (`report/report_metrics.json`), whitelisted deliverable links, and available CSV dataset descriptors.

### 3. `GET /api/experiments/sweeps?sweep={key}`
Returns aggregated summary rows and metadata (`varied_param`, `fixed_baseline`, `seed_count_note`, `error_bar_method`) for **one** independent sweep at a time.
- Allowed `sweep` keys: `num_algos`, `strictness`, `support`, `router_state`, `heatmap`, `bonus_segments`, `bonus_failures`.
- Errors: `400` on invalid `sweep`; `404` if `results/` has not been generated yet (`python run_all.py`).

### 4. `GET /api/experiments/raw?dataset={key}&limit=200&offset=0`
Returns paginated raw per-seed CSV rows (`columns`, `rows`, `total_rows`, `limit`, `offset`).
- `limit` must be in `[1, 1000]`; `offset >= 0`.
- `dataset` must match an allowlisted key returned by `/api/overview`.

### 5. `GET /api/experiments/download/{dataset}`
Streams the allowlisted CSV file under `results/` with `Content-Type: text/csv` and `Content-Disposition: attachment`. Rejects path traversal and unallowlisted keys with `400`/`404`.

### 6. `GET /api/validation[?live=1]`
Returns saved `baseline_6node_validation.csv` rows, parsed audit passes from `VERIFICATION.md`, and artifact staleness flags.
- When `?live=1` is passed, invokes `python -m flexalgo.bridge validate-6node` and embeds `live_6node_result` (`all_passed`, per-algo `expected` vs `actual`).

### 7. `POST /api/simulate`
Executes an interactive Flex-Algo run via `python -m flexalgo.bridge simulate` and returns full topology, router LFIB/SPF state, FAD pruning summaries, shortest paths, Algo-0 segment stacks (Bonus B1), and structured unreachable-pair reasons (`src_unsupported`, `dst_unsupported`, `both_unsupported`, `partitioned`).

**Request JSON:**
```json
{
  "seed": 42,
  "num_routers": 12,
  "num_flex_algos": 2,
  "excluded_pct": 0.15,
  "support_pct": 0.75
}
```
**Validation Rules (strictly enforced, `400 Bad Request` on violation):**
- `seed`: integer in `[0, 2147483647]`
- `num_routers`: integer in `[10, 30]`
- `num_flex_algos`: `0`, `1`, `2`, or `4`
- `excluded_pct`: float in `[0.0, 0.45]`
- `support_pct`: float in `[0.0, 1.0]`
- Unknown JSON fields are rejected (`DisallowUnknownFields`).
- Errors: `502 Bad Gateway` on Python error; `504 Gateway Timeout` on 15 s timeout.

### 8. `GET /api/artifacts/{name}`
Serves whitelisted project deliverables (`report_pdf`, `report_tex`, `slides_pptx`, `verification_md`, `readme_md`, `demo_fig`, or `fig[1-9]_*.png`).
