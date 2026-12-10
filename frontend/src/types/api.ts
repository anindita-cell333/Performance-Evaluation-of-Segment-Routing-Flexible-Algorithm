export interface HealthResponse {
  status: string;
  project_root: string;
  python_executable: string;
  python_available: boolean;
  results_present: boolean;
  missing_artifacts: string[];
  stale_warning: boolean;
  stale_reason?: string;
  newest_source_mod?: string;
  oldest_result_mod?: string;
  requires_run_all_note: string;
}

export interface AuthorInfo {
  name: string;
  id: string;
  email: string;
}

export interface ProjectMeta {
  title: string;
  course: string;
  institution: string;
  date: string;
  github_url: string;
  authors: AuthorInfo[];
}

export interface ArtifactLink {
  key: string;
  label: string;
  url: string;
  available: boolean;
  size_bytes: number;
  modified?: string;
}

export interface DatasetDescriptor {
  key: string;
  filename: string;
  description: string;
  kind: string;
  available: boolean;
  row_count: number;
}

export interface OverviewResponse {
  data_source: string;
  meta: ProjectMeta;
  baseline_params: Array<Record<string, string | number>>;
  fads: Array<Record<string, string | number>>;
  key_metrics: Record<string, string | number>;
  artifacts: ArtifactLink[];
  results_present: boolean;
  missing_artifacts: string[];
  stale_warning: boolean;
  stale_reason?: string;
  available_datasets: DatasetDescriptor[];
}

export interface SweepResponse {
  sweep: string;
  title: string;
  varied_param: string;
  fixed_baseline: string;
  seed_count_note: string;
  error_bar_method: string;
  data_source: string;
  rows: Array<Record<string, string | number>>;
}

export interface RawDatasetResponse {
  dataset: string;
  filename: string;
  data_source: string;
  total_rows: number;
  limit: number;
  offset: number;
  columns: string[];
  rows: Array<Record<string, string | number>>;
}

export interface AuditPassSummary {
  pass_title: string;
  timestamp: string;
  summary: string;
  checks: string[];
}

export interface ValidationCheckRow {
  algo_id: number;
  expected: {
    path_0_3: number[];
    cost: number;
    delay_ms: number;
    r0_lfib: number;
    r5_lfib: number;
    r0_spf: number;
    r5_spf: number;
  };
  actual: {
    path_0_3: number[];
    cost: number;
    delay_ms: number;
    r0_lfib: number;
    r5_lfib: number;
    r0_spf: number;
    r5_spf: number;
  };
  passed: boolean;
}

export interface ValidationResponse {
  data_source: string;
  saved_6node_rows: Array<Record<string, string | number>>;
  live_6node_result?: {
    all_passed: boolean;
    checks: ValidationCheckRow[];
    simulation: SimulationResponse;
  };
  live_check_ran: boolean;
  live_check_error?: string;
  verification_md: string;
  audit_passes: AuditPassSummary[];
  stale_warning: boolean;
  stale_reason?: string;
  results_present: boolean;
  missing_artifacts: string[];
}

export interface SimulateRequest {
  seed: number;
  num_routers: number;
  num_flex_algos: 0 | 1 | 2 | 4;
  excluded_pct: number;
  support_pct: number;
}

export interface SegmentItem {
  kind: "node" | "adj";
  label: number;
  router_id: number;
  from_router: number | null;
}

export interface PathDetail {
  path: number[];
  delay_ms: number;
  igp_cost: number;
  next_hop: number;
  dest_sid: number;
  algo0_segment_list: SegmentItem[];
  sids_saved: number;
}

export interface UnreachableReason {
  code: "src_unsupported" | "dst_unsupported" | "both_unsupported" | "partitioned";
  message: string;
}

export interface RouterInfo {
  id: number;
  x: number;
  y: number;
  supported_algos: number[];
  sids: Record<string, number>;
  prefix_lfib_entries: number;
  adj_lfib_entries: number;
  total_lfib_entries: number;
  spf_runs: number;
  per_algo_prefix_entries: Record<string, number>;
}

export interface LinkInfo {
  u: number;
  v: number;
  igp_cost: number;
  delay: number;
  colour: "red" | "blue" | "none";
}

export interface FadStatus {
  algo_id: number;
  name: string;
  metric_type: string;
  exclude_colors: string[];
  description: string;
  participants: number[];
  active_links_count: number;
  removed_nodes: number[];
  removed_links_by_colour: number[][];
  removed_links_by_support: number[][];
  num_components: number;
  components: number[][];
}

export interface AlgorithmSummary {
  algo_id: number;
  metric_type: string;
  num_participants: number;
  reachable_pairs: number;
  participant_pairs: number;
  total_network_pairs: number;
  reachability_participants_pct: number;
  reachability_network_pct: number;
  num_components: number;
  comparable_pairs: number;
  mean_delay_ms: number;
  mean_algo0_delay_ms: number;
  mean_delay_reduction_pct: number;
  mean_delay_reduction_ms: number;
  mean_cost_penalty_pct: number;
  paths: Record<string, Record<string, PathDetail>>;
  unreachable_reasons: Record<string, Record<string, UnreachableReason>>;
}

export interface LfibEntry {
  algo_id: number;
  dest_router: number;
  prefix_sid: number;
  next_hop: number;
  path_cost: number;
  path_delay: number;
}

export interface SimulationResponse {
  source: string;
  config: {
    seed: number | null;
    num_routers: number;
    num_links: number;
    avg_degree: number;
    num_flex_algos: number;
    excluded_pct: number;
    support_pct: number;
  };
  state_summary: {
    mean_prefix_lfib: number;
    min_prefix_lfib: number;
    max_prefix_lfib: number;
    mean_adj_lfib: number;
    mean_total_lfib: number;
    mean_spf_runs: number;
  };
  routers: RouterInfo[];
  links: LinkInfo[];
  fads: FadStatus[];
  algorithms: Record<string, AlgorithmSummary>;
  lfib: Record<string, LfibEntry[]>;
}
