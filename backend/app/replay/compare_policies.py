
import argparse
import json

from pathlib import Path


METRICS = [
    ("Total cost (USD)",
     "cost.total_cost", "lower"),

    ("Cost per successful job (USD)",
     "cost.cost_per_successful_job", "lower"),

    ("GPU utilization (%)",
     "gpu_utilization.utilization_percentage", "higher"),

    ("Unused GPU seconds",
     "gpu_utilization.unused_gpu_seconds", "lower"),

    ("Average queue wait (seconds)",
     "queue_wait.average_seconds", "lower"),

    ("Median queue wait (seconds)",
     "queue_wait.p50_seconds", "lower"),

    ("P95 queue wait (seconds)",
     "queue_wait.p95_seconds", "lower"),

    ("Maximum queue wait (seconds)",
     "queue_wait.max_seconds", "lower"),

    ("Average turnaround (seconds)",
     "turnaround.average_seconds", "lower"),

    ("P95 turnaround (seconds)",
     "turnaround.p95_seconds", "lower"),

    ("Completed jobs per hour",
     "throughput.completed_jobs_per_hour", "higher"),

    ("Total nodes provisioned",
     "nodes.total", "neutral"),

    ("Failed nodes",
     "nodes.failed", "lower")
]


TEAM_METRICS = [
    ("Average queue wait (seconds)",
     "queue_wait.average_seconds", "lower"),

    ("P95 queue wait (seconds)",
     "queue_wait.p95_seconds", "lower"),

    ("Maximum queue wait (seconds)",
     "queue_wait.max_seconds", "lower"),

    ("GPU utilization (%)",
     "gpu_utilization.utilization_percentage", "higher"),

    ("Total cost (USD)",
     "total_cost", "lower"),

    ("Cost per successful job (USD)",
     "cost_per_successful_job", "lower")
]



def load_report(file_path: str | Path) -> dict:

    with open(file_path, encoding="utf-8") as file:

        return json.load(file)


def get_nested_value(data: dict, path: str):

    value = data

    for key in path.split("."):

        value = value[key]

    return value


def calculate_improvement(
    candidate: float,
    baseline: float,
    direction: str
) -> float | None:

    if baseline == 0 or direction == "neutral":

        return None

    if direction == "lower":

        improvement = (
            (baseline - candidate)
            / abs(baseline)
        ) * 100

    elif direction == "higher":

        improvement = (
            (candidate - baseline)
            / abs(baseline)
        ) * 100

    else:

        raise ValueError(
            f"Invalid metric direction: {direction}"
        )

    return round(improvement, 4)


def get_better_policy(
    round_robin: float,
    fifo: float,
    direction: str
) -> str:

    if direction == "neutral":

        return "not_applicable"

    if round_robin == fifo:

        return "equal"

    if direction == "lower":

        return (
            "round_robin"
            if round_robin < fifo
            else "fifo"
        )

    if direction == "higher":

        return (
            "round_robin"
            if round_robin > fifo
            else "fifo"
        )

    raise ValueError(
        f"Invalid metric direction: {direction}"
    )


def compare_metric(
    name: str,
    round_robin: float,
    fifo: float,
    direction: str
) -> dict:

    return {
        "metric": name,
        "round_robin": round_robin,
        "fifo": fifo,
        "difference": round(round_robin - fifo, 6),
        "direction": direction,
        "improvement_percentage": calculate_improvement(
            round_robin,
            fifo,
            direction
        ),
        "better_policy": get_better_policy(
            round_robin,
            fifo,
            direction
        )
    }



