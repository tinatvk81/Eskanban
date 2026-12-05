"""Tests for the optional ingestion polling worker."""

import dataclasses

from app.domain import sources as source_registry
from app.domain.sources import SourceStatus
from app.ingest import worker


def test_parse_source_keys_trims_and_deduplicates():
    assert worker.parse_source_keys(" divar, sheypoor,divar,,kilid ") == (
        "divar",
        "sheypoor",
        "kilid",
    )


def test_parse_source_keys_empty_value():
    assert worker.parse_source_keys(" , , ") == ()


def test_run_cycle_skips_planned_source(monkeypatch):
    info = source_registry.get("divar")
    assert info is not None
    monkeypatch.setitem(
        source_registry._BY_KEY,
        "divar",
        dataclasses.replace(info, status=SourceStatus.PLANNED),
    )
    monkeypatch.setitem(worker.CONNECTORS, "divar", lambda: None)

    calls = []
    monkeypatch.setattr(worker, "cmd_ingest", lambda *args: calls.append(args))

    worker.run_cycle(["divar"])

    assert calls == []


def test_run_cycle_runs_enabled_registered_source(monkeypatch):
    info = source_registry.get("divar")
    assert info is not None
    monkeypatch.setitem(
        source_registry._BY_KEY,
        "divar",
        dataclasses.replace(info, status=SourceStatus.ENABLED),
    )
    monkeypatch.setitem(worker.CONNECTORS, "divar", lambda: None)

    calls = []

    def fake_ingest(args, password):
        calls.append((args.source, password))
        return "ingestion completed"

    monkeypatch.setattr(worker, "cmd_ingest", fake_ingest)

    worker.run_cycle(["divar"])

    assert calls == [("divar", "")]


def test_run_cycle_skips_source_without_connector(monkeypatch):
    info = source_registry.get("ihome")
    assert info is not None
    monkeypatch.setitem(
        source_registry._BY_KEY,
        "ihome",
        dataclasses.replace(info, status=SourceStatus.ENABLED),
    )
    monkeypatch.delitem(worker.CONNECTORS, "ihome", raising=False)

    calls = []
    monkeypatch.setattr(worker, "cmd_ingest", lambda *args: calls.append(args))

    worker.run_cycle(["ihome"])

    assert calls == []
