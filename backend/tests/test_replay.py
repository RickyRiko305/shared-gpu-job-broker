import pytest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Job, Node

from app.replay.trace_loader import (
    TraceJob,
    load_trace
)

from app.replay.replay_engine import (
    run_trace_replay
)


START_TIME = 1700000000


@pytest.fixture
def replay_db():

    engine = create_engine(
        "sqlite:///:memory:"
    )

    Base.metadata.create_all(bind=engine)

    SessionFactory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False
    )

    with SessionFactory() as db:

        yield db

    engine.dispose()


def test_trace_loader_rejects_invalid_gpu(tmp_path):

    file_path = tmp_path / "trace.csv"

    file_path.write_text(
        "submitted_at,team,gpus,estimated_minutes,"
        "actual_minutes,priority,outcome\n"
        "2025-03-03T09:00:00Z,vision,4,20,15,normal,succeeded\n"
        "2025-03-03T09:01:00Z,nlp,3,10,12,normal,succeeded\n",
        encoding="utf-8"
    )

    result = load_trace(file_path)

    assert result.total_records == 2
    assert len(result.jobs) == 1
    assert len(result.rejected_records) == 1

    assert (
        "Unsupported GPU request"
        in result.rejected_records[0].reason
    )

def test_trace_loader_sorts_records(tmp_path):

    file_path = tmp_path / "trace.csv"

    file_path.write_text(
        "submitted_at,team,gpus,estimated_minutes,"
        "actual_minutes,priority,outcome\n"
        "2025-03-03T10:00:00Z,vision,4,20,15,normal,succeeded\n"
        "2025-03-03T09:00:00Z,nlp,1,10,12,normal,succeeded\n",
        encoding="utf-8"
    )

    result = load_trace(file_path)

    assert len(result.jobs) == 2

    assert result.jobs[0].team == "nlp"
    assert result.jobs[1].team == "vision"

    assert (
        result.jobs[0].submitted_at
        < result.jobs[1].submitted_at
    )

def test_trace_loader_preserves_duplicates(tmp_path):

    file_path = tmp_path / "trace.csv"

    record = (
        "2025-03-03T09:00:00Z,"
        "vision,4,20,15,normal,succeeded\n"
    )

    file_path.write_text(
        "submitted_at,team,gpus,estimated_minutes,"
        "actual_minutes,priority,outcome\n"
        + record
        + record,
        encoding="utf-8"
    )

    result = load_trace(file_path)

    assert len(result.jobs) == 2

    assert (
        result.jobs[0].idempotency_key
        != result.jobs[1].idempotency_key
    )



def test_trace_loader_missing_columns(tmp_path):

    file_path = tmp_path / "trace.csv"

    file_path.write_text(
        "team,gpus\nvision,4\n",
        encoding="utf-8"
    )

    with pytest.raises(
        ValueError,
        match="Missing CSV columns"
    ):

        load_trace(file_path)


@pytest.mark.parametrize(
    "outcome",
    [
        "succeeded",
        "failed",
        "cancelled"
    ]
)
def test_replay_uses_actual_duration(
    replay_db,
    outcome
):

    trace_jobs = [
        TraceJob(
            row_number=2,
            submitted_at=START_TIME,
            team="vision",
            gpus=1,
            estimated_minutes=30,
            actual_minutes=5,
            priority="normal",
            outcome=outcome
        )
    ]

    report = run_trace_replay(
        replay_db,
        trace_jobs
    )

    job = replay_db.scalar(
        select(Job)
    )

    assert job.estimated_minutes == 30
    assert job.actual_minutes == 5

    assert job.status == outcome

    assert (
        job.completed_at - job.started_at
        == 300
    )

    assert (
        report["performance"]["jobs"][outcome]
        == 1
    )



def test_replay_drains_all_jobs_and_nodes(
    replay_db
):

    trace_jobs = [
        TraceJob(
            row_number=2,
            submitted_at=START_TIME,
            team="vision",
            gpus=4,
            estimated_minutes=20,
            actual_minutes=15,
            priority="normal",
            outcome="succeeded"
        ),
        TraceJob(
            row_number=3,
            submitted_at=START_TIME + 300,
            team="nlp",
            gpus=2,
            estimated_minutes=10,
            actual_minutes=12,
            priority="high",
            outcome="failed"
        ),
        TraceJob(
            row_number=4,
            submitted_at=START_TIME + 600,
            team="vision",
            gpus=1,
            estimated_minutes=5,
            actual_minutes=5,
            priority="low",
            outcome="cancelled"
        )
    ]

    report = run_trace_replay(
        replay_db,
        trace_jobs
    )

    performance = report["performance"]

    assert performance["jobs"]["total"] == 3

    assert performance["jobs"]["succeeded"] == 1
    assert performance["jobs"]["failed"] == 1
    assert performance["jobs"]["cancelled"] == 1

    assert performance["jobs"]["queued"] == 0
    assert performance["jobs"]["running"] == 0

    assert performance["nodes"]["alive"] == 0

    assert performance["cost"]["total_cost"] > 0

    jobs = replay_db.scalars(
        select(Job)
    ).all()

    nodes = replay_db.scalars(
        select(Node)
    ).all()

    node_mapping = {
        node.id: node
        for node in nodes
    }

    for job in jobs:

        node = node_mapping[job.node_id]

        assert job.team == node.team

    assert (
        report["replay"]["start_time"]
        == START_TIME
    )

    assert (
        report["replay"]["last_submission_time"]
        == START_TIME + 600
    )

    assert (
        report["replay"]["drain_duration_seconds"]
        > 0
    )

def test_replay_rejects_empty_workload(replay_db):

    with pytest.raises(
        ValueError,
        match="No valid jobs"
    ):

        run_trace_replay(
            replay_db,
            []
        )