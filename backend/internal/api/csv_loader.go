package api

import (
	"encoding/csv"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"time"
)

// DatasetSpec maps a safe dataset key to its relative CSV path and metadata.
type DatasetSpec struct {
	Key         string
	Filename    string
	Description string
	Kind        string
}

var allowedDatasets = []DatasetSpec{
	{Key: "summary_sweep_num_algos", Filename: "summary_sweep_num_algos.csv", Description: "Summary across #Flex-Algos (0,1,2,4)", Kind: "summary"},
	{Key: "summary_sweep_strictness", Filename: "summary_sweep_strictness.csv", Description: "Summary across link exclusion strictness (0%-30%)", Kind: "summary"},
	{Key: "summary_sweep_support", Filename: "summary_sweep_support.csv", Description: "Summary across router support (40%-100%)", Kind: "summary"},
	{Key: "summary_router_state", Filename: "summary_router_state.csv", Description: "LFIB & SPF state growth vs #Flex-Algos", Kind: "summary"},
	{Key: "summary_heatmap", Filename: "summary_heatmap.csv", Description: "2D reachability grid (support % x excluded %)", Kind: "summary"},
	{Key: "summary_bonus_segments", Filename: "summary_bonus_segments.csv", Description: "Bonus B1 Algo-0 segment-list length & SIDs saved", Kind: "summary"},
	{Key: "summary_bonus_failures", Filename: "summary_bonus_failures.csv", Description: "Bonus B2 single-link failure reachability loss", Kind: "summary"},
	{Key: "raw_sweep_num_algos", Filename: "raw_sweep_num_algos.csv", Description: "Raw per-seed rows: #Flex-Algos sweep", Kind: "raw"},
	{Key: "raw_sweep_num_algos_state", Filename: "raw_sweep_num_algos_state.csv", Description: "Raw per-seed router LFIB/SPF state rows", Kind: "raw"},
	{Key: "raw_sweep_strictness", Filename: "raw_sweep_strictness.csv", Description: "Raw per-seed rows: link-exclusion sweep", Kind: "raw"},
	{Key: "raw_sweep_support", Filename: "raw_sweep_support.csv", Description: "Raw per-seed rows: partial-deployment sweep", Kind: "raw"},
	{Key: "raw_heatmap", Filename: "raw_heatmap.csv", Description: "Raw per-seed rows: support x exclusion grid", Kind: "raw"},
	{Key: "raw_bonus_segments", Filename: "raw_bonus_segments.csv", Description: "Raw per-seed rows: Bonus B1 segment lists", Kind: "raw"},
	{Key: "raw_bonus_failures", Filename: "raw_bonus_failures.csv", Description: "Raw per-seed rows: Bonus B2 single-link failures", Kind: "raw"},
	{Key: "raw_bonus_zoo_sample", Filename: "raw_bonus_zoo_sample.csv", Description: "Raw per-seed rows: Bonus B3 embedded GML sample", Kind: "raw"},
	{Key: "baseline_pair_distribution", Filename: "baseline_pair_distribution.csv", Description: "Per-pair delay reduction distribution (baseline)", Kind: "raw"},
	{Key: "baseline_6node_validation", Filename: "baseline_6node_validation.csv", Description: "Hand-checkable 6-node baseline validation", Kind: "validation"},
	{Key: "table_t1_baseline", Filename: "table_t1_baseline.csv", Description: "Baseline simulation parameters (T1)", Kind: "table"},
	{Key: "table_t2_fads", Filename: "table_t2_fads.csv", Description: "Standard FAD definitions (T2)", Kind: "table"},
}

var datasetMap = func() map[string]DatasetSpec {
	m := make(map[string]DatasetSpec, len(allowedDatasets))
	for _, spec := range allowedDatasets {
		m[spec.Key] = spec
	}
	return m
}()

