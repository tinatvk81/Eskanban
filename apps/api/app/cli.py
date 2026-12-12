"""Operator commands (run on the server): provision agencies and reset passwords.

    python -m app.cli create-agency --name "Sunrise Realty" --slug sunrise --plan small \
        --seats 3 --manager-name "Ali Rezaei" --manager-phone 09121234567
    python -m app.cli set-password --phone 09121234567
    python -m app.cli ingest --source divar
    python -m app.cli purge-gone --retention-days 90

Passwords are always typed at a hidden prompt, never passed as arguments.
The ingest command needs no password; it does nothing unless ESKANBAN_INGESTION_ENABLED is true.
The purge-gone command needs no password; it is a dry run unless --execute is supplied.
"""

import argparse
import getpass
import sys
from datetime import UTC, datetime

from app.core.errors import DomainError, InvalidInput
from app.core.phone import normalize_phone
from app.db.models import Plan, SourceIngestionRun, User
from app.db.session import system_session
from app.ingest.runner import run_source, validate_source
from app.ingest.service import count_expired_gone_listings, purge_expired_gone_listings
from app.services.agencies import create_agency
from app.services.auth import reset_password


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return parsed


def _prompt_password() -> str:
    first = getpass.getpass("Temporary password: ")
    if first != getpass.getpass("Repeat password: "):
        raise InvalidInput("passwords do not match")
    return first


def cmd_create_agency(args: argparse.Namespace, password: str) -> str:
    with system_session() as session:
        agency, manager = create_agency(
            session,
            name=args.name,
            slug=args.slug,
            plan=Plan(args.plan),
            seat_limit=args.seats,
            manager_phone=args.manager_phone,
            manager_name=args.manager_name,
            manager_password=password,
            manager_email=args.manager_email,
        )
        session.commit()
        return f"Created agency '{agency.slug}' with manager {manager.phone}"


def cmd_set_password(args: argparse.Namespace, password: str) -> str:
    from sqlalchemy import select

    with system_session() as session:
        user = session.scalar(select(User).where(User.phone == normalize_phone(args.phone)))
        if user is None:
            raise InvalidInput("no user with this mobile number")
        reset_password(session, user.id, new_password=password)
        session.commit()
        return f"Password reset for {user.phone}; they must change it at next login"


def cmd_ingest(args: argparse.Namespace, _password: str) -> str:
    # Reject disabled, unknown, planned or unregistered sources before
    # creating a run record.
    factory = validate_source(args.source)

    # Transaction 1: persist the running record independently.
    with system_session() as session:
        run = SourceIngestionRun(source=args.source, status="running")
        session.add(run)
        session.commit()
        run_id = run.id

    try:
        # Transaction 2: fetch, map and persist listings.
        with system_session() as session:
            result = run_source(
                session,
                args.source,
                connector_factory=factory,
            )
            session.commit()

        # Transaction 3: mark the run as successful.
        with system_session() as session:
            run = session.get(SourceIngestionRun, run_id)
            if run is None:
                raise RuntimeError(f"ingestion run {run_id} disappeared")

            run.status = "succeeded"
            run.finished_at = datetime.now(UTC)
            run.records_seen = result.seen
            run.listings_created = result.created
            run.listings_updated = result.updated
            run.listings_marked_gone = result.marked_gone
            run.error_message = None
            session.commit()

    except Exception as exc:
        # Transaction 2 is rolled back when its session closes after failure.
        # Transaction 3 records the failure independently.
        with system_session() as session:
            run = session.get(SourceIngestionRun, run_id)
            if run is None:
                raise RuntimeError(f"ingestion run {run_id} disappeared") from exc

            run.status = "failed"
            run.finished_at = datetime.now(UTC)
            run.error_message = f"{type(exc).__name__}: {exc}"[:4000]
            session.commit()

        raise

    return (
        f"Ingested '{args.source}': seen={result.seen} created={result.created} "
        f"updated={result.updated} restored={result.restored} "
        f"marked_gone={result.marked_gone} degraded={result.degraded} run={run_id}"
    )


def cmd_purge_gone(args: argparse.Namespace, _password: str) -> str:
    with system_session() as session:
        if args.execute:
            count = purge_expired_gone_listings(
                session, retention_days=args.retention_days
            )
            session.commit()
            action = "Purged"
        else:
            count = count_expired_gone_listings(
                session, retention_days=args.retention_days
            )
            action = "Would purge"
    return f"{action} {count} Gone source listings (retention_days={args.retention_days})"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)

    create = sub.add_parser("create-agency", help="create an agency and its first manager")
    create.add_argument("--name", required=True)
    create.add_argument("--slug", required=True)
    create.add_argument("--plan", choices=[p.value for p in Plan], required=True)
    create.add_argument("--seats", type=int, required=True)
    create.add_argument("--manager-name", required=True)
    create.add_argument("--manager-phone", required=True)
    create.add_argument("--manager-email")
    create.set_defaults(func=cmd_create_agency)

    reset = sub.add_parser("set-password", help="set a temporary password for a user")
    reset.add_argument("--phone", required=True)
    reset.set_defaults(func=cmd_set_password)

    ingest = sub.add_parser("ingest", help="ingest listings from one enabled source (no password)")
    ingest.add_argument("--source", required=True)
    ingest.set_defaults(func=cmd_ingest, needs_password=False)

    purge = sub.add_parser(
        "purge-gone", help="delete Gone source listings older than the retention period"
    )
    purge.add_argument("--retention-days", type=_positive_int, default=90)
    purge.add_argument(
        "--execute", action="store_true", help="actually delete; default is a safe dry run"
    )
    purge.set_defaults(func=cmd_purge_gone, needs_password=False)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        password = _prompt_password() if getattr(args, "needs_password", True) else ""
        print(args.func(args, password))
    except DomainError as exc:
        print(f"error ({exc.code}): {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
