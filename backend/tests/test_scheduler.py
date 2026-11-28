import pytest

from app.models import Job

from app.services.scheduler import (
    rotate_teams,
    get_priority_score,
    AGING_INTERVAL_SECONDS
)


@pytest.mark.parametrize(
    "teams, last_team, expected",
    [
        (
            ["Vision"],
            "Vision",
            ["Vision"]
        ),
        (
            ["NLP", "Vision"],
            "NLP",
            ["Vision", "NLP"]
        ),
        (
            ["Forecast", "NLP", "Vision"],
            "NLP",
            ["Vision", "Forecast", "NLP"]
        ),
        (
            ["Forecast", "NLP", "Vision"],
            "Vision",
            ["Forecast", "NLP", "Vision"]
        ),
        (
            ["NLP", "Vision"],
            None,
            ["NLP", "Vision"]
        ),
        (
            ["NLP", "Vision"],
            "Speech",
            ["NLP", "Vision"]
        ),
        (
            [],
            "Vision",
            []
        )
    ]
)
def test_round_robin_rotation(
    teams,
    last_team,
    expected
):
    assert rotate_teams(teams, last_team) == expected

###########################

@pytest.mark.parametrize(
    "priority, waiting_minutes, expected_score",
    [
        ("high", 0, 0),
        ("normal", 0, 1),
        ("low", 0, 2),

        ("low", 14, 2),
        ("low", 15, 1),
        ("low", 29, 1),
        ("low", 30, 0),

        ("normal", 15, 0),

        ("high", 60, 0),
        ("low", 60, 0)
    ]
)
def test_priority_aging(
    priority,
    waiting_minutes,
    expected_score
):

    submitted_at = 1700000000

    job = Job(
        priority=priority,
        submitted_at=submitted_at
    )

    current_time = (
        submitted_at + waiting_minutes * 60
    )

    score = get_priority_score(
        job,
        current_time
    )

    assert score == expected_score