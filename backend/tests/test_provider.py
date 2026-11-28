
import pytest

from app.provider.fake_provider import (
    FakeCloudProvider,
    CapacityUnavailable,
    NODE_TYPES
)


@pytest.mark.parametrize(
    "node_type, expected_gpus, expected_price",
    [
        ("gpu-s", 1, 1.00),
        ("gpu-m", 4, 4.50),
        ("gpu-l", 8, 8.50)
    ]
)
def test_node_type_configuration(
    node_type,
    expected_gpus,
    expected_price
):
    config = NODE_TYPES[node_type]

    assert config["gpus"] == expected_gpus
    assert config["price_per_hour"] == expected_price


def test_successful_node_launch():

    provider = FakeCloudProvider(seed=42)

    current_time = 1700000000

    result = provider.launch_node(
        node_type="gpu-s",
        current_time=current_time,
        attempt=1
    )

    assert result.provider_node_id == "fake-node-00001"
    assert result.ready_at is not None
    assert result.failure_at is None

    startup_seconds = result.ready_at - current_time

    assert 240 <= startup_seconds <= 480


@pytest.mark.parametrize("attempt", [8, 9, 10])
def test_provider_capacity_unavailable(attempt):

    provider = FakeCloudProvider(seed=42)

    with pytest.raises(CapacityUnavailable):

        provider.launch_node(
            node_type="gpu-s",
            current_time=1700000000,
            attempt=attempt
        )


def test_provider_recovers_after_capacity_burst():

    provider = FakeCloudProvider(seed=42)

    result = provider.launch_node(
        node_type="gpu-s",
        current_time=1700000000,
        attempt=11
    )

    assert result.provider_node_id == "fake-node-00011"


def test_provider_startup_failure(monkeypatch):

    provider = FakeCloudProvider(seed=42)

    # Force the random failure condition.
    monkeypatch.setattr(
        provider,
        "_random_value",
        lambda attempt, category: 0.01
    )

    current_time = 1700000000

    result = provider.launch_node(
        node_type="gpu-m",
        current_time=current_time,
        attempt=1
    )

    assert result.ready_at is None

    assert result.failure_at == (
        current_time + 15 * 60
    )


def test_provider_is_deterministic():

    provider1 = FakeCloudProvider(seed=42)
    provider2 = FakeCloudProvider(seed=42)

    result1 = provider1.launch_node(
        node_type="gpu-m",
        current_time=1700000000,
        attempt=1
    )

    result2 = provider2.launch_node(
        node_type="gpu-m",
        current_time=1700000000,
        attempt=1
    )

    assert result1 == result2


def test_unsupported_node_type():

    provider = FakeCloudProvider(seed=42)

    with pytest.raises(ValueError):

        provider.launch_node(
            node_type="gpu-invalid",
            current_time=1700000000,
            attempt=1
        )


def test_node_termination():

    provider = FakeCloudProvider(seed=42)

    assert provider.terminate_node(
        "fake-node-00001"
    ) is True
