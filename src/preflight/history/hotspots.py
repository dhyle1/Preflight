from pathlib import Path

from preflight.analyzers.models import FileAnalysis
from preflight.history.models import Hotspot

DEFAULT_LIMIT = 10
TEST_DIRS = {"tests", "test"}


def is_test_file(path: Path) -> bool:
    """Check whether `path` (relative to the analyzed directory) is a pytest test file."""

    if path.name == "conftest.py":
        return True

    if path.name.startswith("test_") or path.name.endswith("_test.py"):
        return True

    return any(part in TEST_DIRS for part in path.parent.parts)


def calculate_file_complexity(file_analysis: FileAnalysis) -> int:
    """Sum the cyclomatic complexity of all scored functions in a file."""

    return sum(
        metric.complexity
        for metric in file_analysis.function_metrics
        if metric.complexity is not None
    )


def find_hotspots(
    results: list[FileAnalysis],
    commits_per_file: dict[str, int],
    root: Path,
    limit: int = DEFAULT_LIMIT,
    include_tests: bool = False,
) -> list[Hotspot]:
    """Rank files by commits × complexity and return the `limit` highest."""

    hotspots: list[Hotspot] = []

    for file_analysis in results:
        if file_analysis.error is not None:
            continue

        relative_path = file_analysis.path.relative_to(root)
        if not include_tests and is_test_file(relative_path):
            continue

        commits = commits_per_file.get(relative_path.as_posix(), 0)
        hotspot = Hotspot(
            path=relative_path,
            commits=commits,
            complexity=calculate_file_complexity(file_analysis),
        )

        if hotspot.score > 0:
            hotspots.append(hotspot)

    hotspots.sort(key=lambda hotspot: (-hotspot.score, hotspot.path.as_posix()))
    return hotspots[:limit]
