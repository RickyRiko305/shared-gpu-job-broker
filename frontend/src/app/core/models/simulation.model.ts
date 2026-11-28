export interface SimulationTime {
  current_time: number;
}

export interface SimulationAdvanceResponse {
  current_time: number;
  advanced_seconds: number;
}

export interface SchedulerResponse {
  message: string;
  current_time: number;
}