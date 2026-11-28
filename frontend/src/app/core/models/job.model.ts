export type JobPriority = 'low' | 'normal' | 'high';

export type JobStatus =
  'queued' |
  'running' |
  'succeeded' |
  'failed' |
  'cancelled';

export type GpuCount = 1 | 2 | 4 | 8;

export interface JobCreate {
  team: string;
  gpus: GpuCount;
  estimated_minutes: number;
  priority: JobPriority;
  idempotency_key: string;
}

export interface Job extends JobCreate {
  id: number;
  status: JobStatus;
  submitted_at: number;
  started_at: number | null;
  completed_at: number | null;
  node_id: number | null;
  error_message: string | null;
}