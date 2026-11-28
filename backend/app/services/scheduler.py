
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job, Node, SimulationState
from app.provider.fake_provider import (
    FakeCloudProvider,
    CapacityUnavailable,
    NODE_TYPES
)
from app.core.clock import get_current_time

from app.core.duration import get_job_duration_seconds

from app.core.config import (
    SchedulingPolicy,
    scheduler_config
)


MAX_NODES = 10
PRIORITY_RANK = {
    "high": 0,
    "normal": 1,
    "low": 2
}

AGING_INTERVAL_SECONDS = 15 * 60

IDLE_TIMEOUT_SECONDS = 5 * 60  # 5 minutes

provider = FakeCloudProvider(seed=42)


def get_node_type(gpus: int) -> str:
    for node_type, config in NODE_TYPES.items():
        if config["gpus"] >= gpus:
            return node_type

    raise ValueError(f"No node supports {gpus} GPUs")


def get_node_allocated_gpus(
    db: Session,
    node_id: int
) -> int:

    jobs = db.scalars(
        select(Job).where(
            Job.node_id == node_id,
            Job.status.in_(["queued", "running"])
        )
    ).all()

    return sum(job.gpus for job in jobs)


def get_free_gpus(
    db: Session,
    node: Node
) -> int:

    allocated = get_node_allocated_gpus(
        db, node.id
    )

    return node.total_gpus - allocated


def get_alive_nodes(db: Session) -> list[Node]:
    return db.scalars(
        select(Node).where(
            Node.status.in_(["starting", "ready"])
        )
    ).all()


def get_priority_score(job: Job, now: int) -> int:

    base_rank = PRIORITY_RANK[job.priority]

    waiting_seconds = now - job.submitted_at

    promotions = waiting_seconds // AGING_INTERVAL_SECONDS

    return max(0, base_rank - promotions)


def process_node_startup(
    db: Session,
    now: int
) -> None:

    starting_nodes = db.scalars(
        select(Node).where(
            Node.status == "starting"
        )
    ).all()

    for node in starting_nodes:

        # Provider reports startup failure after 15 minutes.
        if (
            node.provider_failure_at is not None
            and node.provider_failure_at <= now
        ):
            node.status = "failed"
            node.terminated_at = node.provider_failure_at

            reserved_jobs = db.scalars(
                select(Job).where(
                    Job.node_id == node.id,
                    Job.status == "queued"
                )
            ).all()

            for job in reserved_jobs:
                job.node_id = None

            continue

        # Node has become ready.
        if node.ready_at is not None and node.ready_at <= now:

            node.status = "ready"

            reserved_jobs = db.scalars(
                select(Job).where(
                    Job.node_id == node.id,
                    Job.status == "queued"
                )
            ).all()

            for job in reserved_jobs:
                job.status = "running"
                job.started_at = now

    db.commit()


def complete_due_jobs(
    db: Session,
    now: int
) -> None:

    running_jobs = db.scalars(
        select(Job).where(
            Job.status == "running"
        )
    ).all()

    for job in running_jobs:

        duration = (
            job.actual_minutes
            if job.actual_minutes is not None
            else job.estimated_minutes
        )

        # finish_at = job.started_at + int(duration * 60)
        finish_at = (
            job.started_at
            + get_job_duration_seconds(job)
        )

        if finish_at <= now:
            job.completed_at = finish_at
            job.status = job.simulated_outcome or "succeeded"

    db.commit()



