# GPU Job Broker - Scheduling Policy Comparison

## Workload Summary

- Total records: 494
- Valid jobs: 492
- Rejected records: 2
- Used GPU-hours: 2103.7

## Key Findings

- Round Robin cost savings: $58.68
- Cost savings percentage: 2.05%
- GPU utilization difference: 1.66 percentage points
- Average queue wait improvement: 12.21%
- P95 queue wait improvement: 11.44%

## Overall Performance

| Metric | Round Robin | FIFO | RR Improvement (%) | Better Policy |
|---|---:|---:|---:|---|
| Total cost (USD) | 2,798.44 | 2,857.11 | 2.05 | round_robin |
| Cost per successful job (USD) | 6.32 | 6.45 | 2.05 | round_robin |
| GPU utilization (%) | 81.61 | 79.95 | 2.08 | round_robin |
| Unused GPU seconds | 1,706,381.00 | 1,899,058.00 | 10.15 | round_robin |
| Average queue wait (seconds) | 3,933.00 | 4,479.99 | 12.21 | round_robin |
| Median queue wait (seconds) | 474.00 | 461.50 | -2.71 | fifo |
| P95 queue wait (seconds) | 15,219.00 | 17,185.00 | 11.44 | round_robin |
| Maximum queue wait (seconds) | 16,800.00 | 18,614.00 | 9.75 | round_robin |
| Average turnaround (seconds) | 9,347.63 | 9,894.63 | 5.53 | round_robin |
| P95 turnaround (seconds) | 18,600.00 | 20,320.00 | 8.46 | round_robin |
| Completed jobs per hour | 3.05 | 3.05 | 0.00 | equal |
| Total nodes provisioned | 200.00 | 194.00 | N/A | not_applicable |
| Failed nodes | 4.00 | 4.00 | 0.00 | equal |

## Team-Level Performance

### forecast

Total jobs: 64

| Metric | Round Robin | FIFO | RR Improvement (%) | Better Policy |
|---|---:|---:|---:|---|
| Average queue wait (seconds) | 597.05 | 483.03 | -23.61 | fifo |
| P95 queue wait (seconds) | 2,746.00 | 2,287.00 | -20.07 | fifo |
| Maximum queue wait (seconds) | 5,026.00 | 3,055.00 | -64.52 | fifo |
| GPU utilization (%) | 72.86 | 72.57 | 0.40 | round_robin |
| Total cost (USD) | 249.23 | 250.28 | 0.42 | round_robin |
| Cost per successful job (USD) | 4.45 | 4.47 | 0.42 | round_robin |

### nlp

Total jobs: 83

| Metric | Round Robin | FIFO | RR Improvement (%) | Better Policy |
|---|---:|---:|---:|---|
| Average queue wait (seconds) | 498.02 | 510.45 | 2.44 | round_robin |
| P95 queue wait (seconds) | 1,616.00 | 2,005.00 | 19.40 | round_robin |
| Maximum queue wait (seconds) | 1,991.00 | 3,576.00 | 44.32 | round_robin |
| GPU utilization (%) | 80.45 | 76.30 | 5.44 | round_robin |
| Total cost (USD) | 499.74 | 526.08 | 5.01 | round_robin |
| Cost per successful job (USD) | 7.24 | 7.62 | 5.01 | round_robin |

### platform

Total jobs: 25

| Metric | Round Robin | FIFO | RR Improvement (%) | Better Policy |
|---|---:|---:|---:|---|
| Average queue wait (seconds) | 606.28 | 2,585.16 | 76.55 | round_robin |
| P95 queue wait (seconds) | 3,010.00 | 17,137.00 | 82.44 | round_robin |
| Maximum queue wait (seconds) | 4,630.00 | 17,197.00 | 73.08 | round_robin |
| GPU utilization (%) | 57.92 | 53.63 | 8.00 | round_robin |
| Total cost (USD) | 374.61 | 407.61 | 8.10 | round_robin |
| Cost per successful job (USD) | 17.03 | 18.53 | 8.10 | round_robin |

### speech

Total jobs: 56

| Metric | Round Robin | FIFO | RR Improvement (%) | Better Policy |
|---|---:|---:|---:|---|
| Average queue wait (seconds) | 662.70 | 420.50 | -57.60 | fifo |
| P95 queue wait (seconds) | 1,504.00 | 1,363.00 | -10.34 | fifo |
| Maximum queue wait (seconds) | 13,587.00 | 1,987.00 | -583.79 | fifo |
| GPU utilization (%) | 93.57 | 93.00 | 0.61 | round_robin |
| Total cost (USD) | 1,123.46 | 1,129.53 | 0.54 | round_robin |
| Cost per successful job (USD) | 22.47 | 22.59 | 0.54 | round_robin |

### vision

Total jobs: 264

| Metric | Round Robin | FIFO | RR Improvement (%) | Better Policy |
|---|---:|---:|---:|---|
| Average queue wait (seconds) | 6,830.38 | 7,737.50 | 11.72 | round_robin |
| P95 queue wait (seconds) | 16,022.00 | 17,965.00 | 10.82 | round_robin |
| Maximum queue wait (seconds) | 16,800.00 | 18,614.00 | 9.75 | round_robin |
| GPU utilization (%) | 77.40 | 78.31 | -1.16 | fifo |
| Total cost (USD) | 551.39 | 543.61 | -1.43 | fifo |
| Cost per successful job (USD) | 2.24 | 2.21 | -1.43 | fifo |

## Replay Execution Time

- Round Robin: 195.993 seconds
- FIFO: 2283.512 seconds
- FIFO / Round Robin runtime ratio: 11.65

## Interpretation Notes

- Positive improvement values favor Round Robin.
- Negative improvement values favor FIFO.
- Job outcomes are predetermined by the trace.
- Runtime differences are implementation-dependent.
- Results represent one workload and provider configuration.
- Aggregate workload validation does not prove identical input records.
- A lower node count does not necessarily imply lower cost.