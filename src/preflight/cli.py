import argparse
from pathlib import Path

from preflight.analyzers.directory_analyzer import analyze_directory
from preflight.analyzers.models import FileAnalysis, FunctionMetrics
from preflight.checks.runner import run_checks
from preflight.history.git_log import GitLogError, read_commits_per_file
from preflight.history.hotspots import find_hotspots
from preflight.history.models import Hotspot
from preflight.llm.client import ExplainError, explain
from preflight.llm.prompt import build_analysis_prompt, build_hotspots_prompt


def _add_explain_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--explain",
        action="store_true",
        help=(
            "Also ask Claude to explain the results in plain language. "
            "Needs the llm extra and ANTHROPIC_API_KEY."
        ),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run development checks and static analysis on Python projects. "
            "Run preflight without a subcommand to execute Ruff, MyPy and "
            "Pytest."
        )
    )

    subparsers = parser.add_subparsers(dest="command")

    analyze_parser = subparsers.add_parser(
        "analyze",
        help="Analyze Python files",
    )

    analyze_parser.add_argument(
        "path",
        type=Path,
        nargs="?",
        default=Path("."),
        metavar="DIR",
        help="Directory to analyze (default: current directory)",
    )

    _add_explain_flag(analyze_parser)

    hotspots_parser = subparsers.add_parser(
        "hotspots",
        help="Show files with the most commits × complexity",
        description=(
            "Rank Python files by Git commits multiplied by their total "
            "cyclomatic complexity, and show the top 10. Test files are "
            "excluded unless --include-tests is given."
        ),
    )

    hotspots_parser.add_argument(
        "path",
        type=Path,
        nargs="?",
        default=Path("."),
        metavar="DIR",
        help="Directory in a Git repository to analyze (default: current directory)",
    )

    hotspots_parser.add_argument(
        "--include-tests",
        action="store_true",
        help="Include test files in the ranking",
    )

    _add_explain_flag(hotspots_parser)

    return parser


def print_explanation(prompt: str) -> None:
    try:
        explanation = explain(prompt)
    except ExplainError as exc:
        raise SystemExit(f"Error: {exc}") from None

    print("Explanation (AI-generated, based only on the results above)")
    print("-" * 65)
    print(explanation)
    print()


def print_hotspots(hotspots: list[Hotspot]) -> None:
    print("\nPreflight Hotspots")
    print("-" * 65)

    if not hotspots:
        print("  No hotspots found.\n")
        return

    path_width = max(len(hotspot.path.as_posix()) for hotspot in hotspots)

    print(f"\n  {'FILE':<{path_width}}  {'COMMITS':>7}  {'CC':>4}  {'SCORE':>6}")

    for hotspot in hotspots:
        print(
            f"  {hotspot.path.as_posix():<{path_width}}  "
            f"{hotspot.commits:>7}  "
            f"{hotspot.complexity:>4}  "
            f"{hotspot.score:>6}"
        )

    print()


def print_analysis(analyses: list[FileAnalysis]) -> None:
    print("\nPreflight Analysis")
    print("-" * 65)

    name_column_width = max_function_name_length(analyses)

    for analysis in analyses:
        print_file_analysis(analysis, name_column_width)

    print_analysis_summary(analyses)
    print()


def max_function_name_length(analyses: list[FileAnalysis]) -> int:
    names = (
        metric.function.name
        for analysis in analyses
        for metric in analysis.function_metrics
    )
    return max((len(name) for name in names), default=0)


def most_complex_first(metric: FunctionMetrics) -> tuple[bool, int, int]:
    # Functions without a complexity score go last; ties keep source order.
    return (
        metric.complexity is None,
        -(metric.complexity or 0),
        metric.function.start_line,
    )


def print_file_analysis(analysis: FileAnalysis, name_column_width: int) -> None:
    print(f"\n{analysis.path}")

    if analysis.error is not None:
        print(f"  Error: {analysis.error}")
        return

    if not analysis.function_metrics:
        print("  No functions found.")
        return

    print(f"  {'':<{name_column_width}}  {'LINE':>4}  {'CC':>4}  {'LEN':>4}")

    for metric in sorted(analysis.function_metrics, key=most_complex_first):
        complexity = "-" if metric.complexity is None else metric.complexity

        print(
            f"  {metric.function.name:<{name_column_width}}  "
            f"{metric.function.start_line:>4}  "
            f"{complexity:>4}  "
            f"{metric.length:>4}"
        )


def print_analysis_summary(results: list[FileAnalysis]) -> None:
    function_count = sum(
        len(file_analysis.function_metrics) for file_analysis in results
    )
    scored_functions = [
        (file_analysis.path, metric.function, metric.complexity)
        for file_analysis in results
        for metric in file_analysis.function_metrics
        if metric.complexity is not None
    ]
    errors = sum(file_analysis.error is not None for file_analysis in results)

    print("\nSummary")
    print("-------")
    print(f"Files:        {len(results)}")
    print(f"Functions:    {function_count}")
    print(f"Errors:       {errors}")

    if scored_functions:
        path, function, complexity = min(
            scored_functions,
            key=lambda scored: (-scored[2], scored[0], scored[1].start_line),
        )
        print(
            f"Most complex: {function.name} (CC {complexity}) "
            f"at {path}:{function.start_line}"
        )


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "analyze":
        try:
            directory_analysis = analyze_directory(args.path)
        except NotADirectoryError as exc:
            raise SystemExit(f"Error: {exc}") from None

        print_analysis(directory_analysis)

        if args.explain:
            print_explanation(build_analysis_prompt(directory_analysis))

    elif args.command == "hotspots":
        try:
            directory_analysis = analyze_directory(args.path)
            commits_per_file = read_commits_per_file(args.path)
        except (NotADirectoryError, GitLogError) as exc:
            raise SystemExit(f"Error: {exc}") from None

        hotspots = find_hotspots(
            directory_analysis,
            commits_per_file,
            args.path,
            include_tests=args.include_tests,
        )
        print_hotspots(hotspots)

        if args.explain:
            print_explanation(build_hotspots_prompt(hotspots))

    elif args.command is None:
        raise SystemExit(run_checks())


if __name__ == "__main__":
    main()