def process_idle_nodes(
    db: Session,
    now: int
) -> int:
    """
    Track idle ready nodes and terminate them after
    IDLE_TIMEOUT_SECONDS.
    """

    terminated_count = 0

    print(f"[IDLE] Processing idle nodes at {now}")

    ready_nodes = db.scalars(
        select(Node).where(
            Node.status == "ready"
        )
    ).all()

    for node in ready_nodes:

        allocated_gpus = get_node_allocated_gpus(
            db,
            node.id
        )

        print(
            f"[IDLE] Node={node.id}, "
            f"status={node.status}, "
            f"allocated_gpus={allocated_gpus}, "
            f"last_idle_at={node.last_idle_at}"
        )

        # Node is being used.
        if allocated_gpus > 0:
            node.last_idle_at = None
            continue

        # Start the idle timer.
        if node.last_idle_at is None:
            node.last_idle_at = now
            print(
                f"[IDLE] Node {node.id} became idle at {now}"
            )
            continue

        idle_seconds = now - node.last_idle_at

        print(
            f"[IDLE] Node {node.id} "
            f"idle for {idle_seconds} seconds"
        )

        # Check whether the idle timeout has expired.
        if idle_seconds >= IDLE_TIMEOUT_SECONDS:

            terminated = provider.terminate_node(
                node.provider_node_id
            )

            if terminated:
                node.status = "terminated"
                node.terminated_at = now

                terminated_count += 1

                print(
                    f"[IDLE] Node {node.id} terminated at {now}"
                )
                

    db.commit()

    return terminated_count



def get_eligible_jobs(
    db: Session,
    now: int
) -> list[Job]:

    jobs = db.scalars(
        select(Job).where(
            Job.status == "queued",
            Job.node_id.is_(None)
        )
    ).all()

    return sorted(
        jobs,
        key=lambda job: (
            get_priority_score(job, now),
            job.submitted_at,
            job.id
        )
    )


def select_existing_node(
    db: Session,
    team: str,
    required_gpus: int
) -> Node | None:
    
    print(
        f"[ALLOCATION] Searching for node: "
        f"team={team!r}, required_gpus={required_gpus}"
    )

    nodes = db.scalars(
        select(Node).where(
            Node.team == team,
            Node.status.in_(["starting", "ready"])
        )
    ).all()

    print(
        f"[ALLOCATION] Matching nodes: "
        f"{[(node.id, node.team, node.status) for node in nodes]}"
    )

    candidates = []

    for node in nodes:
        free_gpus = get_free_gpus(db, node)

        print(
            f"[ALLOCATION] Node={node.id}, "
            f"team={node.team}, "
            f"status={node.status}, "
            f"free_gpus={free_gpus}, "
            f"required_gpus={required_gpus}"
        )


        if free_gpus >= required_gpus:
            candidates.append(
                (node.status != "ready",
                 free_gpus - required_gpus,
                 node)
            )

    if not candidates:
        print("[ALLOCATION] No suitable node found")
        return None

    candidates.sort(key=lambda item: (item[0], item[1]))

    selected_node = candidates[0][2]

    print(f"[ALLOCATION] Selected node={selected_node.id}")

    return candidates[0][2]


def allocate_job(
    db: Session,
    job: Job,
    node: Node,
    now: int
) -> None:

    job.node_id = node.id

    # Reset idle timer when a job is allocated.
    node.last_idle_at = None

    if node.status == "ready":
        job.status = "running"
        job.started_at = now

    # If the node is starting, the GPU is reserved.
    # The job remains queued until the node becomes ready.

    db.commit()


def launch_node_for_job(
    db: Session,
    job: Job,
    now: int
) -> bool:

    state = db.get(SimulationState, 1)

    alive_nodes = get_alive_nodes(db)

    if len(alive_nodes) >= MAX_NODES:
        return False

    if now < state.next_provider_retry_at:
        return False

    node_type = get_node_type(job.gpus)

    # Persist the attempt counter before calling provider.
    state.provider_attempts += 1
    attempt = state.provider_attempts

    db.commit()

    try:
        result = provider.launch_node(
            node_type=node_type,
            current_time=now,
            attempt=attempt
        )

    except CapacityUnavailable:

        state.next_provider_retry_at = (
            now + state.launch_backoff_seconds
        )

        state.launch_backoff_seconds = min(
            state.launch_backoff_seconds * 2,
            300
        )

        db.commit()

        return False

    node = Node(
        provider_node_id=result.provider_node_id,
        node_type=node_type,
        total_gpus=NODE_TYPES[node_type]["gpus"],
        team=job.team,
        status="starting",
        launched_at=now,
        ready_at=result.ready_at,
        provider_failure_at=result.failure_at
    )

    db.add(node)
    db.flush()

    job.node_id = node.id

    # Reset backoff after successful provider allocation.
    state.launch_backoff_seconds = 30
    state.next_provider_retry_at = 0

    db.commit()

    return True


