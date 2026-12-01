import subprocess
from collections import Counter
from pathlib import Path

COMMIT_PREFIX = "--"
GIT_LOG_COMMAND = ["git", "log", "--no-merges", "--numstat", "--relative", "--format="]


class GitLogError(Exception):
    """Raised when the Git history for a directory cannot be read."""


def parse_commits_per_file(log_output: str) -> dict[str, int]:
    """Count commits per file from `git log --no-merges --numstat --relative --format=` output."""
    
    counts: Counter[str] = Counter()

    for line in log_output.splitlines():
        if not line.strip():
            continue

        if line.startswith(COMMIT_PREFIX):
            continue

        parts = line.split("\t")
        if len(parts) != 3:
            continue

        path = parts[2]
        counts[path] += 1

    return dict(counts)


def read_commits_per_file(directory: Path) -> dict[str, int]:
    """Run `git log` in `directory` and count commits per file."""

    if not directory.is_dir():
        raise GitLogError(f"{directory} is not a directory")

    try:
        result = subprocess.run(
            GIT_LOG_COMMAND,
            cwd=directory,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        raise GitLogError("git not found (is it installed and on PATH?)") from None

    if result.returncode != 0:
        raise GitLogError(f"Could not read Git history in {directory}: {result.stderr.strip()}")

    return parse_commits_per_file(result.stdout)
