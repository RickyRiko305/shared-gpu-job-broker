
import hashlib
from dataclasses import dataclass


NODE_TYPES = {
    "gpu-s": {
        "gpus": 1,
        "price_per_hour": 1.00
    },
    "gpu-m": {
        "gpus": 4,
        "price_per_hour": 4.50
    },
    "gpu-l": {
        "gpus": 8,
        "price_per_hour": 8.50
    }
}


class CapacityUnavailable(Exception):
    pass


@dataclass
class LaunchResult:
    provider_node_id: str
    ready_at: int | None
    failure_at: int | None


class FakeCloudProvider:

    def __init__(self, seed: int = 42):
        self.seed = seed

    def _random_value(self, attempt: int, category: str) -> float:
        value = f"{self.seed}:{attempt}:{category}"

        digest = hashlib.sha256(
            value.encode()
        ).hexdigest()

        return int(digest[:16], 16) / (16 ** 16)

    def launch_node(
        self,
        node_type: str,
        current_time: int,
        attempt: int
    ) -> LaunchResult:

        if node_type not in NODE_TYPES:
            raise ValueError("Unsupported node type")

        # Simulate bursts of capacity shortages.
        burst_position = attempt % 17

        if burst_position in (8, 9, 10):
            raise CapacityUnavailable(
                "Provider capacity temporarily unavailable"
            )

        # Approximately 3% of launches never become ready.
        never_ready = (
            self._random_value(attempt, "failure") < 0.03
        )

        provider_node_id = f"fake-node-{attempt:05d}"

        if never_ready:
            return LaunchResult(
                provider_node_id=provider_node_id,
                ready_at=None,
                failure_at=current_time + 15 * 60
            )

        # Startup time between 4 and 8 minutes.
        startup_seconds = (
            4 * 60
            + int(
                self._random_value(attempt, "startup")
                * (4 * 60)
            )
        )

        return LaunchResult(
            provider_node_id=provider_node_id,
            ready_at=current_time + startup_seconds,
            failure_at=None
        )

    def terminate_node(self, provider_node_id: str) -> bool:
        # The actual node state is persisted by the broker.
        # This fake provider acknowledges the termination.
        return True
