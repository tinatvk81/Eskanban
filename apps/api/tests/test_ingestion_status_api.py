from datetime import UTC, datetime, timedelta

from app.db.models import SourceIngestionRun
from app.db.session import system_session
from app.domain.sources import SOURCES, get as get_source
from tests.conftest import auth, login

ENDPOINT = "/api/v1/ingestion/status"


def _add_run(db, *, source, status, started_at, error_message=None):
    with system_session(engine=db) as session:
        session.add(
            SourceIngestionRun(
                source=source,
                status=status,
                started_at=started_at,
                finished_at=started_at + timedelta(minutes=2),
                records_seen=12,
                listings_created=4,
                listings_updated=6,
                listings_marked_gone=2,
                error_message=error_message,
            )
        )
        session.commit()


def test_ingestion_status_returns_all_sources_without_runs(client, make_agency, ingestion_clean):
    agency = make_agency("ingestion-status-empty")
    manager = login(client, agency["phone"])

    response = client.get(ENDPOINT, headers=auth(manager))

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["sources"]) == len(SOURCES)
    assert [item["key"] for item in payload["sources"]] == [source.key for source in SOURCES]
    assert all(item["last_run"] is None for item in payload["sources"])


def test_manager_sees_latest_run_without_internal_error_details(
    client, make_agency, db, ingestion_clean
):
    agency = make_agency("ingestion-status-manager")
    manager = login(client, agency["phone"])

    older = datetime(2026, 11, 20, 10, 0, tzinfo=UTC)
    newer = datetime(2026, 11, 25, 15, 0, tzinfo=UTC)

    _add_run(
        db,
        source="divar",
        status="failed",
        started_at=older,
        error_message="INTERNAL_SECRET_ERROR",
    )
    _add_run(
        db,
        source="divar",
        status="succeeded",
        started_at=newer,
    )

    response = client.get(ENDPOINT, headers=auth(manager))

    assert response.status_code == 200
    payload = response.json()
    divar = next(item for item in payload["sources"] if item["key"] == "divar")
    # Compare against the live registry, not a hardcoded status: this test is
    # about last_run reporting and error-message masking, not about which
    # status any one source currently has (statuses change over time).
    assert divar["source_status"] == get_source("divar").status
    assert divar["last_run"]["status"] == "succeeded"
    returned_started_at = datetime.fromisoformat(divar["last_run"]["started_at"])
    assert returned_started_at.astimezone(UTC) == newer
    assert divar["last_run"]["records_seen"] == 12
    assert divar["last_run"]["listings_created"] == 4
    assert divar["last_run"]["listings_updated"] == 6
    assert divar["last_run"]["listings_marked_gone"] == 2

    assert "error_message" not in response.text
    assert "INTERNAL_SECRET_ERROR" not in response.text
    assert "restored" not in response.text

    # Sources without a run are still present.
    for key in ("sheypoor", "ihome", "kilid"):
        item = next(source for source in payload["sources"] if source["key"] == key)
        assert item["last_run"] is None


def test_advisor_cannot_access_ingestion_status(client, make_agency, make_advisor, ingestion_clean):
    agency = make_agency("ingestion-status-advisor")
    advisor = make_advisor(agency)
    token = login(client, advisor["phone"])

    response = client.get(ENDPOINT, headers=auth(token))

    assert response.status_code == 403


def test_ingestion_status_requires_authentication(client, ingestion_clean):
    response = client.get(ENDPOINT)
    assert response.status_code == 401
