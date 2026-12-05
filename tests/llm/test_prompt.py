from pathlib import Path

from preflight.analyzers.models import FileAnalysis
from preflight.history.models import Hotspot
from preflight.llm.prompt import (
    MAX_FUNCTIONS,
    build_analysis_prompt,
    build_hotspots_prompt,
)
from preflight.metrics.models import FunctionInfo, FunctionMetrics


def _function(name, start_line, complexity, length=2) -> FunctionMetrics:
    return FunctionMetrics(
        function=FunctionInfo(name, start_line, start_line + length - 1),
        complexity=complexity,
        length=length,
    )


def test_analysis_prompt_lists_functions_most_complex_first():
    results = [
        FileAnalysis(
            path=Path("pkg/orders.py"),
            function_metrics=[
                _function("load", 9, 1, length=5),
                _function("Order.validate", 2, 4, length=6),
            ],
            error=None,
        )
    ]

    prompt = build_analysis_prompt(results)

    validate = prompt.index("- pkg/orders.py:2 Order.validate CC=4 LEN=6")
    load = prompt.index("- pkg/orders.py:9 load CC=1 LEN=5")
    assert validate < load
    assert "Files: 1" in prompt
    assert "Functions: 2" in prompt
    assert "Files with errors: 0" in prompt


def test_analysis_prompt_leaves_out_unscored_functions_but_counts_them():
    results = [
        FileAnalysis(
            path=Path("a.py"),
            function_metrics=[_function("Inner.method", 3, None)],
            error=None,
        )
    ]

    prompt = build_analysis_prompt(results)

    assert "Inner.method" not in prompt
    assert "Functions: 1" in prompt
    assert "- none" in prompt


def test_analysis_prompt_includes_errors():
    results = [
        FileAnalysis(
            path=Path("bad.py"),
            function_metrics=[],
            error=SyntaxError("invalid syntax"),
        )
    ]

    prompt = build_analysis_prompt(results)

    assert "Files with errors: 1" in prompt
    assert "- bad.py: invalid syntax" in prompt


def test_analysis_prompt_caps_number_of_functions():
    results = [
        FileAnalysis(
            path=Path("big.py"),
            function_metrics=[
                _function(f"f{i}", i, i) for i in range(1, MAX_FUNCTIONS + 6)
            ],
            error=None,
        )
    ]

    prompt = build_analysis_prompt(results)

    assert prompt.count("CC=") == MAX_FUNCTIONS
    assert f"Functions: {MAX_FUNCTIONS + 5}" in prompt
    assert " f1 CC=1 " not in prompt


def test_analysis_prompt_counts_functions_above_thresholds():
    results = [
        FileAnalysis(
            path=Path("a.py"),
            function_metrics=[
                _function("simple", 1, 10),
                _function("complex", 5, 11),
                _function("unscored", 9, None),
            ],
            error=None,
        ),
        FileAnalysis(
            path=Path("b.py"),
            function_metrics=[_function("very_complex", 1, 21)],
            error=None,
        ),
    ]

    prompt = build_analysis_prompt(results)

    assert "Functions with CC above 10: 2" in prompt
    assert "Functions with CC above 20: 1" in prompt


def test_analysis_prompt_counts_cover_functions_beyond_the_cap():
    results = [
        FileAnalysis(
            path=Path("big.py"),
            function_metrics=[
                _function(f"f{i}", i, 15) for i in range(1, MAX_FUNCTIONS + 6)
            ],
            error=None,
        )
    ]

    prompt = build_analysis_prompt(results)

    assert prompt.count("CC=") == MAX_FUNCTIONS
    assert f"Functions with CC above 10: {MAX_FUNCTIONS + 5}" in prompt


def test_hotspots_prompt_lists_hotspots_in_order():
    hotspots = [
        Hotspot(Path("pkg/orders.py"), commits=4, complexity=4),
        Hotspot(Path("pkg/utils.py"), commits=6, complexity=2),
    ]

    prompt = build_hotspots_prompt(hotspots)

    orders = prompt.index("- pkg/orders.py COMMITS=4 CC=4 SCORE=16")
    utils = prompt.index("- pkg/utils.py COMMITS=6 CC=2 SCORE=12")
    assert orders < utils


def test_hotspots_prompt_without_hotspots():
    assert "No hotspots found." in build_hotspots_prompt([])
