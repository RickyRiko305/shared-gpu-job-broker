
export interface JobMetrics {
  total: number;
  queued: number;
  running: number;
  succeeded: number;
  failed: number;
  cancelled: number;
  terminal: number;
  success_rate_percentage: number | null;
}

export interface NodeMetrics {
  total: number;
  alive: number;
  starting: number;
  ready: number;
  terminated: number;
  failed: number;
}

export interface QueueWaitMetrics {
  sample_count: number;
  average_seconds: number | null;
  p50_seconds: number | null;
  p95_seconds: number | null;
  max_seconds: number | null;
}

export interface QueueBacklogMetrics {
  queued_jobs: number;
  unassigned_jobs: number;
  reserved_jobs: number;
  average_wait_seconds: number | null;
  max_wait_seconds: number | null;
}

export interface TurnaroundMetrics {
  sample_count: number;
  average_seconds: number | null;
  p95_seconds: number | null;
  max_seconds: number | null;
}

export interface GpuUtilizationMetrics {
  provisioned_gpu_seconds: number;
  used_gpu_seconds: number;
  unused_gpu_seconds: number;
  utilization_percentage: number;
}

export interface ThroughputMetrics {
  observation_seconds: number;
  completed_jobs_per_hour: number;
  successful_jobs_per_hour: number;
}

export interface CostMetrics {
  currency: string;
  total_cost: number;
  cost_per_successful_job: number | null;
}

export interface TeamMetrics {
  jobs: JobMetrics;
  queue_wait: QueueWaitMetrics;
  queue_backlog: QueueBacklogMetrics;
  turnaround: TurnaroundMetrics;
  gpu_utilization: GpuUtilizationMetrics;
  total_nodes: number;
  total_cost: number;
  cost_per_successful_job: number | null;
}

export interface PerformanceMetrics {
  current_time: number;
  jobs: JobMetrics;
  nodes: NodeMetrics;
  queue_wait: QueueWaitMetrics;
  queue_backlog: QueueBacklogMetrics;
  turnaround: TurnaroundMetrics;
  throughput: ThroughputMetrics;
  gpu_utilization: GpuUtilizationMetrics;
  cost: CostMetrics;
  teams: Record<string, TeamMetrics>;
}

export interface NodeCost {
  node_id: number;
  provider_node_id: string;
  node_type: string;
  team: string;
  status: string;
  lifetime_seconds: number;
  billable_seconds: number;
  price_per_hour: number;
  cost: number;
}

export interface CostSummary {
  current_time: number;
  currency: string;
  total_cost: number;
  total_nodes: number;
  team_costs: Record<string, number>;
  node_costs: NodeCost[];
}