def validate_reports(
    round_robin_report: dict,
    fifo_report: dict
) -> None:

    if (
        round_robin_report["scheduling_policy"]
        != "round_robin"
    ):

        raise ValueError(
            "Expected round_robin report"
        )

    if fifo_report["scheduling_policy"] != "fifo":

        raise ValueError(
            "Expected fifo report"
        )

    matching_fields = [
        "input.total_records",
        "input.valid_records",
        "input.rejected_records",
        "replay.submitted_jobs",
        "replay.start_time",
        "replay.last_submission_time",
        "performance.jobs.total",
        "performance.jobs.succeeded",
        "performance.jobs.failed",
        "performance.jobs.cancelled",
        "performance.jobs.terminal",
        "performance.gpu_utilization.used_gpu_seconds",
        "performance.cost.currency"
    ]

    for field in matching_fields:

        rr_value = get_nested_value(
            round_robin_report,
            field
        )

        fifo_value = get_nested_value(
            fifo_report,
            field
        )

        if rr_value != fifo_value:

            raise ValueError(
                f"Workload mismatch: {field}. "
                f"Round Robin={rr_value}, "
                f"FIFO={fifo_value}"
            )

    for report in [
        round_robin_report,
        fifo_report
    ]:

        performance = report["performance"]

        if (
            performance["jobs"]["queued"] != 0
            or performance["jobs"]["running"] != 0
            or performance["nodes"]["alive"] != 0
        ):

            raise ValueError(
                "Replay workload has not been fully drained"
            )

    rr_teams = round_robin_report[
        "performance"
    ]["teams"]

    fifo_teams = fifo_report[
        "performance"
    ]["teams"]

    if set(rr_teams) != set(fifo_teams):

        raise ValueError(
            "Team workload mismatch"
        )

    for team in rr_teams:

        for field in [
            "jobs.total",
            "jobs.succeeded",
            "jobs.failed",
            "jobs.cancelled",
            "gpu_utilization.used_gpu_seconds"
        ]:

            if get_nested_value(
                rr_teams[team], field
            ) != get_nested_value(
                fifo_teams[team], field
            ):

                raise ValueError(
                    f"Team workload mismatch: "
                    f"{team}, {field}"
                )



def generate_comparison(
    round_robin_report: dict,
    fifo_report: dict
) -> dict:

    validate_reports(
        round_robin_report,
        fifo_report
    )

    rr = round_robin_report["performance"]

    fifo = fifo_report["performance"]

    overall_metrics = []

    for name, path, direction in METRICS:

        overall_metrics.append(
            compare_metric(
                name=name,
                round_robin=get_nested_value(rr, path),
                fifo=get_nested_value(fifo, path),
                direction=direction
            )
        )

    team_comparison = {}

    for team in sorted(rr["teams"]):

        rr_team = rr["teams"][team]

        fifo_team = fifo["teams"][team]

        team_comparison[team] = {
            "total_jobs": rr_team["jobs"]["total"],
            "metrics": []
        }

        for name, path, direction in TEAM_METRICS:

            team_comparison[team]["metrics"].append(
                compare_metric(
                    name=name,
                    round_robin=get_nested_value(
                        rr_team, path
                    ),
                    fifo=get_nested_value(
                        fifo_team, path
                    ),
                    direction=direction
                )
            )

    rr_cost = rr["cost"]["total_cost"]

    fifo_cost = fifo["cost"]["total_cost"]

    rr_execution = round_robin_report[
        "execution_seconds"
    ]

    fifo_execution = fifo_report[
        "execution_seconds"
    ]

    return {
        "workload": {
            "total_records": round_robin_report[
                "input"
            ]["total_records"],

            "valid_jobs": rr["jobs"]["total"],

            "rejected_records": round_robin_report[
                "input"
            ]["rejected_records"],

            "used_gpu_hours": round(
                rr["gpu_utilization"][
                    "used_gpu_seconds"
                ] / 3600,
                4
            )
        },

        "summary": {
            "cost_savings_usd": round(
                fifo_cost - rr_cost,
                6
            ),

            "cost_savings_percentage": calculate_improvement(
                rr_cost,
                fifo_cost,
                "lower"
            ),

            "gpu_utilization_difference_pp": round(
                rr["gpu_utilization"][
                    "utilization_percentage"
                ]
                - fifo["gpu_utilization"][
                    "utilization_percentage"
                ],
                4
            ),

            "average_wait_improvement_percentage":
                calculate_improvement(
                    rr["queue_wait"]["average_seconds"],
                    fifo["queue_wait"]["average_seconds"],
                    "lower"
                ),

            "p95_wait_improvement_percentage":
                calculate_improvement(
                    rr["queue_wait"]["p95_seconds"],
                    fifo["queue_wait"]["p95_seconds"],
                    "lower"
                )
        },

        "overall_metrics": overall_metrics,

        "teams": team_comparison,

        "replay_execution": {
            "round_robin_seconds": rr_execution,

            "fifo_seconds": fifo_execution,

            "fifo_to_round_robin_runtime_ratio": (
                round(fifo_execution / rr_execution, 4)
                if rr_execution > 0
                else None
            )
        }
    }



