from .base import VehicleSource
from .simulator import Simulator, SimulatedSource
from .qnx import QnxGatewaySource
from .qnx_ssh import QnxSshSource


def make_source(kind, qnx_url=None):
    """Pick the data source. Everything above this call is identical for both."""
    if kind == "qnx":
        return QnxGatewaySource(qnx_url)
    if kind == "qnx-ssh":                      # target has no Python: stream the C monitor's output over SSH
        import os
        return QnxSshSource(os.environ.get("DW_SSH_TARGET", "qnx-dw"), os.environ.get("DW_SSH_OPTS", ""))
    return SimulatedSource()
