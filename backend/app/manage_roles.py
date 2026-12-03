"""Change an account's role from a trusted operator shell."""

import argparse

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.user import User


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    parser.add_argument("role", choices=("employee", "manager", "admin"))
    args = parser.parse_args()
    with SessionLocal.begin() as session:
        user = session.scalar(select(User).where(User.email == args.email.strip().casefold()))
        if user is None:
            parser.error("Account does not exist")
        user.role = args.role


if __name__ == "__main__":
    main()
