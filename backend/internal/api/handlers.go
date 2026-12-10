package api

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

// Server wires HTTP handlers to the CSV Store and PythonRunner.
type Server struct {
	Store     *Store
	Runner    PythonRunner
	StaticDir string
}

// NewServer constructs a configured API Server.
func NewServer(store *Store, runner PythonRunner, staticDir string) *Server {
	return &Server{
		Store:     store,
		Runner:    runner,
		StaticDir: staticDir,
	}
}

// Handler returns the root http.Handler with Go 1.22 routing and CORS middleware.
func (s *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /api/health", s.handleHealth)
	mux.HandleFunc("GET /api/overview", s.handleOverview)
	mux.HandleFunc("GET /api/experiments/sweeps", s.handleSweeps)
	mux.HandleFunc("GET /api/experiments/raw", s.handleRawDataset)
	mux.HandleFunc("GET /api/experiments/download/{dataset}", s.handleDownloadCSV)
	mux.HandleFunc("GET /api/validation", s.handleValidation)
	mux.HandleFunc("POST /api/simulate", s.handleSimulate)
	mux.HandleFunc("GET /api/artifacts/{name}", s.handleArtifact)

	if s.StaticDir != "" {
		mux.HandleFunc("/", s.handleSPA)
	}
	return corsMiddleware(mux)
}

func corsMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "*")
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Content-Type")
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}
		next.ServeHTTP(w, r)
	})
}

func writeJSON(w http.ResponseWriter, status int, payload any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	enc := json.NewEncoder(w)
	enc.SetIndent("", "  ")
	_ = enc.Encode(payload)
}

func writeError(w http.ResponseWriter, status int, msg, details string) {
	writeJSON(w, status, ErrorResponse{Error: msg, Details: details})
}

func (s *Server) handleHealth(w http.ResponseWriter, r *http.Request) {
	pyVer, pyOK := s.Runner.Ping(r.Context())
	present, missing, stale, reason, newestSrc, oldestRes := s.Store.CheckFreshness()
	writeJSON(w, http.StatusOK, HealthResponse{
		Status:             "ok",
		ProjectRoot:        filepath.Base(s.Store.RootDir),
		PythonExecutable:   pyVer,
		PythonAvailable:    pyOK,
		ResultsPresent:     present,
		MissingArtifacts:   missing,
		StaleWarning:       stale,
		StaleReason:        reason,
		NewestSourceMod:    newestSrc,
		OldestResultMod:    oldestRes,
		RequiresRunAllNote: "Saved Overview and Experiment Explorer views read outputs from `python run_all.py`; Interactive Explorer and Demo Mode invoke Python live.",
	})
}

func (s *Server) handleOverview(w http.ResponseWriter, _ *http.Request) {
	present, missing, stale, reason, _, _ := s.Store.CheckFreshness()
	_, t1Rows, t1Err := s.Store.ReadCSV("table_t1_baseline.csv")
	_, t2Rows, t2Err := s.Store.ReadCSV("table_t2_fads.csv")
	if t1Err != nil || t2Err != nil {
		t1Rows = []map[string]any{}
		t2Rows = []map[string]any{}
	}
	writeJSON(w, http.StatusOK, OverviewResponse{
		DataSource:        "saved_experiment_results",
		Meta:              s.Store.LoadMeta(),
		BaselineParams:    t1Rows,
		Fads:              t2Rows,
		KeyMetrics:        s.Store.LoadKeyMetrics(),
		Artifacts:         s.Store.ListArtifacts(),
		ResultsPresent:    present,
		MissingArtifacts:  missing,
		StaleWarning:      stale,
		StaleReason:       reason,
		AvailableDatasets: s.Store.ListDatasets(),
	})
}

