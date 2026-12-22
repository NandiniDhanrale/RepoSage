/** Types mirroring the backend /api/v1 schemas (backend/app/schemas). */

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface Repository {
  id: number;
  owner: string;
  name: string;
  full_name: string;
  default_branch: string;
  indexing_status: string;
  last_indexed_sha: string | null;
  created_at: string;
}

export interface IndexingStatus {
  repository_id: number;
  indexing_status: string;
  last_indexed_sha: string | null;
  files_indexed: number;
  chunks_indexed: number;
}

export interface RepositoryOverview {
  full_name: string;
  languages: Record<string, number>;
  file_count: number;
  top_level_directories: string[];
  important_modules: string[];
  test_files: string[];
  entry_points: string[];
}

export interface SearchResult {
  chunk_id: number;
  file_path: string;
  symbol_name: string;
  symbol_type: string;
  start_line: number;
  end_line: number;
  content: string;
  score: number;
  source_url: string;
}

export interface SearchResponse {
  repository_id: number;
  query: string;
  method: string;
  results: SearchResult[];
}

export interface AskResponse {
  answer: string;
  citations: SearchResult[];
  uncertainty: boolean;
  note: string;
}

export interface Issue {
  id: number;
  repository_id: number;
  github_issue_number: number;
  title: string;
  description: string;
  author: string;
  status: string;
  labels: string[];
  url: string;
  category: string;
  priority: string;
  created_at: string;
}

export interface DuplicateCandidate {
  id: number;
  issue_id: number;
  candidate_issue_id: number;
  similarity_score: number;
  detection_method: string;
  review_status: string;
  created_at: string;
}

export interface AgentStep {
  id: number;
  node_name: string;
  status: string;
  execution_duration_seconds: number;
  sanitized_output: string;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface GeneratedArtifact {
  id: number;
  artifact_type: string;
  artifact_content: string;
  content_hash: string;
  created_at: string;
}

export interface AgentRun {
  id: number;
  repository_id: number;
  issue_id: number;
  workflow_version: string;
  status: string;
  current_step: string;
  retry_count: number;
  token_usage: number;
  estimated_cost_usd: number;
  error: string | null;
  created_at: string;
}

export interface AgentRunSummary {
  id: number;
  issue_id: number;
  issue_title: string;
  issue_number: number | null;
  status: string;
  current_step: string;
  created_at: string;
}

export interface AgentRunDetail extends AgentRun {
  steps: AgentStep[];
  artifacts: GeneratedArtifact[];
}

export interface ReviewPackage {
  run: AgentRun;
  issue_title: string;
  issue_url: string;
  category: string;
  priority: string;
  duplicates: DuplicateCandidate[];
  relevant_files: string[];
  regression_test: string;
  proposed_patch: string;
  validation_passed: boolean;
  validation_output: string;
  risks: string[];
  tokens_used: number;
}

export interface PullRequest {
  id: number;
  agent_run_id: number;
  github_pr_number: number | null;
  github_pr_url: string;
  branch_name: string;
  status: string;
  created_at: string;
}

export interface Metrics {
  repositories: number;
  issues: number;
  agent_runs: number;
  agent_runs_by_status: Record<string, number>;
  pull_requests: number;
  total_tokens_used: number;
  total_estimated_cost_usd: number;
}