def format_number(value) -> str:

    if value is None:

        return "N/A"

    return f"{value:,.2f}"


def generate_metrics_table(metrics: list[dict]) -> list[str]:

    lines = [
        "| Metric | Round Robin | FIFO | RR Improvement (%) | Better Policy |",
        "|---|---:|---:|---:|---|"
    ]

    for metric in metrics:

        lines.append(
            f"| {metric['metric']} "
            f"| {format_number(metric['round_robin'])} "
            f"| {format_number(metric['fifo'])} "
            f"| {format_number(metric['improvement_percentage'])} "
            f"| {metric['better_policy']} |"
        )

    return lines


def generate_markdown(comparison: dict) -> str:

    workload = comparison["workload"]

    summary = comparison["summary"]

    lines = [
        "# GPU Job Broker - Scheduling Policy Comparison",
        "",
        "## Workload Summary",
        "",
        f"- Total records: {workload['total_records']}",
        f"- Valid jobs: {workload['valid_jobs']}",
        f"- Rejected records: {workload['rejected_records']}",
        f"- Used GPU-hours: {workload['used_gpu_hours']}",
        "",
        "## Key Findings",
        "",
        f"- Round Robin cost savings: "
        f"${summary['cost_savings_usd']:.2f}",

        f"- Cost savings percentage: "
        f"{format_number(summary['cost_savings_percentage'])}%",

        f"- GPU utilization difference: "
        f"{summary['gpu_utilization_difference_pp']:.2f} "
        "percentage points",

        f"- Average queue wait improvement: "
        f"{format_number(summary['average_wait_improvement_percentage'])}%",

        f"- P95 queue wait improvement: "
        f"{format_number(summary['p95_wait_improvement_percentage'])}%",

        "",
        "## Overall Performance",
        ""
    ]

    lines.extend(
        generate_metrics_table(
            comparison["overall_metrics"]
        )
    )

    lines.extend([
        "",
        "## Team-Level Performance",
        ""
    ])

    for team, data in comparison["teams"].items():

        lines.extend([
            f"### {team}",
            "",
            f"Total jobs: {data['total_jobs']}",
            ""
        ])

        lines.extend(
            generate_metrics_table(
                data["metrics"]
            )
        )

        lines.append("")

    execution = comparison["replay_execution"]

    lines.extend([
        "## Replay Execution Time",
        "",
        f"- Round Robin: "
        f"{execution['round_robin_seconds']:.3f} seconds",

        f"- FIFO: "
        f"{execution['fifo_seconds']:.3f} seconds",

        f"- FIFO / Round Robin runtime ratio: "
        f"{format_number(execution['fifo_to_round_robin_runtime_ratio'])}",

        "",
        "## Interpretation Notes",
        "",
        "- Positive improvement values favor Round Robin.",
        "- Negative improvement values favor FIFO.",
        "- Job outcomes are predetermined by the trace.",
        "- Runtime differences are implementation-dependent.",
        "- Results represent one workload and provider configuration.",
        "- Aggregate workload validation does not prove identical input records.",
        "- A lower node count does not necessarily imply lower cost."
    ])

    return "\n".join(lines)



def main():

    parser = argparse.ArgumentParser(
        description="Compare GPU scheduling policies"
    )

    parser.add_argument(
        "--round-robin",
        type=Path,
        required=True
    )

    parser.add_argument(
        "--fifo",
        type=Path,
        required=True
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True
    )

    args = parser.parse_args()

    rr_report = load_report(args.round_robin)

    fifo_report = load_report(args.fifo)

    comparison = generate_comparison(
        rr_report,
        fifo_report
    )

    args.output.mkdir(
        parents=True,
        exist_ok=True
    )

    json_path = (
        args.output / "comparison_report.json"
    )

    markdown_path = (
        args.output / "comparison_report.md"
    )

    json_path.write_text(
        json.dumps(comparison, indent=4),
        encoding="utf-8"
    )

    markdown_path.write_text(
        generate_markdown(comparison),
        encoding="utf-8"
    )

    print("\nPolicy comparison completed.")

    print("\nKey findings:")

    summary = comparison["summary"]

    for key, value in summary.items():

        print(f"{key}: {value}")

    print(f"\nJSON report: {json_path}")

    print(f"Markdown report: {markdown_path}")


if __name__ == "__main__":

    main()