func (s *Server) handleSweeps(w http.ResponseWriter, r *http.Request) {
	sweep := strings.TrimSpace(r.URL.Query().Get("sweep"))
	type sweepMeta struct {
		file          string
		title         string
		variedParam   string
		fixedBaseline string
		seedNote      string
		ciMethod      string
	}
	specs := map[string]sweepMeta{
		"num_algos": {
			file:          "summary_sweep_num_algos.csv",
			title:         "Sweep 1: Number of Flex-Algos (0, 1, 2, 4 + Algo 0)",
			variedParam:   "num_flex_algos",
			fixedBaseline: "N=20, excluded=15%, support=100%",
			seedNote:      "n=15 independent seeds per setting (master seed 20260705)",
			ciMethod:      "Mean +/- 95% Student-t CI (df=14)",
		},
		"strictness": {
			file:          "summary_sweep_strictness.csv",
			title:         "Sweep 2: Link-Colour Exclusion Strictness (0% - 30%)",
			variedParam:   "excluded_pct",
			fixedBaseline: "N=20, #Flex-Algos=2 (128, 129), support=100%",
			seedNote:      "n=15 independent seeds per setting (master seed 20260705)",
			ciMethod:      "Mean +/- 95% Student-t CI (df=14)",
		},
		"support": {
			file:          "summary_sweep_support.csv",
			title:         "Sweep 3: Partial Router Deployment Support (40% - 100%)",
			variedParam:   "support_pct",
			fixedBaseline: "N=20, #Flex-Algos=2 (128, 129), excluded=15%",
			seedNote:      "n=15 independent seeds per setting (master seed 20260705)",
			ciMethod:      "Mean +/- 95% Student-t CI (df=14)",
		},
		"router_state": {
			file:          "summary_router_state.csv",
			title:         "Router LFIB & SPF State vs. Number of Flex-Algos",
			variedParam:   "num_flex_algos",
			fixedBaseline: "N=20, excluded=15%, support=100%",
			seedNote:      "n=15 independent seeds per setting (master seed 20260705)",
			ciMethod:      "Mean +/- 95% Student-t CI (df=14)",
		},
		"heatmap": {
			file:          "summary_heatmap.csv",
			title:         "2D Reachability Grid: Router Support (%) x Excluded Links (%)",
			variedParam:   "support_pct x excluded_pct",
			fixedBaseline: "N=20, #Flex-Algos=2 (128, 129)",
			seedNote:      "n=15 independent seeds per cell (master seed 20260705)",
			ciMethod:      "Mean +/- 95% Student-t CI (df=14)",
		},
		"bonus_segments": {
			file:          "summary_bonus_segments.csv",
			title:         "Bonus B1: Algo-0 Segment List Length & SIDs Saved vs. Strictness",
			variedParam:   "excluded_pct",
			fixedBaseline: "N=20, #Flex-Algos=2, support=100%",
			seedNote:      "n=15 independent seeds per setting",
			ciMethod:      "Mean +/- 95% Student-t CI (df=14)",
		},
		"bonus_failures": {
			file:          "summary_bonus_failures.csv",
			title:         "Bonus B2: Single-Link Failure Reachability Loss vs. Support",
			variedParam:   "support_pct",
			fixedBaseline: "N=20, #Flex-Algos=2, excluded=15%",
			seedNote:      "n=15 independent seeds per setting",
			ciMethod:      "Mean +/- 95% Student-t CI (df=14)",
		},
	}

	spec, ok := specs[sweep]
	if !ok {
		writeError(w, http.StatusBadRequest, "invalid sweep parameter", "Allowed sweeps: num_algos, strictness, support, router_state, heatmap, bonus_segments, bonus_failures")
		return
	}

	_, rows, err := s.Store.ReadCSV(spec.file)
	if err != nil {
		if os.IsNotExist(err) {
			writeError(w, http.StatusNotFound, "saved sweep results not found", "Run `python run_all.py` to generate results/")
			return
		}
		writeError(w, http.StatusInternalServerError, "failed to read sweep CSV", err.Error())
		return
	}

	writeJSON(w, http.StatusOK, SweepResponse{
		Sweep:          sweep,
		Title:          spec.title,
		VariedParam:    spec.variedParam,
		FixedBaseline:  spec.fixedBaseline,
		SeedCountNote:  spec.seedNote,
		ErrorBarMethod: spec.ciMethod,
		DataSource:     "saved_experiment_results",
		Rows:           rows,
	})
}