var requiredResultFiles = []string{
	"table_t1_baseline.csv",
	"table_t2_fads.csv",
	"baseline_6node_validation.csv",
	"summary_sweep_num_algos.csv",
	"summary_sweep_strictness.csv",
	"summary_sweep_support.csv",
	"summary_router_state.csv",
	"summary_heatmap.csv",
	"summary_bonus_segments.csv",
	"summary_bonus_failures.csv",
}

// Store provides safe read-only access to saved project CSVs, metadata, and artifacts.
type Store struct {
	RootDir string
}

// NewStore returns a Store anchored at the validated repository root.
func NewStore(rootDir string) *Store {
	return &Store{RootDir: rootDir}
}

func parseScalar(raw string) any {
	trimmed := strings.TrimSpace(raw)
	if trimmed == "" {
		return ""
	}
	if i, err := strconv.Atoi(trimmed); err == nil {
		return i
	}
	if f, err := strconv.ParseFloat(trimmed, 64); err == nil {
		return f
	}
	return trimmed
}

// ReadCSV reads a CSV file under results/ into ordered column headers and typed row maps.
func (s *Store) ReadCSV(filename string) ([]string, []map[string]any, error) {
	path := filepath.Join(s.RootDir, "results", filename)
	f, err := os.Open(path)
	if err != nil {
		return nil, nil, err
	}
	defer f.Close()

	reader := csv.NewReader(f)
	headers, err := reader.Read()
	if err != nil {
		return nil, nil, fmt.Errorf("read header %s: %w", filename, err)
	}

	rows := make([]map[string]any, 0, 64)
	for {
		rec, err := reader.Read()
		if errors.Is(err, io.EOF) {
			break
		}
		if err != nil {
			return nil, nil, fmt.Errorf("read row %s: %w", filename, err)
		}
		row := make(map[string]any, len(headers))
		for idx, h := range headers {
			if idx < len(rec) {
				row[h] = parseScalar(rec[idx])
			} else {
				row[h] = ""
			}
		}
		rows = append(rows, row)
	}
	return headers, rows, nil
}

// CheckFreshness inspects whether required saved results exist and whether Python sources are newer.
func (s *Store) CheckFreshness() (resultsPresent bool, missing []string, stale bool, reason, newestSrcStr, oldestResStr string) {
	missing = make([]string, 0)
	var oldestResult time.Time
	for _, fn := range requiredResultFiles {
		p := filepath.Join(s.RootDir, "results", fn)
		info, err := os.Stat(p)
		if err != nil {
			missing = append(missing, filepath.ToSlash(filepath.Join("results", fn)))
			continue
		}
		if oldestResult.IsZero() || info.ModTime().Before(oldestResult) {
			oldestResult = info.ModTime()
		}
	}

	// Check report.pdf & presentation.pptx as well
	for _, rel := range []string{filepath.Join("report", "report.pdf"), filepath.Join("slides", "presentation.pptx")} {
		info, err := os.Stat(filepath.Join(s.RootDir, rel))
		if err != nil {
			missing = append(missing, filepath.ToSlash(rel))
			continue
		}
		if oldestResult.IsZero() || info.ModTime().Before(oldestResult) {
			oldestResult = info.ModTime()
		}
	}

	resultsPresent = len(missing) == 0

	var newestSource time.Time
	srcEntries, err := filepath.Glob(filepath.Join(s.RootDir, "src", "flexalgo", "*.py"))
	if err == nil {
		for _, p := range srcEntries {
			// bridge.py is the dashboard JSON adapter and does not alter saved experiment CSVs.
			if filepath.Base(p) == "bridge.py" {
				continue
			}
			if info, statErr := os.Stat(p); statErr == nil {
				if info.ModTime().After(newestSource) {
					newestSource = info.ModTime()
				}
			}
		}
	}

	if !newestSource.IsZero() {
		newestSrcStr = newestSource.Format(time.RFC3339)
	}
	if !oldestResult.IsZero() {
		oldestResStr = oldestResult.Format(time.RFC3339)
	}

	if !resultsPresent {
		stale = true
		reason = fmt.Sprintf("Missing %d generated artifact(s); run `python run_all.py`.", len(missing))
		return resultsPresent, missing, stale, reason, newestSrcStr, oldestResStr
	}

	if !newestSource.IsZero() && !oldestResult.IsZero() && newestSource.After(oldestResult.Add(2*time.Second)) {
		stale = true
		reason = "Core Python simulator files were modified after saved outputs; re-run `python run_all.py` to refresh."
	}
	return resultsPresent, missing, stale, reason, newestSrcStr, oldestResStr
}

