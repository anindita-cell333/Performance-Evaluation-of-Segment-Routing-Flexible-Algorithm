package api

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// PythonRunner abstracts subprocess invocation of the Python Flex-Algo JSON bridge.
type PythonRunner interface {
	Ping(ctx context.Context) (string, bool)
	Simulate(ctx context.Context, req SimulateRequest) (json.RawMessage, error)
	Validate6Node(ctx context.Context) (json.RawMessage, error)
}

// ExecPythonRunner executes `python -m flexalgo.bridge` with bounded timeouts.
type ExecPythonRunner struct {
	PythonBin string
	RootDir   string
	Timeout   time.Duration
}

// NewExecPythonRunner creates a subprocess runner bound to ``rootDir``.
func NewExecPythonRunner(pythonBin, rootDir string) *ExecPythonRunner {
	if pythonBin == "" {
		pythonBin = "python"
	}
	return &ExecPythonRunner{
		PythonBin: pythonBin,
		RootDir:   rootDir,
		Timeout:   15 * time.Second,
	}
}

func (r *ExecPythonRunner) runBridge(ctx context.Context, args ...string) (json.RawMessage, error) {
	runCtx, cancel := context.WithTimeout(ctx, r.Timeout)
	defer cancel()

	fullArgs := append([]string{"-m", "flexalgo.bridge"}, args...)
	cmd := exec.CommandContext(runCtx, r.PythonBin, fullArgs...)
	cmd.Dir = r.RootDir

	srcPath := filepath.Join(r.RootDir, "src")
	cmd.Env = append(cmd.Environ(), "PYTHONPATH="+srcPath)

	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	if err := cmd.Run(); err != nil {
		if runCtx.Err() == context.DeadlineExceeded {
			return nil, fmt.Errorf("python bridge timed out after %s", r.Timeout)
		}
		errMsg := strings.TrimSpace(stderr.String())
		if errMsg == "" {
			errMsg = err.Error()
		}
		return nil, fmt.Errorf("python bridge error: %s", errMsg)
	}

	raw := bytes.TrimSpace(stdout.Bytes())
	if !json.Valid(raw) {
		return nil, fmt.Errorf("python bridge returned invalid JSON")
	}
	return json.RawMessage(raw), nil
}

// Ping checks whether Python and the flexalgo package are executable.
func (r *ExecPythonRunner) Ping(ctx context.Context) (string, bool) {
	runCtx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()

	cmd := exec.CommandContext(runCtx, r.PythonBin, "--version")
	out, err := cmd.CombinedOutput()
	if err != nil {
		return r.PythonBin, false
	}
	return strings.TrimSpace(string(out)), true
}

// Simulate executes an interactive Flex-Algo run via the Python bridge.
func (r *ExecPythonRunner) Simulate(ctx context.Context, req SimulateRequest) (json.RawMessage, error) {
	return r.runBridge(
		ctx,
		"simulate",
		"--seed", strconv.Itoa(req.Seed),
		"--routers", strconv.Itoa(req.NumRouters),
		"--algos", strconv.Itoa(req.NumFlexAlgos),
		"--excluded", strconv.FormatFloat(req.ExcludedPct, 'f', 4, 64),
		"--support", strconv.FormatFloat(req.SupportPct, 'f', 4, 64),
	)
}

// Validate6Node executes the hand-checkable 6-node baseline validation in Python.
func (r *ExecPythonRunner) Validate6Node(ctx context.Context) (json.RawMessage, error) {
	return r.runBridge(ctx, "validate-6node")
}
