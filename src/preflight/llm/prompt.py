from preflight.analyzers.models import FileAnalysis
from preflight.history.models import Hotspot

# Cap the list to keep the prompt small. The totals still count every file.
MAX_FUNCTIONS = 20

# Based on Radon's complexity rank boundaries.
CC_THRESHOLDS = (10, 20)

SYSTEM_PROMPT = (
    "You explain the output of Preflight, a static analysis tool for Python. "
    "Explain the results you are given in plain language for a developer: "
    "what stands out, why it matters for maintainability, and where it "
    "would make sense to start. Treat metrics as indicators of potential "
    "maintainability issues, not proof of poor code quality. Use only the "
    "numbers and names in the results. Do not invent functions, files, "
    "metrics or problems that are not in them, and do not guess at what the "
    "code does. If the results show nothing notable, say so. Keep it short: "
    "a few paragraphs at most."
)


def build_analysis_prompt(results: list[FileAnalysis]) -> str:
    scored = sorted(
        (
            (file_analysis.path, metric)
            for file_analysis in results
            for metric in file_analysis.function_metrics
            if metric.complexity is not None
        ),
        key=lambda item: (
            -(item[1].complexity or 0),
            item[0],
            item[1].function.start_line,
        ),
    )
    function_count = sum(len(result.function_metrics) for result in results)
    errors = [result for result in results if result.error is not None]

    lines = [
        "Results of `preflight analyze`.",
        (
            "CC is cyclomatic complexity (Radon). LEN is the function's "
            "length in lines."
        ),
        "",
        f"Files: {len(results)}",
        f"Functions: {function_count}",
        f"Files with errors: {len(errors)}",
    ]

    # All scored functions have a complexity value; "or 0" satisfies mypy.
    complexities = [metric.complexity or 0 for _, metric in scored]
    for threshold in CC_THRESHOLDS:
        count = sum(complexity > threshold for complexity in complexities)
        lines.append(f"Functions with CC above {threshold}: {count}")

    lines.append("")
    lines.append(f"Most complex functions (up to {MAX_FUNCTIONS}):")

    if scored:
        for path, metric in scored[:MAX_FUNCTIONS]:
            lines.append(
                f"- {path.as_posix()}:{metric.function.start_line} "
                f"{metric.function.name} "
                f"CC={metric.complexity} LEN={metric.length}"
            )
    else:
        lines.append("- none")

    if errors:
        lines.append("")
        lines.append("Files that could not be analyzed:")
        for result in errors:
            lines.append(f"- {result.path.as_posix()}: {result.error}")

    return "\n".join(lines)


def build_hotspots_prompt(hotspots: list[Hotspot]) -> str:
    lines = [
        "Results of `preflight hotspots`.",
        (
            "COMMITS is the number of non-merge Git commits that touched the "
            "file. CC is the file's total cyclomatic complexity. SCORE is "
            "COMMITS × CC. Files are ranked by SCORE, highest first."
        ),
        "",
    ]

    if hotspots:
        for hotspot in hotspots:
            lines.append(
                f"- {hotspot.path.as_posix()} COMMITS={hotspot.commits} "
                f"CC={hotspot.complexity} SCORE={hotspot.score}"
            )
    else:
        lines.append("No hotspots found.")

    return "\n".join(lines)
