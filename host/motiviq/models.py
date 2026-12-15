"""Shared data model. Sensor readings are plain dicts keyed by the field names in spec/thresholds.json;
None means the reading is missing (the engine treats unknown as unknown, never as healthy)."""
from dataclasses import dataclass, field, asdict
from enum import IntEnum
from typing import Optional


class Severity(IntEnum):
    NORMAL = 0
    INFORMATIONAL = 1
    WARNING = 2
    CRITICAL = 3


SEVERITY_NAMES = {s.value: s.name.lower() for s in Severity}

ACTIONS = ("NONE", "SCHEDULE", "DRIVE_TO_GARAGE", "STOP_SAFELY")


def action_for(sev: int) -> str:
    """The only place the severity -> permitted-action mapping lives on the host (mirrors dw_action_for in C)."""
    return ACTIONS[max(0, min(int(sev), 3))]


@dataclass
class Alert:
    code: str
    sev: int


@dataclass
class Snapshot:
    """What every layer above the data source consumes. Same shape for simulated and QNX sources."""
    mode: str                                  # "simulated" or "qnx"
    sensors: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)     # list of {"code", "sev"}
    overall_sev: int = 0
    action: str = "NONE"
    rt: Optional[dict] = None                  # real-time metrics: only the QNX source has these
    seq: int = 0
    uptime_ms: int = 0
    error: Optional[str] = None                # set when the source is unreachable: consumers must fail closed

    def to_dict(self):
        return asdict(self)
