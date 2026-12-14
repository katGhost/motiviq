from abc import ABC, abstractmethod

from ..models import Snapshot


class VehicleSource(ABC):
    """Seam between vehicle data and everything else. Implementations:
       SimulatedSource  - Python simulator + Python engine (portable, labelled SIMULATED)
       QnxGatewaySource - reads verdicts produced by the C engine running on the QNX target
    """
    mode = "unknown"

    @abstractmethod
    def snapshot(self) -> Snapshot: ...

    @abstractmethod
    def events(self, since: int = 0) -> list: ...

    @abstractmethod
    def inject(self, scenario: str) -> bool: ...

    def set_load(self, on: bool, **kw) -> bool:
        return False                      # only meaningful on the QNX target

    def close(self):
        pass
