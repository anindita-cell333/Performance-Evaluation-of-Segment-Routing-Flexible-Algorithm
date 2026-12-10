package main

import (
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"time"

	"flexalgo-backend/internal/api"
)

func detectProjectRoot(explicit string) (string, error) {
	if explicit != "" {
		abs, err := filepath.Abs(explicit)
		if err == nil && isProjectRoot(abs) {
			return abs, nil
		}
		return "", fmt.Errorf("specified root %q does not contain run_all.py and src/flexalgo/bridge.py", explicit)
	}
	if envRoot := os.Getenv("FLEXALGO_ROOT"); envRoot != "" {
		abs, err := filepath.Abs(envRoot)
		if err == nil && isProjectRoot(abs) {
			return abs, nil
		}
	}
	cwd, err := os.Getwd()
	if err == nil {
		for _, candidate := range []string{cwd, filepath.Dir(cwd), filepath.Dir(filepath.Dir(cwd))} {
			if isProjectRoot(candidate) {
				return candidate, nil
			}
		}
	}
	return "", fmt.Errorf("could not locate project root containing run_all.py")
}

func isProjectRoot(dir string) bool {
	if _, err := os.Stat(filepath.Join(dir, "run_all.py")); err != nil {
		return false
	}
	if _, err := os.Stat(filepath.Join(dir, "src", "flexalgo", "bridge.py")); err != nil {
		return false
	}
	return true
}

func detectPython(root, explicit string) string {
	if explicit != "" {
		return explicit
	}
	if envPy := os.Getenv("FLEXALGO_PYTHON"); envPy != "" {
		return envPy
	}
	for _, rel := range []string{
		filepath.Join(root, ".venv", "Scripts", "python.exe"),
		filepath.Join(root, ".venv", "bin", "python"),
	} {
		if _, err := os.Stat(rel); err == nil {
			return rel
		}
	}
	return "python"
}

func main() {
	portFlag := flag.String("port", "", "HTTP listen port (default 8080 or PORT env)")
	rootFlag := flag.String("root", "", "Project root directory")
	pyFlag := flag.String("python", "", "Python executable path")
	staticFlag := flag.String("static", "", "Optional frontend/dist directory for production single-server mode")
	flag.Parse()

	port := *portFlag
	if port == "" {
		port = os.Getenv("PORT")
	}
	if port == "" {
		port = "8080"
	}

	root, err := detectProjectRoot(*rootFlag)
	if err != nil {
		log.Fatalf("startup error: %v", err)
	}
	pythonBin := detectPython(root, *pyFlag)

	staticDir := *staticFlag
	if staticDir == "" {
		candidate := filepath.Join(root, "frontend", "dist")
		if info, statErr := os.Stat(candidate); statErr == nil && info.IsDir() {
			staticDir = candidate
		}
	}

	store := api.NewStore(root)
	runner := api.NewExecPythonRunner(pythonBin, root)
	srv := api.NewServer(store, runner, staticDir)

	httpServer := &http.Server{
		Addr:              ":" + port,
		Handler:           srv.Handler(),
		ReadHeaderTimeout: 5 * time.Second,
	}

	log.Printf("Flex-Algo Go API listening on http://localhost:%s (root=%s, python=%s, static=%q)", port, root, pythonBin, staticDir)
	if err := httpServer.ListenAndServe(); err != nil {
		log.Fatalf("server error: %v", err)
	}
}
