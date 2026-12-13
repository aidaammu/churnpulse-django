"""Convenience launcher for ChurnPulse AI (Django Web Portal + ML REST API)."""

import os
import sys


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "churnpulse_project.settings")
    from django.core.management import execute_from_command_line

    host_port = os.environ.get("PORT", "5000")
    execute_from_command_line([sys.argv[0], "runserver", f"127.0.0.1:{host_port}"])


if __name__ == "__main__":
    main()
