import os
import subprocess
import sys


def main():
    if not os.environ.get("DATABASE_URL"):
        raise RuntimeError(
            "DATABASE_URL is required on Vercel. Configure a managed PostgreSQL "
            "database; SQLite is not supported on Vercel's serverless filesystem."
        )

    subprocess.run(
        [sys.executable, "manage.py", "migrate", "--noinput"],
        check=True,
    )
    subprocess.run(
        [sys.executable, "manage.py", "ensure_owner"],
        check=True,
    )


if __name__ == "__main__":
    main()
