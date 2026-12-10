package api

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

type fakeRunner struct {
	simJSON json.RawMessage
	simErr  error
	valJSON json.RawMessage
	valErr  error
	pingOK  bool
}

func (f *fakeRunner) Ping(_ context.Context) (string, bool) {
	return "Python 3.13.13 (mock)", f.pingOK
}

func (f *fakeRunner) Simulate(_ context.Context, _ SimulateRequest) (json.RawMessage, error) {
	return f.simJSON, f.simErr
}

func (f *fakeRunner) Validate6Node(_ context.Context) (json.RawMessage, error) {
	return f.valJSON, f.valErr
}

func repoRootForTests(t *testing.T) string {
	t.Helper()
	wd, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	// backend/internal/api -> project root
	root := filepath.Clean(filepath.Join(wd, "..", "..", ".."))
	if _, err := os.Stat(filepath.Join(root, "run_all.py")); err != nil {
		t.Fatalf("failed to locate project root from %s: %v", wd, err)
	}
	return root
}

func TestHealthOverviewSweepsAndArtifacts(t *testing.T) {
	root := repoRootForTests(t)
	srv := NewServer(NewStore(root), &fakeRunner{pingOK: true}, "")
	h := srv.Handler()

	// 1. Health
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/health", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 on /api/health, got %d", rec.Code)
	}
	var hr HealthResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &hr); err != nil {
		t.Fatal(err)
	}
	if !hr.PythonAvailable || !hr.ResultsPresent {
		t.Fatalf("expected python & results present: %+v", hr)
	}

	// 2. Overview
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/overview", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 on /api/overview, got %d", rec.Code)
	}
	var ov OverviewResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &ov); err != nil {
		t.Fatal(err)
	}
	if len(ov.Fads) != 5 || len(ov.BaselineParams) == 0 {
		t.Fatalf("unexpected overview payload: fads=%d params=%d", len(ov.Fads), len(ov.BaselineParams))
	}

	// 3. Sweeps (valid + invalid)
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/experiments/sweeps?sweep=strictness", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 on strictness sweep, got %d", rec.Code)
	}
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/experiments/sweeps?sweep=bogus", nil))
	if rec.Code != http.StatusBadRequest {
		t.Fatalf("expected 400 on invalid sweep, got %d", rec.Code)
	}

	// 4. Raw pagination + CSV download + traversal rejection
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/experiments/raw?dataset=raw_sweep_strictness&limit=5&offset=0", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 on raw dataset, got %d", rec.Code)
	}
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/experiments/download/summary_sweep_support", nil))
	if rec.Code != http.StatusOK || !strings.Contains(rec.Header().Get("Content-Type"), "text/csv") {
		t.Fatalf("expected CSV download, got %d (%s)", rec.Code, rec.Header().Get("Content-Type"))
	}
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/experiments/download/..%2F..%2Fetc%2Fpasswd", nil))
	if rec.Code != http.StatusBadRequest && rec.Code != http.StatusNotFound {
		t.Fatalf("expected 400/404 on encoded traversal download, got %d", rec.Code)
	}
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/experiments/download/../../etc/passwd", nil))
	if rec.Code == http.StatusOK {
		t.Fatalf("traversal path must never return 200, got %d", rec.Code)
	}

	// 5. Artifact whitelist
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/artifacts/report_pdf", nil))
	if rec.Code != http.StatusOK || rec.Header().Get("Content-Type") != "application/pdf" {
		t.Fatalf("expected PDF artifact, got %d", rec.Code)
	}
	rec = httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/artifacts/secret_file", nil))
	if rec.Code != http.StatusNotFound {
		t.Fatalf("expected 404 on unwhitelisted artifact, got %d", rec.Code)
	}
}

