from pathlib import Path

from preflight.analyzers.discovery import discover_python_files
from preflight.analyzers.file_analyzer import analyze_file
from preflight.analyzers.models import FileAnalysis


def analyze_directory(root: Path) -> list[FileAnalysis]:
    return [analyze_file(file) for file in discover_python_files(root)]
