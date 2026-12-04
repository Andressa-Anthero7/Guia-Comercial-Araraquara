"""Read the database URL consistently in web workers and scheduled commands."""
import os
import shlex
from pathlib import Path


def database_url(base_dir):
    if "DATABASE_URL" in os.environ:
        return os.environ["DATABASE_URL"].strip()
    for path in [Path(base_dir) / ".env", Path(base_dir).parent / ".env"]:
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            key, separator, value = line.strip().removeprefix("export ").partition("=")
            if separator and key.strip() == "DATABASE_URL":
                tokens = shlex.split(value, comments=True)
                return tokens[0] if tokens else ""
    return ""