func (s *Server) handleRawDataset(w http.ResponseWriter, r *http.Request) {
	datasetKey := strings.TrimSpace(r.URL.Query().Get("dataset"))
	spec, ok := ResolveDataset(datasetKey)
	if !ok {
		writeError(w, http.StatusBadRequest, "unknown dataset key", "Select one of the allowlisted dataset keys from /api/overview")
		return
	}

	limit := 200
	if rawLim := r.URL.Query().Get("limit"); rawLim != "" {
		v, err := strconv.Atoi(rawLim)
		if err != nil || v < 1 || v > 1000 {
			writeError(w, http.StatusBadRequest, "invalid limit", "limit must be an integer in [1, 1000]")
			return
		}
		limit = v
	}

	offset := 0
	if rawOff := r.URL.Query().Get("offset"); rawOff != "" {
		v, err := strconv.Atoi(rawOff)
		if err != nil || v < 0 {
			writeError(w, http.StatusBadRequest, "invalid offset", "offset must be a non-negative integer")
			return
		}
		offset = v
	}

	headers, rows, err := s.Store.ReadCSV(spec.Filename)
	if err != nil {
		if os.IsNotExist(err) {
			writeError(w, http.StatusNotFound, "dataset file missing", "Run `python run_all.py` to generate results/")
			return
		}
		writeError(w, http.StatusInternalServerError, "failed to read dataset", err.Error())
		return
	}

	total := len(rows)
	if offset > total {
		offset = total
	}
	end := offset + limit
	if end > total {
		end = total
	}

	writeJSON(w, http.StatusOK, RawDatasetResponse{
		Dataset:    spec.Key,
		Filename:   spec.Filename,
		DataSource: "saved_experiment_results",
		TotalRows:  total,
		Limit:      limit,
		Offset:     offset,
		Columns:    headers,
		Rows:       rows[offset:end],
	})
}

func (s *Server) handleDownloadCSV(w http.ResponseWriter, r *http.Request) {
	datasetKey := r.PathValue("dataset")
	spec, ok := ResolveDataset(datasetKey)
	if !ok {
		writeError(w, http.StatusBadRequest, "unknown dataset key", "Dataset key not in allowlist")
		return
	}
	fullPath := filepath.Join(s.Store.RootDir, "results", spec.Filename)
	if _, err := os.Stat(fullPath); err != nil {
		writeError(w, http.StatusNotFound, "CSV file not generated yet", "Run `python run_all.py` first")
		return
	}
	w.Header().Set("Content-Type", "text/csv; charset=utf-8")
	w.Header().Set("Content-Disposition", fmt.Sprintf(`attachment; filename="%s"`, spec.Filename))
	http.ServeFile(w, r, fullPath)
}

func (s *Server) handleValidation(w http.ResponseWriter, r *http.Request) {
	present, missing, stale, reason, _, _ := s.Store.CheckFreshness()
	_, savedRows, err := s.Store.ReadCSV("baseline_6node_validation.csv")
	if err != nil {
		savedRows = []map[string]any{}
	}
	verMD, passes := s.Store.ParseAuditPasses()

	resp := ValidationResponse{
		DataSource:       "saved_validation_and_audit_log",
		Saved6NodeRows:   savedRows,
		VerificationMD:   verMD,
		AuditPasses:      passes,
		StaleWarning:     stale,
		StaleReason:      reason,
		ResultsPresent:   present,
		MissingArtifacts: missing,
	}

	if r.URL.Query().Get("live") == "1" {
		liveRaw, liveErr := s.Runner.Validate6Node(r.Context())
		if liveErr != nil {
			resp.LiveCheckError = liveErr.Error()
		} else {
			resp.LiveCheckRan = true
			resp.Live6NodeResult = liveRaw
		}
	}
	writeJSON(w, http.StatusOK, resp)
}

