"""One-time, idempotent production bootstrap for the first agency manager."""

import os

from sqlalchemy import select

from app.core.config import get_settings
from app.core.phone import normalize_phone
from app.db.models import Agency, Plan, Role, User
from app.db.session import system_session
from app.services.agencies import create_agency


AGENCY_NAME = "توکلی"
AGENCY_SLUG = "tavakkoli"
MANAGER_NAME = "علی توکلی"
MANAGER_PHONE = "09053213260"
PASSWORD_ENV = "ESKANBAN_BOOTSTRAP_ADMIN_PASSWORD"


def main() -> int:
    if get_settings().env != "production":
        raise RuntimeError("Bootstrap is allowed only in production.")

    phone = normalize_phone(MANAGER_PHONE)

    with system_session() as session:
        agency = session.scalar(
            select(Agency).where(Agency.slug == AGENCY_SLUG)
        )
        manager = session.scalar(
            select(User).where(User.phone == phone)
        )

        # Safe retry: an existing matching account is not created again.
        if agency is not None and manager is not None:
            if (
                manager.agency_id == agency.id
                and manager.role == Role.MANAGER
            ):
                print("BOOTSTRAP_ALREADY_COMPLETED")
                return 0

            raise RuntimeError(
                "Agency or manager exists, but their relationship does not match. "
                "No changes made."
            )

        # Fail closed on partial/conflicting records.
        if agency is not None or manager is not None:
            raise RuntimeError(
                "Agency slug or manager phone already exists independently. "
                "No changes made."
            )

        password = os.environ.get(PASSWORD_ENV)
        if not password:
            raise RuntimeError(f"Missing environment variable: {PASSWORD_ENV}")

        agency, manager = create_agency(
            session,
            name=AGENCY_NAME,
            slug=AGENCY_SLUG,
            plan=Plan.SMALL,
            seat_limit=3,
            manager_phone=phone,
            manager_name=MANAGER_NAME,
            manager_password=password,
        )

        session.commit()
        print(f"BOOTSTRAP_CREATED agency={agency.slug} role=manager")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
