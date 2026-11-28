
import argparse
import json
import time

from pathlib import Path
from dataclasses import asdict

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base

from app.replay.trace_loader import load_trace
from app.replay.replay_engine import run_trace_replay

from app.core.config import (
    SchedulingPolicy,
    scheduler_config
)


PROJECT_ROOT = (
    Path(__file__).resolve().parents[2]
)

DEFAULT_OUTPUT_DIRECTORY = (
    PROJECT_ROOT / "replay" / "results"
)


def main():

    parser = argparse.ArgumentParser(
        description="Shared GPU Job Broker Trace Replay"
    )

    parser.add_argument(
        "--trace",
        type=Path,
        required=True,
        help="Path to workload CSV"
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_DIRECTORY,
        help="Replay output directory"
    )

    parser.add_argument(
        "--policy",
        choices=[
            policy.value
            for policy in SchedulingPolicy
        ],
        default=SchedulingPolicy.ROUND_ROBIN.value,
        help="Scheduling policy used for replay"
    )

    args = parser.parse_args()

    scheduler_config.scheduling_policy = (
        SchedulingPolicy(args.policy)
    )

    print(
        f"Scheduling policy: "
        f"{scheduler_config.scheduling_policy.value}"
    )

    output_directory = args.output.resolve()

    output_directory.mkdir(
        parents=True,
        exist_ok=True
    )

    database_path = (
        output_directory / "replay.db"
    )

    report_path = (
        output_directory / "replay_report.json"
    )

    rejected_path = (
        output_directory / "rejected_records.json"
    )

    # Never overwrite a previous replay automatically.
    if database_path.exists():

        raise FileExistsError(
            f"Replay database already exists: "
            f"{database_path}. "
            "Choose a new output directory."
        )

    print("Loading workload trace...")

    trace_result = load_trace(args.trace)

    print(
        f"Total records: "
        f"{trace_result.total_records}"
    )

    print(
        f"Valid records: "
        f"{len(trace_result.jobs)}"
    )

    print(
        f"Rejected records: "
        f"{len(trace_result.rejected_records)}"
    )

    rejected_path.write_text(
        json.dumps(
            [
                asdict(record)
                for record in trace_result.rejected_records
            ],
            indent=4
        ),
        encoding="utf-8"
    )

    if not trace_result.jobs:

        raise ValueError(
            "No valid trace records found"
        )

    engine = create_engine(
        f"sqlite:///{database_path.as_posix()}",
        connect_args={
            "check_same_thread": False
        }
    )

    Base.metadata.create_all(bind=engine)

    SessionFactory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False
    )

    started_at = time.perf_counter()

    try:

        with SessionFactory() as db:

            report = run_trace_replay(
                db,
                trace_result.jobs
            )

    finally:

        engine.dispose()

    execution_seconds = (
        time.perf_counter() - started_at
    )

    report["input"] = {
        "trace_file": args.trace.name,
        "total_records": trace_result.total_records,
        "valid_records": len(trace_result.jobs),
        "rejected_records": len(
            trace_result.rejected_records
        )
    }

    report["execution_seconds"] = round(
        execution_seconds,
        3
    )

    report["scheduling_policy"] = (
        scheduler_config.scheduling_policy.value
    )

    report_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    performance = report["performance"]

    print("\nReplay completed successfully.")

    print(
        f"Execution time: "
        f"{execution_seconds:.2f} seconds"
    )

    print(
        f"Total jobs: "
        f"{performance['jobs']['total']}"
    )

    print(
        f"Successful jobs: "
        f"{performance['jobs']['succeeded']}"
    )

    print(
        f"Failed jobs: "
        f"{performance['jobs']['failed']}"
    )

    print(
        f"Cancelled jobs: "
        f"{performance['jobs']['cancelled']}"
    )

    print(
        f"Total cost: "
        f"${performance['cost']['total_cost']:.6f}"
    )

    print(
        f"GPU utilization: "
        f"{performance['gpu_utilization']['utilization_percentage']}%"
    )

    print(
        f"P95 queue wait: "
        f"{performance['queue_wait']['p95_seconds']} seconds"
    )

    print(f"Report saved to: {report_path}")


if __name__ == "__main__":

    main()
