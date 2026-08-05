export type DroneStatus = 'active' | 'landed' | 'lost_signal';

export type PipelineRunStatus = 'started' | 'completed' | 'failed';

export interface DroneRecord {
  id: number;
  drone_id: string;
  drone_type: string | null;
  operator_id: string | null;
  latitude: number;
  longitude: number;
  altitude_m: number;
  speed_kmh: number | null;
  battery_percent: number;
  /** ISO-8601 UTC, e.g. "2026-08-01T08:00:00Z" */
  timestamp: string;
  status: DroneStatus;
  pipeline_run_id: number | null;
  /** ISO-8601 UTC */
  ingested_at: string;
}

export interface DroneDetail {
  latest: DroneRecord;
  /** Oldest -> newest */
  history: DroneRecord[];
  record_count: number;
}

export interface PaginatedDrones {
  items: DroneRecord[];
  total: number;
  limit: number;
  offset: number;
}

export interface Rejection {
  row_index: number;
  field: string;
  reason: string;
}

export interface PipelineRun {
  id: number;
  started_at: string | null;
  finished_at: string | null;
  status: PipelineRunStatus;
  total_records: number;
  valid_records: number;
  invalid_records: number;
  error_message: string | null;
  source: string | null;
  duration_seconds: number | null;
}

export interface PipelineRunDetail extends PipelineRun {
  rejections: Rejection[];
}

export interface Stats {
  total_records: number;
  unique_drones: number;
  by_status: Record<string, number>;
  by_drone_type: Record<string, number>;
  low_battery_count: number;
  average_battery: number | null;
  /** ISO-8601 UTC */
  latest_timestamp: string | null;
  last_run: PipelineRun | null;
}

/**
 * Mirrors the /api/drones query parameters. `from`/`to` are the actual query
 * param names on the backend (DroneFilters.from_ts/to_ts aliased to from/to).
 */
export interface DroneFilters {
  drone_type?: string | null;
  status?: DroneStatus | null;
  operator_id?: string | null;
  min_battery?: number | null;
  from?: string | null;
  to?: string | null;
  latest_only?: boolean;
  limit?: number;
  offset?: number;
}