// LoadMeta parses report/meta.yaml using standard-library line parsing.
func (s *Store) LoadMeta() ProjectMeta {
	meta := ProjectMeta{
		Title:       "Performance Evaluation of Segment Routing Flexible Algorithm (Flex-Algo)",
		Course:      "CSE705: Computer Communication and Networks",
		Institution: "BRAC University",
		Date:        "December 2026",
		GitHubURL:   "[ADD GITHUB REPOSITORY URL]",
		Authors:     []AuthorInfo{},
	}
	raw, err := os.ReadFile(filepath.Join(s.RootDir, "report", "meta.yaml"))
	if err != nil {
		return meta
	}

	var curAuthor *AuthorInfo
	for _, line := range strings.Split(string(raw), "\n") {
		trim := strings.TrimSpace(line)
		if trim == "" || strings.HasPrefix(trim, "#") {
			continue
		}
		if strings.HasPrefix(trim, "- name:") {
			if curAuthor != nil {
				meta.Authors = append(meta.Authors, *curAuthor)
			}
			curAuthor = &AuthorInfo{Name: unquoteYAML(strings.TrimPrefix(trim, "- name:"))}
			continue
		}
		if curAuthor != nil {
			if strings.HasPrefix(trim, "id:") {
				curAuthor.ID = unquoteYAML(strings.TrimPrefix(trim, "id:"))
				continue
			}
			if strings.HasPrefix(trim, "email:") {
				curAuthor.Email = unquoteYAML(strings.TrimPrefix(trim, "email:"))
				continue
			}
		}
		if k, v, ok := strings.Cut(trim, ":"); ok {
			val := unquoteYAML(v)
			switch strings.TrimSpace(k) {
			case "title":
				meta.Title = val
			case "course":
				meta.Course = val
			case "institution":
				meta.Institution = val
			case "date":
				meta.Date = val
			case "github_url":
				meta.GitHubURL = val
			}
		}
	}
	if curAuthor != nil {
		meta.Authors = append(meta.Authors, *curAuthor)
	}
	return meta
}

func unquoteYAML(s string) string {
	s = strings.TrimSpace(s)
	s = strings.Trim(s, `"'`)
	return s
}

// LoadKeyMetrics reads report/report_metrics.json if present.
func (s *Store) LoadKeyMetrics() map[string]any {
	out := map[string]any{}
	raw, err := os.ReadFile(filepath.Join(s.RootDir, "report", "report_metrics.json"))
	if err != nil {
		return out
	}
	_ = json.Unmarshal(raw, &out)
	return out
}

// ListArtifacts returns status and download URLs for whitelisted static deliverables.
func (s *Store) ListArtifacts() []ArtifactLink {
	items := []struct {
		key   string
		label string
		rel   string
	}{
		{"report_pdf", "IEEE Technical Report (PDF)", filepath.Join("report", "report.pdf")},
		{"report_tex", "LaTeX Report Source (.tex)", filepath.Join("report", "report.tex")},
		{"slides_pptx", "Presentation Deck (.pptx)", filepath.Join("slides", "presentation.pptx")},
		{"verification_md", "Three-Pass Audit Log (VERIFICATION.md)", "VERIFICATION.md"},
		{"readme_md", "Project README (README.md)", "README.md"},
	}

	out := make([]ArtifactLink, 0, len(items))
	for _, it := range items {
		full := filepath.Join(s.RootDir, it.rel)
		info, err := os.Stat(full)
		link := ArtifactLink{
			Key:       it.key,
			Label:     it.label,
			URL:       "/api/artifacts/" + it.key,
			Available: err == nil,
		}
		if err == nil {
			link.SizeBytes = info.Size()
			link.Modified = info.ModTime().Format(time.RFC3339)
		}
		out = append(out, link)
	}
	return out
}

