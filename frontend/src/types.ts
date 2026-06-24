export interface Finding {
  rule_id: string;
  severity: string;           // raw: ERROR, WARNING
  severity_label: string;     // normalized: CRITICAL, HIGH, MEDIUM, LOW, INFO
  owasp_category: string;
  line_start: number;
  line_end: number;
  code_snippet: string;
  message: string;
  language: string;
  plain_english: string;
  fix_suggestion: string;
  file_path?: string | null;
  is_error?: boolean;
}

export interface SeverityCounts {
  CRITICAL: number;
  HIGH: number;
  MEDIUM: number;
  LOW: number;
  INFO: number;
}

export interface ScoreData {
  score: number;
  grade: string;
  label: string;
  color: string;
  severity_counts: SeverityCounts;
  total_findings: number;
}

export interface ScanResponse {
  status: string;
  language: string;
  report_id?: string;
  share_url?: string;
  created_at?: string;
  input_type?: string;
  source_url?: string | null;
  findings: Finding[];
  score: ScoreData;
  scanner_errors: Finding[];
  total_findings: number;
}

export type InputMode = 'paste' | 'upload' | 'github';
export type Language = 'auto' | 'python' | 'javascript' | 'typescript' | 'java' | 'go' | 'php';
