import sys

from pydantic import ValidationError

from backend.app.core.database import get_session_factory
from backend.app.modules.users.service import (
    StaffManagementUnavailableError,
    seed_permission_catalog,
)


def main() -> int:
    try:
        with get_session_factory()() as session:
            added = seed_permission_catalog(session)
    except (ValidationError, StaffManagementUnavailableError):
        print(
            "Permission catalog initialization failed. Check DATABASE_URL and "
            "database availability.",
            file=sys.stderr,
        )
        return 1
    print(f"Permission catalog initialized; {added} new permission(s) added.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
