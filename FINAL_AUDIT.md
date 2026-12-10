# Project 8 audit
Baseline evidence before repairs

| Requirement | Code / test | Raw / report / demo evidence | Baseline |
|---|---|---|---|
| Generated network >=10 | topology.py minimum 2, bridge minimum 6 | sweeps N=20, CLI N=12 | FAIL |
| Routing, state and pruning | spf, pruning, state, sid modules and existing pytest suite | baseline_6node_validation.csv | independent review pending |
| Three independent factors and intervals | experiments.py and stats.py | raw and summary sweep CSVs | independent review pending |
| Report and presentation | build_report.py, build_slides.py | PDF, PPTX, README demo | visual inspection pending |
| Complete source package | submission.zip | backend, frontend, bridge absent | FAIL |
| Identification and GitHub link | report/meta.yaml | placeholders | FAIL |

## Final passes, December 6, 2026

1. Assignment compliance: FAIL. Read general instructions and rubric on pages 1-2 and Project 8 on pages 17-18. Report metadata still contains author, ID, email and GitHub placeholders. The PDF describes the factor levels as examples. All requested levels are present, with supplementary baseline and intermediate settings. Source authorship, historical LLM contributions and individual viva performance need student confirmation.
2. Scientific correctness and reproducibility: PASS for the checks below. Fresh Python 3.13 environment installed requirements.txt and the editable package. A separate extracted source tree reproduced 17 passing tests, 95.77% coverage, clean Ruff, 9 PNG/PDF figure pairs, 6 report pages and 13 slides. Its report builder included the citation link repair. Full reproduction exited 0 in 48.86 seconds.
3. Submission and live demo: FAIL on student details. Regenerated report and deck rendered in PyMuPDF and PowerPoint. Reviewed contact sheets of all pages and slides. Report page six has an empty second column. Slides containing paired charts need presentation-size viewing. Ten PDF link annotations were verified after repairing plain-text bibliography URLs. No end-to-end external URL availability check.

| Requirement | Status | Final evidence |
|---|---|---|
| Generated size and link attributes | PASS | Generator, bridge, Go and Explorer enforce 10 minimum. New test rejects 9, accepts 10 and tests 50% exclusion with zero support. Odd link counts now leave one neutral link when equal red/blue counts would exceed the available links. |
| SPF, pruning, SIDs and state | PASS | Source scan found NetworkX only in spf.py. Suite checks Bellman-Ford oracle, unsupported routers, reachable entries and SPF counts. |
| Small independent calculation | PASS | From fixture edges, R0 to R3 via 5 costs 4 and takes 2 ms. With red excluded and R5 unsupported, lowest delay via 4 is 4 ms. Lowest IGP cost without red goes via 1,2 at cost 6 and 30 ms. Ordered reachable pairs are 30,20,30. R0 Prefix SIDs are 16000,16006,16012, remote prefix counts 5,4,5. R5 counts 5,0,5. R0/R5 SPF counts 3/2. Compared with baseline_6node_validation.csv. Expected values were derived from edges after the CSV had already been opened, so this was not a blind test. |
| Experiments and error bars | PASS | 705 raw rows across the three routing sweeps. Each setting/algorithm has 15 distinct seeds. Across 517 metric groups recomputed means and 95% t interval half-widths using sample SD and 14 degrees of freedom, tolerance 0.000002. Generated 15 distinct weighted topologies. At 50% support Algo 128 participant reachability averaged 54.222222%, versus 12.842105% across all ordered network pairs. |
| Delay comparison | PASS | metrics.py compares ordered pairs reachable in both algorithms and averages 100*(d0-dflex)/d0. Guard supplies zero for nonpositive d0; generated links have positive delays. At 30% exclusion mean delays 19.208623 and 21.663821 ms match printed values. |
| Browser/API and demo | PASS for sampled flows | Edge exercised all five tabs at desktop/mobile widths, mobile selector for an unsupported source, checkboxes, raw CSV download, three experiment tabs, live validation, demo seeds, algorithm buttons, exclusion/support changes and reset. Python and HTTP simulation returned equal entire payloads for seed 42. Browser displayed 8.26 ms. Boundary form with 10 routers, four algorithms, zero support and 45% exclusion returned 200. Injected HTTP 502 was visible. No page exceptions during development-server flow. |
| Every chart point, control, browser error path and document number | UNVERIFIED | Sampled browser, report and slide values; exhaustive per-control/per-number comparison and projector legibility were not established. |
| Frontend lint and frontend unit suite | FAIL | No lint/test scripts defined in frontend/package.json. TypeScript check and production build passed. |
| Archive completeness | PASS | Rebuilt from local source, tests, dashboard source and dist, figures, CSVs, report, slides, screenshots and instructions; verified CRCs and byte equality against workspace files. |
| Git and student information | FAIL | No .git metadata; git status returned 128. Student information and GitHub URL placeholders remain. |

Commands returning 0: python run_all.py (baseline, repaired workspace, fresh environment); python -m pip install -r requirements.txt; python -m pip install -e . --no-deps; python demo.py --out-fig <temporary PNG>; in backend, go test -count=1 ./... and go vet ./...; in frontend, npm run typecheck and npm run build. Production Go server and Vite development server were started with go run ./cmd/server and npm run dev -- --host 127.0.0.1. Service commands stay running. See README for PowerShell setup. Student must replace metadata, supply a working repository link, confirm credits, review regenerated artifacts, submit and perform the viva.
