
import csv
import math

from pathlib import Path
from dataclasses import dataclass
from datetime import datetime, timezone


REQUIRED_COLUMNS = {
    "submitted_at",
    "team",
    "gpus",
    "estimated_minutes",
    "actual_minutes",
    "priority",
    "outcome"
}

VALID_GPUS = {1, 2, 4, 8}

VALID_PRIORITIES = {
    "low",
    "normal",
    "high"
}

VALID_OUTCOMES = {
    "succeeded",
    "failed",
    "cancelled"
}


@dataclass
class TraceJob:

    row_number: int
    submitted_at: int
    team: str
    gpus: int
    estimated_minutes: float
    actual_minutes: float
    priority: str
    outcome: str

    @property
    def idempotency_key(self) -> str:

        return f"trace-job-{self.row_number}"


@dataclass
class RejectedRecord:

    row_number: int
    reason: str
    data: dict


@dataclass
class TraceLoadResult:

    jobs: list[TraceJob]
    rejected_records: list[RejectedRecord]
    total_records: int


def parse_timestamp(value: str) -> int:

    value = value.strip()

    parsed_datetime = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    # Assume UTC when timezone is not specified.
    if parsed_datetime.tzinfo is None:

        parsed_datetime = parsed_datetime.replace(
            tzinfo=timezone.utc
        )

    return int(parsed_datetime.timestamp())


def parse_trace_row(
    row: dict,
    row_number: int
) -> TraceJob:

    submitted_at = parse_timestamp(
        row["submitted_at"]
    )

    team = row["team"].strip()

    gpus = int(row["gpus"])

    estimated_minutes = float(
        row["estimated_minutes"]
    )

    actual_minutes = float(
        row["actual_minutes"]
    )

    priority = row["priority"].strip().lower()

    outcome = row["outcome"].strip().lower()

    if not team or len(team) > 100:
        raise ValueError("Invalid team name")

    if gpus not in VALID_GPUS:
        raise ValueError(
            f"Unsupported GPU request: {gpus}"
        )

    if (
        not math.isfinite(estimated_minutes)
        or estimated_minutes <= 0
    ):
        raise ValueError(
            "Estimated duration must be positive and finite"
        )

    if (
        not math.isfinite(actual_minutes)
        or actual_minutes <= 0
    ):
        raise ValueError(
            "Actual duration must be positive and finite"
        )

    if priority not in VALID_PRIORITIES:
        raise ValueError(
            f"Invalid priority: {priority}"
        )

    if outcome not in VALID_OUTCOMES:
        raise ValueError(
            f"Invalid outcome: {outcome}"
        )

    return TraceJob(
        row_number=row_number,
        submitted_at=submitted_at,
        team=team,
        gpus=gpus,
        estimated_minutes=estimated_minutes,
        actual_minutes=actual_minutes,
        priority=priority,
        outcome=outcome
    )


def load_trace(
    file_path: str | Path
) -> TraceLoadResult:

    jobs = []
    rejected_records = []
    total_records = 0

    with open(
        file_path,
        mode="r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        missing_columns = (
            REQUIRED_COLUMNS
            - set(reader.fieldnames or [])
        )

        if missing_columns:
            raise ValueError(
                f"Missing CSV columns: "
                f"{sorted(missing_columns)}"
            )

        for row_number, row in enumerate(
            reader,
            start=2
        ):

            total_records += 1

            try:

                job = parse_trace_row(
                    row,
                    row_number
                )

                jobs.append(job)

            except (
                ValueError,
                TypeError,
                KeyError,
                AttributeError,
                OverflowError
            ) as exc:

                rejected_records.append(
                    RejectedRecord(
                        row_number=row_number,
                        reason=str(exc),
                        data=row
                    )
                )

    # Preserve original order for identical timestamps.
    jobs.sort(
        key=lambda job: (
            job.submitted_at,
            job.row_number
        )
    )

    return TraceLoadResult(
        jobs=jobs,
        rejected_records=rejected_records,
        total_records=total_records
    )
