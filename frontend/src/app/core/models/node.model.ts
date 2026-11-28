export type NodeType = 'gpu-s' | 'gpu-m' | 'gpu-l';

export type NodeStatus =
  'starting' |
  'ready' |
  'terminated' |
  'failed';

export interface GpuNode {
  id: number;
  provider_node_id: string;
  node_type: NodeType;
  total_gpus: number;
  allocated_gpus: number;
  free_gpus: number;
  team: string;
  status: NodeStatus;
  launched_at: number;
  ready_at: number | null;
  terminated_at: number | null;
  last_idle_at: number | null;
}