
import pytest

from app.core.config import SchedulingPolicy

from app.replay.compare_policies import (
    calculate_improvement,
    get_better_policy,
    compare_metric,
    get_nested_value
)


@pytest.mark.parametrize(
    "candidate, baseline, direction, expected",
    [
        (80, 100, "lower", 20),
        (120, 100, "lower", -20),
        (90, 100, "higher", -10),
        (110, 100, "higher", 10),
        (100, 100, "lower", 0),
        (100, 0, "lower", None),
        (100, 120, "neutral", None)
    ]
)
def test_calculate_improvement(
    candidate,
    baseline,
    direction,
    expected
):

    result = calculate_improvement(
        candidate,
        baseline,
        direction
    )

    assert result == expected


@pytest.mark.parametrize(
    "rr, fifo, direction, expected",
    [
        (80, 100, "lower", "round_robin"),
        (120, 100, "lower", "fifo"),
        (90, 80, "higher", "round_robin"),
        (70, 80, "higher", "fifo"),
        (100, 100, "lower", "equal"),
        (200, 194, "neutral", "not_applicable")
    ]
)
def test_get_better_policy(
    rr,
    fifo,
    direction,
    expected
):

    assert get_better_policy(
        rr,
        fifo,
        direction
    ) == expected

def test_compare_metric():

    result = compare_metric(
        name="Total cost",
        round_robin=80,
        fifo=100,
        direction="lower"
    )

    assert result["difference"] == -20

    assert result["improvement_percentage"] == 20

    assert result["better_policy"] == "round_robin"


def test_get_nested_value():

    data = {
        "performance": {
            "cost": {
                "total_cost": 100
            }
        }
    }

    assert get_nested_value(
        data,
        "performance.cost.total_cost"
    ) == 100


def test_get_nested_value_missing_field():

    with pytest.raises(KeyError):

        get_nested_value(
            {},
            "performance.cost"
        )