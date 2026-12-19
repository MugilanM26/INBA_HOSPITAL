import getpass
import sys

from pydantic import ValidationError

from backend.app.core.database import get_session_factory
from backend.app.core.security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH
from backend.app.modules.users.service import (
    AdminAccountNotFoundError,
    StaffManagementUnavailableError,
    reset_admin_password,
)


def main() -> int:
    username = input("Active ADMIN username to reset: ").strip()
    if not username or len(username) > 100:
        print("Username must contain 1 to 100 characters.", file=sys.stderr)
        return 2

    confirmation = input("Re-enter the ADMIN username to confirm: ").strip()
    if confirmation != username:
        print("Username confirmation did not match; no changes were made.", file=sys.stderr)
        return 2

    password = getpass.getpass("New ADMIN password (input hidden): ")
    password_confirmation = getpass.getpass("Confirm new password (input hidden): ")
    if password != password_confirmation:
        print("Passwords do not match; no changes were made.", file=sys.stderr)
        return 2
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        print(
            f"Password must contain {MIN_PASSWORD_LENGTH} to "
            f"{MAX_PASSWORD_LENGTH} characters.",
            file=sys.stderr,
        )
        return 2

    try:
        with get_session_factory()() as session:
            revoked_sessions = reset_admin_password(
                session,
                username=username,
                password=password,
            )
    except AdminAccountNotFoundError:
        print("Active ADMIN account not found; no changes were made.", file=sys.stderr)
        return 1
    except (ValidationError, StaffManagementUnavailableError):
        print(
            "Password reset failed. Check DATABASE_URL and database availability.",
            file=sys.stderr,
        )
        return 1

    print(
        f"Password reset successfully for ADMIN '{username}'. "
        f"Revoked {revoked_sessions} existing session(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