// ListDatasets describes all allowlisted CSV datasets and row counts.
func (s *Store) ListDatasets() []DatasetDescriptor {
	out := make([]DatasetDescriptor, 0, len(allowedDatasets))
	for _, spec := range allowedDatasets {
		desc := DatasetDescriptor{
			Key:         spec.Key,
			Filename:    spec.Filename,
			Description: spec.Description,
			Kind:        spec.Kind,
		}
		if _, rows, err := s.ReadCSV(spec.Filename); err == nil {
			desc.Available = true
			desc.RowCount = len(rows)
		}
		out = append(out, desc)
	}
	return out
}

// ResolveDataset resolves a dataset key strictly from the allowlist.
func ResolveDataset(key string) (DatasetSpec, bool) {
	spec, ok := datasetMap[key]
	return spec, ok
}

// ResolveArtifactPath resolves a whitelisted artifact key to an absolute path.
func (s *Store) ResolveArtifactPath(key string) (string, string, bool) {
	mapping := map[string]struct {
		rel      string
		mimeType string
	}{
		"report_pdf":      {filepath.Join("report", "report.pdf"), "application/pdf"},
		"report_tex":      {filepath.Join("report", "report.tex"), "text/plain; charset=utf-8"},
		"slides_pptx":     {filepath.Join("slides", "presentation.pptx"), "application/vnd.openxmlformats-officedocument.presentationml.presentation"},
		"verification_md": {"VERIFICATION.md", "text/markdown; charset=utf-8"},
		"readme_md":       {"README.md", "text/markdown; charset=utf-8"},
		"demo_fig":        {filepath.Join("figures", "demo_paths.png"), "image/png"},
	}
	if entry, ok := mapping[key]; ok {
		return filepath.Join(s.RootDir, entry.rel), entry.mimeType, true
	}
	// Allow fig1..fig9 PNGs via safe regex check
	figRe := regexp.MustCompile(`^fig[1-9]_[a-z_]+\.png$`)
	if figRe.MatchString(key) {
		return filepath.Join(s.RootDir, "figures", key), "image/png", true
	}
	return "", "", false
}

// ParseAuditPasses extracts dated audit passes from VERIFICATION.md.
func (s *Store) ParseAuditPasses() (string, []AuditPassSummary) {
	raw, err := os.ReadFile(filepath.Join(s.RootDir, "VERIFICATION.md"))
	if err != nil {
		return "", nil
	}
	content := string(raw)
	passes := make([]AuditPassSummary, 0, 3)
	var current *AuditPassSummary
	for _, line := range strings.Split(content, "\n") {
		trim := strings.TrimSpace(line)
		if strings.HasPrefix(trim, "### Audit Pass ") {
			if current != nil {
				passes = append(passes, *current)
			}
			current = &AuditPassSummary{
				PassTitle: strings.TrimPrefix(trim, "### "),
				Checks:    []string{},
			}
			continue
		}
		if current == nil {
			continue
		}
		if strings.HasPrefix(trim, "- **Timestamp:**") {
			current.Timestamp = strings.TrimSpace(strings.TrimPrefix(trim, "- **Timestamp:**"))
		} else if strings.HasPrefix(trim, "- **Clean Rebuild:**") || strings.HasPrefix(trim, "- **Defects Found:**") {
			if current.Summary != "" {
				current.Summary += " "
			}
			current.Summary += strings.ReplaceAll(strings.TrimPrefix(trim, "- "), "**", "")
		} else if strings.Contains(trim, "**PASS**") || strings.Contains(trim, "**FAIL**") {
			clean := strings.ReplaceAll(strings.TrimPrefix(trim, "- "), "**", "")
			current.Checks = append(current.Checks, clean)
		}
	}
	if current != nil {
		passes = append(passes, *current)
	}
	return content, passes
}
