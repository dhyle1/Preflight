from pathlib import Path

from preflight.analyzers.models import FileAnalysis
from preflight.history.hotspots import (
    calculate_file_complexity,
    find_hotspots,
    is_test_file,
)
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


def test_is_test_file_matches_test_prefix_and_suffix():
    assert is_test_file(Path("test_cli.py"))
    assert is_test_file(Path("src/cli_test.py"))


def test_is_test_file_matches_conftest():
    assert is_test_file(Path("conftest.py"))


def test_is_test_file_matches_files_in_test_directories():
    assert is_test_file(Path("tests/helpers.py"))
    assert is_test_file(Path("src/pkg/test/fixtures.py"))


def test_is_test_file_ignores_regular_files():
    assert not is_test_file(Path("src/cli.py"))
    assert not is_test_file(Path("testing.py"))
    assert not is_test_file(Path("src/latest.py"))
    assert not is_test_file(Path("contests/scores.py"))


def test_find_hotspots_excludes_test_files_by_default():
    results = [
        _file("repo/src/a.py", 2),
        _file("repo/tests/test_a.py", 2),
    ]
    commits = {"src/a.py": 1, "tests/test_a.py": 1}

    hotspots = find_hotspots(results, commits, Path("repo"))

    assert [hotspot.path for hotspot in hotspots] == [Path("src/a.py")]


def test_find_hotspots_includes_test_files_when_asked():
    results = [
        _file("repo/src/a.py", 2),
        _file("repo/tests/test_a.py", 2),
    ]
    commits = {"src/a.py": 1, "tests/test_a.py": 1}

    hotspots = find_hotspots(results, commits, Path("repo"), include_tests=True)

    assert [hotspot.path for hotspot in hotspots] == [
        Path("src/a.py"),
        Path("tests/test_a.py"),
    ]


def test_find_hotspots_only_checks_test_directories_below_root():
    results = [_file("tests/project/src/a.py", 2)]

    hotspots = find_hotspots(results, {"src/a.py": 1}, Path("tests/project"))

    assert hotspots == [Hotspot(Path("src/a.py"), commits=1, complexity=2)]
