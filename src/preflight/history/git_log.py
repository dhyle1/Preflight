from collections import Counter

COMMIT_PREFIX = "--"


def count_commits_per_file(log_output: str) -> dict[str, int]:
    """Count commits per file from `git log --no-merges --numstat --format=` output."""
    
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