def rotate_teams(
    teams: list[str],
    last_team: str | None
) -> list[str]:

    if last_team in teams:
        index = teams.index(last_team)

        return teams[index + 1:] + teams[:index + 1]

    return teams

def allocate_round_robin_jobs(db: Session, now: int) -> None:

    # now = get_current_time(db)

    # # First process nodes that have become ready or failed.
    # process_node_startup(db, now)

    # # Finish jobs whose simulated duration has elapsed.
    # complete_due_jobs(db, now)

    launch_blocked = False

    while True:

        jobs = get_eligible_jobs(db, now)

        print(
            f"[SCHEDULER] Time={now}, "
            f"eligible_jobs="
            f"{[(job.id, job.status, job.node_id) for job in jobs]}"
        )

        if not jobs:
            break

        # Group jobs by team.
        team_jobs = defaultdict(list)

        for job in jobs:
            team_jobs[job.team].append(job)

        teams = sorted(team_jobs.keys())

        state = db.get(SimulationState, 1)

        last_team = state.last_scheduled_team

        # Rotate the team order to provide round-robin fairness.
        # if last_team in teams:
        #     index = teams.index(last_team)
        #     teams = teams[index + 1:] + teams[:index]

        # if last_team in teams:
        #     index = teams.index(last_team)
        #     teams = teams[index + 1:] + teams[:index + 1]

        teams = rotate_teams(teams, last_team)

        scheduled = False

        for team in teams:

            job = team_jobs[team][0]

            node = select_existing_node(
                db,
                team,
                job.gpus
            )

            if node is not None:

                allocate_job(db, job, node, now)

                state.last_scheduled_team = team
                db.commit()

                scheduled = True
                break

            if launch_blocked:
                continue

            if launch_node_for_job(db, job, now):

                state.last_scheduled_team = team
                db.commit()

                scheduled = True
                break

            # Capacity or node limit prevented this launch.
            # Other teams may still use existing nodes.
            state.last_scheduled_team = team
            db.commit()

            current_state = db.get(SimulationState, 1)

            if now < current_state.next_provider_retry_at:
                launch_blocked = True

        if not scheduled:
            break
    
    # Process idle nodes after attempting to schedule queued jobs.
    # process_idle_nodes(db, now)


def schedule_jobs(db: Session) -> None:

    now = get_current_time(db)

    # Process node startup and failures.
    process_node_startup(db, now)

    # Complete running jobs.
    complete_due_jobs(db, now)

    # Attempt to allocate queued jobs.
    allocate_queued_jobs(db, now)

    # Terminate expired idle nodes.
    terminated_count = process_idle_nodes(db, now)

    # Retry allocation if node capacity was released.
    if terminated_count > 0:
        allocate_queued_jobs(db, now)




def try_allocate_job(
    db: Session,
    job: Job,
    now: int
) -> bool:

    # First, attempt to reuse an existing node.
    node = select_existing_node(
        db,
        job.team,
        job.gpus
    )

    if node is not None:

        allocate_job(
            db,
            job,
            node,
            now
        )

        return True

    # Otherwise, attempt to provision a new node.
    return launch_node_for_job(
        db,
        job,
        now
    )




def allocate_fifo_jobs(
    db: Session,
    now: int
) -> None:

    while True:

        jobs = db.scalars(
            select(Job)
            .where(
                Job.status == "queued",
                Job.node_id.is_(None)
            )
            .order_by(
                Job.submitted_at,
                Job.id
            )
        ).all()

        if not jobs:
            break

        scheduled = False

        for job in jobs:

            if try_allocate_job(
                db,
                job,
                now
            ):

                scheduled = True

                break

        # No remaining job can be allocated.
        if not scheduled:
            break


def allocate_queued_jobs(
    db: Session,
    now: int
) -> None:

    policy = scheduler_config.scheduling_policy

    if policy == SchedulingPolicy.ROUND_ROBIN:

        allocate_round_robin_jobs(db, now)

    elif policy == SchedulingPolicy.FIFO:

        allocate_fifo_jobs(db, now)

    else:

        raise ValueError(
            f"Unsupported scheduling policy: {policy}"
        )