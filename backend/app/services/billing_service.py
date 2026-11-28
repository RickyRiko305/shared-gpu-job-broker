
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Node
from app.core.clock import get_current_time
from app.provider.fake_provider import NODE_TYPES


MINIMUM_BILLING_SECONDS = 10 * 60
SECONDS_PER_HOUR = 3600


def calculate_node_lifetime(
    node: Node,
    current_time: int
) -> int:

    if node.terminated_at is not None:
        end_time = node.terminated_at

    elif node.status == "failed":
        end_time = node.provider_failure_at

        if end_time is None:
            raise ValueError(
                f"Failed node {node.id} has no failure timestamp"
            )

    else:
        end_time = current_time

    return max(0, end_time - node.launched_at)


def calculate_billable_seconds(
    node: Node,
    current_time: int
) -> int:

    lifetime_seconds = calculate_node_lifetime(
        node,
        current_time
    )

    return max(
        MINIMUM_BILLING_SECONDS,
        lifetime_seconds
    )


def calculate_node_cost(
    node: Node,
    current_time: int
) -> Decimal:

    billable_seconds = calculate_billable_seconds(
        node,
        current_time
    )

    hourly_rate = Decimal(
        str(NODE_TYPES[node.node_type]["price_per_hour"])
    )

    return (
        Decimal(billable_seconds)
        * hourly_rate
        / Decimal(SECONDS_PER_HOUR)
    )


def get_cost_summary(db: Session) -> dict:

    current_time = get_current_time(db)

    nodes = db.scalars(
        select(Node).order_by(Node.id)
    ).all()

    total_cost = Decimal("0")

    team_costs = defaultdict(
        lambda: Decimal("0")
    )

    node_costs = []

    for node in nodes:

        lifetime_seconds = calculate_node_lifetime(
            node,
            current_time
        )

        billable_seconds = calculate_billable_seconds(
            node,
            current_time
        )

        cost = calculate_node_cost(
            node,
            current_time
        )

        total_cost += cost
        team_costs[node.team] += cost

        node_costs.append({
            "node_id": node.id,
            "provider_node_id": node.provider_node_id,
            "node_type": node.node_type,
            "team": node.team,
            "status": node.status,
            "lifetime_seconds": lifetime_seconds,
            "billable_seconds": billable_seconds,
            "price_per_hour": NODE_TYPES[
                node.node_type
            ]["price_per_hour"],
            "cost": float(round(cost, 6))
        })

    return {
        "current_time": current_time,
        "currency": "USD",
        "total_cost": float(round(total_cost, 6)),
        "total_nodes": len(nodes),
        "team_costs": {
            team: float(round(cost, 6))
            for team, cost in sorted(team_costs.items())
        },
        "node_costs": node_costs
    }
