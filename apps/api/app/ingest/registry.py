"""Connector registry; source execution still requires its explicit status gate."""

from __future__ import annotations

from collections.abc import Callable

from app.ingest.contracts import ListingConnector
from app.ingest.sheypoor_connector import SheypoorConnector

ConnectorFactory = Callable[[], ListingConnector]

# Registration does not enable a source. Sheypoor remains PLANNED until the
# owner-approved live validation and operational acceptance are complete.
CONNECTORS: dict[str, ConnectorFactory] = {"sheypoor": SheypoorConnector}
