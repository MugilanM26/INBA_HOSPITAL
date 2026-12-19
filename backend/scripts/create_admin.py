import getpass
import sys

from pydantic import ValidationError

from backend.app.core.database import get_session_factory
from backend.app.core.security import MAX_PASSWORD_LENGTH, MIN_PASSWORD_LENGTH
from backend.app.modules.users.service import (
    LastActiveAdminError,
    StaffManagementUnavailableError,
    UsernameAlreadyExistsError,
    provision_initial_admin,
)


def main() -> int:
    username = input("Initial ADMIN username: ").strip()
    if not username or len(username) > 100:
        print("Username must contain 1 to 100 characters.", file=sys.stderr)
        return 2

    password = getpass.getpass("Initial ADMIN password (input hidden): ")
    confirmation = getpass.getpass("Confirm password (input hidden): ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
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
            user = provision_initial_admin(
                session,
                username=username,
                password=password,
            )
    except LastActiveAdminError:
        print(
            "An active ADMIN already exists; no account was created.",
            file=sys.stderr,
        )
        return 1
    except UsernameAlreadyExistsError:
        print("That username is unavailable; no account was created.", file=sys.stderr)
        return 1
    except (ValidationError, StaffManagementUnavailableError):
        print(
            "ADMIN provisioning failed. Check DATABASE_URL and database availability.",
            file=sys.stderr,
        )
        return 1

    print(f"Initial ADMIN account '{user.username}' created successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
