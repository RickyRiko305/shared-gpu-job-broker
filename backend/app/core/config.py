from enum import Enum
from dataclasses import dataclass


class SchedulingPolicy(str, Enum):

    ROUND_ROBIN = "round_robin"
    FIFO = "fifo"


@dataclass
class SchedulerConfig:

    scheduling_policy: SchedulingPolicy = (
        SchedulingPolicy.ROUND_ROBIN
    )


scheduler_config = SchedulerConfig()