func validateSimulateRequest(req SimulateRequest) error {
	if req.Seed < 0 || req.Seed > 2147483647 {
		return errors.New("seed must be between 0 and 2147483647")
	}
	if req.NumRouters < 10 || req.NumRouters > 30 {
		return errors.New("num_routers must be between 10 and 30")
	}
	switch req.NumFlexAlgos {
	case 0, 1, 2, 4:
	default:
		return errors.New("num_flex_algos must be 0, 1, 2, or 4")
	}
	if req.ExcludedPct < 0.0 || req.ExcludedPct > 0.45 {
		return errors.New("excluded_pct must be between 0.0 and 0.45")
	}
	if req.SupportPct < 0.0 || req.SupportPct > 1.0 {
		return errors.New("support_pct must be between 0.0 and 1.0")
	}
	return nil
}

func (s *Server) handleSimulate(w http.ResponseWriter, r *http.Request) {
	bodyBytes, err := io.ReadAll(io.LimitReader(r.Body, 1<<16))
	if err != nil {
		writeError(w, http.StatusBadRequest, "failed to read request body", err.Error())
		return
	}
	var req SimulateRequest
	dec := json.NewDecoder(strings.NewReader(string(bodyBytes)))
	dec.DisallowUnknownFields()
	if err := dec.Decode(&req); err != nil {
		writeError(w, http.StatusBadRequest, "invalid JSON simulation request", err.Error())
		return
	}
	if err := validateSimulateRequest(req); err != nil {
		writeError(w, http.StatusBadRequest, "validation failed", err.Error())
		return
	}

	rawJSON, err := s.Runner.Simulate(r.Context(), req)
	if err != nil {
		status := http.StatusBadGateway
		if errors.Is(err, context.DeadlineExceeded) || strings.Contains(err.Error(), "timed out") {
			status = http.StatusGatewayTimeout
		}
		writeError(w, status, "simulation execution failed", err.Error())
		return
	}

	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write(rawJSON)
}

func (s *Server) handleArtifact(w http.ResponseWriter, r *http.Request) {
	name := r.PathValue("name")
	fullPath, mimeType, ok := s.Store.ResolveArtifactPath(name)
	if !ok {
		writeError(w, http.StatusNotFound, "unknown artifact", "Only allowlisted deliverables may be accessed")
		return
	}
	if _, err := os.Stat(fullPath); err != nil {
		writeError(w, http.StatusNotFound, "artifact not found", "Run `python run_all.py` to generate this deliverable")
		return
	}
	w.Header().Set("Content-Type", mimeType)
	http.ServeFile(w, r, fullPath)
}

func (s *Server) handleSPA(w http.ResponseWriter, r *http.Request) {
	if strings.HasPrefix(r.URL.Path, "/api/") {
		writeError(w, http.StatusNotFound, "API endpoint not found", r.URL.Path)
		return
	}
	clean := filepath.Clean(strings.TrimPrefix(r.URL.Path, "/"))
	candidate := filepath.Join(s.StaticDir, clean)
	if clean != "." && !strings.HasPrefix(clean, "..") {
		if info, err := os.Stat(candidate); err == nil && !info.IsDir() {
			http.ServeFile(w, r, candidate)
			return
		}
	}
	indexPath := filepath.Join(s.StaticDir, "index.html")
	if _, err := os.Stat(indexPath); err != nil {
		writeError(w, http.StatusNotFound, "frontend build not found", "Run `npm run build` in frontend/ or start Vite dev server")
		return
	}
	http.ServeFile(w, r, indexPath)
}
