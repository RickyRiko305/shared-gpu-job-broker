
export interface PolicyMetric {
  metric: string;
  round_robin: number | null;
  fifo: number | null;
  difference: number | null;
  direction: 'lower' | 'higher' | 'neutral';
  improvement_percentage: number | null;
  better_policy: string;
}

export interface PolicyComparisonReport {

  workload: {
    total_records: number;
    valid_jobs: number;
    rejected_records: number;
    used_gpu_hours: number;
  };

  summary: {
    cost_savings_usd: number;
    cost_savings_percentage: number;
    gpu_utilization_difference_pp: number;
    average_wait_improvement_percentage: number;
    p95_wait_improvement_percentage: number;
  };

  overall_metrics: PolicyMetric[];

  teams: Record<string, {
    total_jobs: number;
    metrics: PolicyMetric[];
  }>;

  replay_execution: {
    round_robin_seconds: number;
    fifo_seconds: number;
    fifo_to_round_robin_runtime_ratio: number | null;
  };
}
