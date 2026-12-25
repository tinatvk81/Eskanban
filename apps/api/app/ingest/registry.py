"""Connector registry; source execution still requires its explicit status gate."""

from __future__ import annotations

from collections.abc import Callable

from app.ingest.contracts import ListingConnector
from app.ingest.divar_connector import DivarConnector
from app.ingest.kilid_connector import KilidConnector
from app.ingest.sheypoor_connector import SheypoorConnector
from app.ingest.sesooot_connector import SesootConnector
from app.ingest.nabsh2_connector import Nabsh2Connector

ConnectorFactory = Callable[[], ListingConnector]

# Registration only makes a connector available to the runner.
# SourceStatus and the global kill switch remain independent execution gates.
CONNECTORS: dict[str, ConnectorFactory] = {
    "divar": DivarConnector,
    "sheypoor": SheypoorConnector,
    "kilid": KilidConnector,
    "sesooot": SesootConnector,
    "nabsh2": Nabsh2Connector,
}
