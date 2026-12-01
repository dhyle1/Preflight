from pathlib import Path

from preflight.analyzers.models import FileAnalysis
from preflight.history.hotspots import calculate_file_complexity, find_hotspots
from preflight.history.models import Hotspot
from preflight.metrics.models import FunctionInfo, FunctionMetrics


def _function(complexity: int | None) -> FunctionMetrics:
    return FunctionMetrics(
        function=FunctionInfo("f", 1, 2),
        complexity=complexity,
        length=2,
    )


def _file(path: str, *complexities: int | None) -> FileAnalysis:
    return FileAnalysis(
        path=Path(path),
        function_metrics=[_function(c) for c in complexities],
        error=None,
    )


def test_calculate_file_complexity_sums_scored_functions_and_skips_none():
    assert calculate_file_complexity(_file("a.py", 3, None, 4)) == 7


def test_find_hotspots_multiplies_commits_by_complexity_and_sorts():
    results = [
        _file("repo/a.py", 2),
        _file("repo/b.py", 10),
    ]
    commits = {"a.py": 5, "b.py": 3}

    hotspots = find_hotspots(results, commits, Path("repo"))

    assert hotspots == [
        Hotspot(Path("b.py"), commits=3, complexity=10),
        Hotspot(Path("a.py"), commits=5, complexity=2),
    ]
    assert hotspots[0].score == 30


def test_find_hotspots_matches_nested_paths():
    results = [_file("repo/src/pkg/a.py", 4)]

    hotspots = find_hotspots(results, {"src/pkg/a.py": 2}, Path("repo"))

    assert hotspots == [Hotspot(Path("src/pkg/a.py"), commits=2, complexity=4)]


def test_find_hotspots_skips_files_without_commits_or_complexity():
    results = [
        _file("repo/untracked.py", 5),
        _file("repo/no_functions.py"),
    ]
    commits = {"no_functions.py": 8}

    assert find_hotspots(results, commits, Path("repo")) == []


def test_find_hotspots_skips_files_with_errors():
    broken = FileAnalysis(
        path=Path("repo/broken.py"),
        function_metrics=[],
        error=SyntaxError("bad"),
    )

    assert find_hotspots([broken], {"broken.py": 4}, Path("repo")) == []


def test_find_hotspots_breaks_ties_by_path():
    results = [_file("repo/b.py", 2), _file("repo/a.py", 2)]
    commits = {"a.py": 1, "b.py": 1}

    hotspots = find_hotspots(results, commits, Path("repo"))

    assert [hotspot.path for hotspot in hotspots] == [Path("a.py"), Path("b.py")]


def test_find_hotspots_respects_limit():
    results = [_file(f"repo/f{i}.py", 1) for i in range(15)]
    commits = {f"f{i}.py": i + 1 for i in range(15)}

    hotspots = find_hotspots(results, commits, Path("repo"))

    assert len(hotspots) == 10
    assert hotspots[0].path == Path("f14.py")
