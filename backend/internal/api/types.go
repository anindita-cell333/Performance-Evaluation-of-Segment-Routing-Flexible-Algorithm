package api

import "encoding/json"

// ErrorResponse is the standard JSON error envelope returned on 4xx/5xx responses.
type ErrorResponse struct {
	Error   string `json:"error"`
	Details string `json:"details,omitempty"`
}

// HealthResponse reports backend, Python bridge, and artifact freshness status.
type HealthResponse struct {
	Status             string   `json:"status"`
	ProjectRoot        string   `json:"project_root"`
	PythonExecutable   string   `json:"python_executable"`
	PythonAvailable    bool     `json:"python_available"`
	ResultsPresent     bool     `json:"results_present"`
	MissingArtifacts   []string `json:"missing_artifacts"`
	StaleWarning       bool     `json:"stale_warning"`
	StaleReason        string   `json:"stale_reason,omitempty"`
	NewestSourceMod    string   `json:"newest_source_mod,omitempty"`
	OldestResultMod    string   `json:"oldest_result_mod,omitempty"`
	RequiresRunAllNote string   `json:"requires_run_all_note"`
}

// AuthorInfo holds metadata parsed from report/meta.yaml.
type AuthorInfo struct {
	Name  string `json:"name"`
	ID    string `json:"id"`
	Email string `json:"email"`
}

// ProjectMeta holds project-level metadata from report/meta.yaml.
type ProjectMeta struct {
	Title       string       `json:"title"`
	Course      string       `json:"course"`
	Institution string       `json:"institution"`
	Date        string       `json:"date"`
	GitHubURL   string       `json:"github_url"`
	Authors     []AuthorInfo `json:"authors"`
}

// ArtifactLink describes a downloadable project deliverable.
type ArtifactLink struct {
	Key       string `json:"key"`
	Label     string `json:"label"`
	URL       string `json:"url"`
	Available bool   `json:"available"`
	SizeBytes int64  `json:"size_bytes"`
	Modified  string `json:"modified,omitempty"`
}

// OverviewResponse aggregates saved project metadata, parameters, FADs, and key metrics.
type OverviewResponse struct {
	DataSource         string                 `json:"data_source"`
	Meta               ProjectMeta            `json:"meta"`
	BaselineParams     []map[string]any       `json:"baseline_params"`
	Fads               []map[string]any       `json:"fads"`
	KeyMetrics         map[string]any         `json:"key_metrics"`
	Artifacts          []ArtifactLink         `json:"artifacts"`
	ResultsPresent     bool                   `json:"results_present"`
	MissingArtifacts   []string               `json:"missing_artifacts"`
	StaleWarning       bool                   `json:"stale_warning"`
	StaleReason        string                 `json:"stale_reason,omitempty"`
	AvailableDatasets  []DatasetDescriptor    `json:"available_datasets"`
}

// DatasetDescriptor describes an allowlisted CSV dataset available for preview/download.
type DatasetDescriptor struct {
	Key         string `json:"key"`
	Filename    string `json:"filename"`
	Description string `json:"description"`
	Kind        string `json:"kind"`
	Available   bool   `json:"available"`
	RowCount    int    `json:"row_count"`
}

// SweepResponse returns rows and provenance metadata for one independent parameter sweep.
type SweepResponse struct {
	Sweep          string           `json:"sweep"`
	Title          string           `json:"title"`
	VariedParam    string           `json:"varied_param"`
	FixedBaseline  string           `json:"fixed_baseline"`
	SeedCountNote  string           `json:"seed_count_note"`
	ErrorBarMethod string           `json:"error_bar_method"`
	DataSource     string           `json:"data_source"`
	Rows           []map[string]any `json:"rows"`
}

// RawDatasetResponse returns paginated raw per-seed CSV records.
type RawDatasetResponse struct {
	Dataset    string           `json:"dataset"`
	Filename   string           `json:"filename"`
	DataSource string           `json:"data_source"`
	TotalRows  int              `json:"total_rows"`
	Limit      int              `json:"limit"`
	Offset     int              `json:"offset"`
	Columns    []string         `json:"columns"`
	Rows       []map[string]any `json:"rows"`
}

// AuditPassSummary captures a dated audit pass parsed from VERIFICATION.md.
type AuditPassSummary struct {
	PassTitle string   `json:"pass_title"`
	Timestamp string   `json:"timestamp"`
	Summary   string   `json:"summary"`
	Checks    []string `json:"checks"`
}

// ValidationResponse returns saved 6-node baseline checks, optional live check, and audit log.
type ValidationResponse struct {
	DataSource       string             `json:"data_source"`
	Saved6NodeRows   []map[string]any   `json:"saved_6node_rows"`
	Live6NodeResult  json.RawMessage    `json:"live_6node_result,omitempty"`
	LiveCheckRan     bool               `json:"live_check_ran"`
	LiveCheckError   string             `json:"live_check_error,omitempty"`
	VerificationMD   string             `json:"verification_md"`
	AuditPasses      []AuditPassSummary `json:"audit_passes"`
	StaleWarning     bool               `json:"stale_warning"`
	StaleReason      string             `json:"stale_reason,omitempty"`
	ResultsPresent   bool               `json:"results_present"`
	MissingArtifacts []string           `json:"missing_artifacts"`
}

// SimulateRequest defines validated inputs for POST /api/simulate.
type SimulateRequest struct {
	Seed          int     `json:"seed"`
	NumRouters    int     `json:"num_routers"`
	NumFlexAlgos  int     `json:"num_flex_algos"`
	ExcludedPct   float64 `json:"excluded_pct"`
	SupportPct    float64 `json:"support_pct"`
}