func TestSimulateValidationErrorsAndSubprocessFailures(t *testing.T) {
	root := repoRootForTests(t)

	// Invalid inputs -> 400
	srv := NewServer(NewStore(root), &fakeRunner{simJSON: json.RawMessage(`{"ok":true}`), pingOK: true}, "")
	h := srv.Handler()

	badPayloads := []string{
		`{"seed":42,"num_routers":3,"num_flex_algos":2,"excluded_pct":0.15,"support_pct":0.75}`,
		`{"seed":42,"num_routers":12,"num_flex_algos":3,"excluded_pct":0.15,"support_pct":0.75}`,
		`{"seed":42,"num_routers":12,"num_flex_algos":2,"excluded_pct":0.9,"support_pct":0.75}`,
		`{"seed":42,"num_routers":12,"num_flex_algos":2,"excluded_pct":0.15,"support_pct":0.75,"unknown":1}`,
	}
	for _, body := range badPayloads {
		req := httptest.NewRequest(http.MethodPost, "/api/simulate", bytes.NewBufferString(body))
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, req)
		if rec.Code != http.StatusBadRequest {
			t.Fatalf("expected 400 for %s, got %d", body, rec.Code)
		}
	}

	// Subprocess timeout -> 504
	timeoutSrv := NewServer(NewStore(root), &fakeRunner{simErr: context.DeadlineExceeded}, "")
	req := httptest.NewRequest(http.MethodPost, "/api/simulate", bytes.NewBufferString(`{"seed":42,"num_routers":12,"num_flex_algos":2,"excluded_pct":0.15,"support_pct":0.75}`))
	rec := httptest.NewRecorder()
	timeoutSrv.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusGatewayTimeout {
		t.Fatalf("expected 504 on timeout, got %d", rec.Code)
	}

	// Subprocess failure -> 502
	errSrv := NewServer(NewStore(root), &fakeRunner{simErr: errors.New("exit status 1")}, "")
	req = httptest.NewRequest(http.MethodPost, "/api/simulate", bytes.NewBufferString(`{"seed":42,"num_routers":12,"num_flex_algos":2,"excluded_pct":0.15,"support_pct":0.75}`))
	rec = httptest.NewRecorder()
	errSrv.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusBadGateway {
		t.Fatalf("expected 502 on subprocess error, got %d", rec.Code)
	}
}

func TestMissingResultsHandlingAndRealPythonIntegration(t *testing.T) {
	// Missing results folder -> 404 on sweep, results_present=false on health
	emptyRoot := t.TempDir()
	missingSrv := NewServer(NewStore(emptyRoot), &fakeRunner{pingOK: true}, "")
	rec := httptest.NewRecorder()
	missingSrv.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/health", nil))
	var hr HealthResponse
	_ = json.Unmarshal(rec.Body.Bytes(), &hr)
	if hr.ResultsPresent || !hr.StaleWarning {
		t.Fatalf("expected missing results warning in emptyRoot: %+v", hr)
	}
	rec = httptest.NewRecorder()
	missingSrv.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/experiments/sweeps?sweep=num_algos", nil))
	if rec.Code != http.StatusNotFound {
		t.Fatalf("expected 404 when results/ missing, got %d", rec.Code)
	}

	// Real Python subprocess integration check (simulate + live 6-node validation)
	root := repoRootForTests(t)
	realRunner := NewExecPythonRunner("python", root)
	if _, ok := realRunner.Ping(context.Background()); !ok {
		t.Skip("python binary not available in PATH")
	}
	realSrv := NewServer(NewStore(root), realRunner, "")
	req := httptest.NewRequest(http.MethodPost, "/api/simulate", bytes.NewBufferString(`{"seed":42,"num_routers":12,"num_flex_algos":2,"excluded_pct":0.15,"support_pct":0.75}`))
	rec = httptest.NewRecorder()
	realSrv.Handler().ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 from live python simulate, got %d: %s", rec.Code, rec.Body.String())
	}
	var simBody map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &simBody); err != nil {
		t.Fatal(err)
	}
	if simBody["source"] != "live_python_simulation" {
		t.Fatalf("unexpected source: %v", simBody["source"])
	}

	rec = httptest.NewRecorder()
	realSrv.Handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/validation?live=1", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 on live validation, got %d", rec.Code)
	}
	var vr ValidationResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &vr); err != nil {
		t.Fatal(err)
	}
	if !vr.LiveCheckRan {
		t.Fatalf("expected live_check_ran=true, got error=%s", vr.LiveCheckError)
	}
}
