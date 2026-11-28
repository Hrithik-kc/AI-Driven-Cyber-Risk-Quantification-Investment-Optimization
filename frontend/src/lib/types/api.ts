/**
 * API response and domain types matching backend schemas from /openapi.json.
 * Strictly mirrors the backend contract without invented fields.
 */

export type DataLabel =
  | "observed"
  | "user_provided"
  | "synthetic"
  | "predicted"
  | "imported"
  | "simulated";

export type DatasetType =
  | "assets"
  | "vulnerabilities"
  | "incident_assumptions"
  | "business_services"
  | "downtime_assumptions"
  | "framework_mappings"
  | "controls";

export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: unknown;
}

export interface UploadValidationError {
  row_number?: number;
  column?: string;
  value?: string;
  code: string;
  severity: "error" | "warning";
  message: string;
}

export interface SourceMetadata {
  source_name: string;
  source_type: string;
  imported_at: string;
  dataset_hash: string;
  dataset_version: number;
  data_label: DataLabel;
}

export interface UploadResponse {
  dataset_id?: number;
  dataset_type: DatasetType | string;
  status: "accepted" | "accepted_with_warnings" | "rejected" | "duplicate_dataset";
  rows_received: number;
  rows_accepted: number;
  rows_rejected: number;
  total_errors: number;
  total_warnings: number;
  errors: UploadValidationError[];
  warnings: (string | UploadValidationError)[];
  source_metadata?: SourceMetadata;
  message?: string;
}

export interface DatasetAuditRecord {
  id: number;
  dataset_type: string;
  dataset_version: number;
  sha256: string;
  source_name: string;
  source_type: string;
  data_label: DataLabel;
  imported_at: string;
  original_filename: string;
  raw_path: string;
  rows_received: number;
  rows_accepted: number;
  rows_rejected: number;
  status: string;
  validation_summary: Record<string, unknown>;
  superseded_by?: number | null;
}

export interface SourceHealthItem {
  source_id: string;
  name: string;
  source_type: string;
  status: "connected" | "disconnected" | "error" | "live" | "imported" | "simulated" | "unavailable";
  latency_ms: number;
  is_mock: boolean;
}

export interface SourcesHealthSummary {
  total_sources: number;
  connected_count: number;
  disconnected_count: number;
  error_count: number;
  sources: SourceHealthItem[];
}

export interface SeverityBreakdown {
  critical: number;
  high: number;
  medium: number;
  low: number;
}

export interface InventorySummary {
  total_assets: number;
  critical_assets: number;
  total_business_services: number;
  total_vulnerabilities: number;
  known_exploited_vulnerabilities: number;
  severity_breakdown: SeverityBreakdown;
}

export interface RiskQuantificationSummary {
  latest_assessment_id: number | null;
  baseline_eal: number;
  var_95: number;
  cvar_95: number;
  unit: string;
}

export interface PriorityFinding {
  cve_id: string;
  asset_id: string;
  cvss_score: number;
  known_exploited: boolean;
  status: string;
}

export interface RecentAssessmentItem {
  id: number;
  timestamp: string;
  eal: number;
  var_95: number;
  cvar_95: number;
  lef: number;
  lm_mean: number;
}

export interface OverviewDashboardResponse {
  status: string;
  generated_at: string;
  timestamp: string;
  inventory_summary: InventorySummary;
  risk_quantification: RiskQuantificationSummary;
  priority_findings: PriorityFinding[];
  recent_assessments: RecentAssessmentItem[];
}

export interface MetricItem {
  value: number;
  unit: string;
  label: string;
  description: string;
}

export interface VaRMetricItem {
  baseline: number;
  residual: number;
  reduction: number;
  unit: string;
  label: string;
  description: string;
}

export interface RosiMetricItem {
  value: number;
  unit: string;
  label: string;
  description: string;
  is_positive: boolean;
  status: string;
}

export interface ExecutiveMetrics {
  baseline_eal: MetricItem;
  residual_eal?: MetricItem;
  estimated_loss_reduction?: MetricItem;
  var_95?: VaRMetricItem;
  cvar_95?: VaRMetricItem;
  security_investment?: MetricItem;
  security_spend?: MetricItem;
  risk_reduction_pct?: MetricItem;
  rosi?: RosiMetricItem;
}

export interface ServiceRiskItem {
  service_id: string;
  name: string;
  criticality: string;
  asset_count: number;
  asset_value_inr: number;
  allocated_eal: number;
  allocated_residual_eal?: number;
  percentage_of_total_risk: number;
}

export interface CriticalityRiskItem {
  criticality: string;
  asset_count: number;
  total_value_inr: number;
  allocated_eal: number;
  percentage_of_total_risk: number;
}

export interface TopExposureItem {
  asset_id: string;
  criticality: string;
  internet_exposed: boolean;
  service_id?: string | null;
  asset_value_inr: number;
  allocated_risk_eal: number;
}

export interface ExposureSummary {
  critical_assets_count: number;
  kev_vulnerabilities_count: number;
  open_recommendations_count: number;
  active_controls_count: number;
}

export interface ExecutiveDashboardResponse {
  status: string;
  generated_at: string;
  timestamp: string;
  assessment_id: number | null;
  assessment_timestamp?: string | null;
  scenario_id?: string | null;
  has_data: boolean;
  metrics: ExecutiveMetrics;
  risk_by_service?: ServiceRiskItem[];
  risk_by_criticality?: CriticalityRiskItem[];
  top_enterprise_exposures?: TopExposureItem[];
  exposure_summary?: ExposureSummary;
  disclaimer?: string;
}

export interface TechnicalAssetItem {
  asset_id: string;
  asset_type: string;
  criticality: string;
  asset_value_inr: number;
  internet_exposed: boolean;
  owner?: string | null;
  service_id?: string | null;
  source: string;
  source_date: string;
  data_label: DataLabel;
}

export interface TechnicalVulnerabilityItem {
  cve_id: string;
  asset_id: string;
  cvss_score: number;
  known_exploited: boolean;
  status: string;
  age_days?: number;
  source: string;
  source_date?: string;
  data_label: DataLabel;
}

export interface RiskDriverItem {
  cve_id: string;
  asset_id: string;
  cvss_score: number;
  known_exploited: boolean;
  status: string;
  driver_type: string;
}

export interface TechnicalDashboardResponse {
  status: string;
  generated_at: string;
  timestamp: string;
  pagination: {
    page: number;
    page_size: number;
    total_assets: number;
    total_vulnerabilities: number;
  };
  assets: TechnicalAssetItem[];
  vulnerabilities: TechnicalVulnerabilityItem[];
  risk_drivers: RiskDriverItem[];
}

