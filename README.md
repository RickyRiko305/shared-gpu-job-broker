# Shared GPU Job Broker – Setup and User Guide

## 1. Overview

The Shared GPU Job Broker is a full-stack application designed to manage GPU workloads, automate resource allocation, monitor infrastructure costs, and evaluate scheduling policies using a simulated cloud environment.

## 2. Prerequisites

Ensure the following software is installed:

| Software | Version |
|---|---|
| Git | Latest stable |
| Python | 3.10 or above |
| Node.js | 22.22.2 |
| npm | 11.21.3 |
| Angular CLI | 21.2.31 |

SQLite is used as the database and does not require a separate database server.

## 3. Clone the Repository

```bash
git clone <github-repository-url>
cd shared-gpu-job-broker
```

For an existing repository:

```bash
git pull
```

## 4. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a Python virtual environment:

```bash
python -m venv venv
```

Activate the virtual environment:

**Windows (PowerShell):**

```powershell
.\venv\Scripts\Activate.ps1
```

**Linux/macOS:**

```bash
source venv/bin/activate
```

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Start the FastAPI application:

```bash
python -m uvicorn app.main:app --reload --port 8000
```

The SQLite database and required tables will be created automatically during application startup if they do not already exist.

**Backend URL:** http://localhost:8000

**Swagger API Documentation:** http://localhost:8000/docs

## 5. Frontend Setup

Open a new terminal from the project root.

```bash
cd frontend
```

Install the required dependencies:

```bash
npm ci
```

Install Angular CLI globally if required:

```bash
npm install -g @angular/cli@21.2.31
```

Start the Angular application:

```bash
ng serve --proxy-config proxy.conf.mjs
```

**Application URL:** http://localhost:4200

Ensure the backend and frontend applications are running simultaneously.

## 6. Workload Data and Replay Setup

The workload CSV file should be available in the project's `data` directory.

The CSV contains the following columns:

```text
submitted_at,team,gpus,estimated_minutes,actual_minutes,priority,outcome
```

Navigate to the backend directory and activate the Python virtual environment before executing the replay commands.

### Round Robin Policy

```bash
python -m app.replay.run_replay --trace ../data/workload_trace.csv --policy round_robin --output ../replay/results/round_robin
```

### FIFO Policy

```bash
python -m app.replay.run_replay --trace ../data/workload_trace.csv --policy fifo --output ../replay/results/fifo
```

### Generate Policy Comparison Report

```bash
python -m app.replay.compare_policies --round-robin ../replay/results/round_robin/replay_report.json --fifo ../replay/results/fifo/replay_report.json --output ../replay/results/comparison
```

Copy the generated `comparison_report.json` file from:

```text
replay/results/comparison/
```

To:

```text
frontend/public/
```

This report is used by the Policy Comparison screen.

**Note:** Replay execution is optional for normal application usage. If the comparison report is already available, replay execution can be skipped. Use new output directories when rerunning experiments to avoid conflicts with existing replay databases.

## 7. Application Usage

| Screen | Description |
|---|---|
| Dashboard | View overall job statistics, GPU utilization, infrastructure costs and queue performance. |
| Submit Job | Submit a GPU workload by specifying team, GPU requirements, estimated duration and priority. |
| Job Queue | Monitor job status, search jobs and view execution details. |
| GPU Nodes | Monitor provisioned nodes, allocated GPUs and available capacity. |
| Team Metrics | Review team-level performance, waiting times and resource utilization. |
| Cost Analysis | View infrastructure costs, team-level charges and node billing details. |
| Simulation | Advance simulated time and manually execute the scheduler. |
| Policy Comparison | Compare Round Robin and FIFO scheduling performance using historical replay results. |

## 8. Example Execution Workflow

1. Navigate to the Submit Job screen.
2. Enter the following sample workload:
   - Team: vision
   - Required GPUs: 4
   - Estimated Duration: 10 minutes
   - Priority: High
3. Submit the job.
4. Navigate to Job Queue and verify the job status.
5. Navigate to GPU Nodes and verify node provisioning.
6. Navigate to Simulation and advance time by 10 minutes.
7. Advance time further to complete the job execution.
8. Verify the completed job, GPU utilization and infrastructure costs.

## 9. Important Simulation Behaviour

- The application uses a simulated clock rather than real-world time.
- GPU nodes normally require 4–8 simulated minutes to become ready.
- Idle nodes are automatically terminated after 5 simulated minutes.
- Running the scheduler does not advance simulation time.
- Users must advance time through the Simulation screen to progress job execution and node lifecycle events.
- GPU nodes can only be shared between jobs belonging to the same team.
- The maximum number of simultaneously active nodes is 10.

## 10. Production Build

To generate the Angular production build:

```bash
cd frontend
ng build
```

The generated build files will be available in:

```text
frontend/dist/gpu-broker-ui/browser/
```
