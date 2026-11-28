
import pytest
from decimal import Decimal

from app.models import Node

from app.services.billing_service import (
    calculate_node_lifetime,
    calculate_billable_seconds,
    calculate_node_cost
)


@pytest.mark.parametrize(
    "node_type, lifetime_seconds, expected_cost",
    [
        ("gpu-s", 0, 0.166667),
        ("gpu-s", 300, 0.166667),
        ("gpu-s", 600, 0.166667),
        ("gpu-s", 3600, 1.00),

        ("gpu-m", 300, 0.75),
        ("gpu-m", 1800, 2.25),
        ("gpu-m", 3600, 4.50),

        ("gpu-l", 600, 1.416667),
        ("gpu-l", 3600, 8.50)
    ]
)
def test_node_cost(
    node_type,
    lifetime_seconds,
    expected_cost
):

    launched_at = 1700000000

    node = Node(
        node_type=node_type,
        launched_at=launched_at,
        status="ready"
    )

    current_time = (
        launched_at + lifetime_seconds
    )

    cost = calculate_node_cost(
        node,
        current_time
    )

    assert float(cost) == pytest.approx(
        expected_cost,
        abs=0.000001
    )


def test_minimum_billing_seconds():

    node = Node(
        node_type="gpu-s",
        launched_at=1700000000,
        status="ready"
    )

    billable_seconds = calculate_billable_seconds(
        node,
        1700000300
    )

    assert billable_seconds == 600


def test_terminated_node_cost_does_not_increase():

    launched_at = 1700000000

    node = Node(
        node_type="gpu-m",
        launched_at=launched_at,
        terminated_at=launched_at + 1800,
        status="terminated"
    )

    cost_before = calculate_node_cost(
        node,
        launched_at + 1800
    )

    cost_after = calculate_node_cost(
        node,
        launched_at + 7200
    )

    assert cost_before == Decimal("2.25")
    assert cost_after == cost_before


def test_failed_node_billing():

    launched_at = 1700000000

    node = Node(
        node_type="gpu-m",
        launched_at=launched_at,
        provider_failure_at=launched_at + 900,
        terminated_at=launched_at + 900,
        status="failed"
    )

    current_time = launched_at + 3600

    lifetime = calculate_node_lifetime(
        node,
        current_time
    )

    cost = calculate_node_cost(
        node,
        current_time
    )

    assert lifetime == 900
    assert cost == Decimal("1.125")
