import os
from pathlib import Path

EXCLUDED_DIRS = {
    # Version control
    ".git",

    # Virtual environments
    ".venv",
    "venv",
    ".env",

    # Python caches
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".nox",

    # Other tooling
    ".idea",
    ".vscode",
    "node_modules",
}


def discover_python_files(root: Path) -> list[Path]:
    if not root.is_dir():
        raise NotADirectoryError(f"Invalid directory: {root}")

    python_files: list[Path] = []

    for directory, subdirectories, filenames in os.walk(root, followlinks=False):
        # Modify in place to prevent os.walk from descending into excluded directories.
        subdirectories[:] = [
            name for name in subdirectories if name not in EXCLUDED_DIRS
        ]

        directory_path = Path(directory)

        for filename in filenames:
            if filename.endswith(".py"):
                python_files.append(directory_path / filename)

    return sorted(python_files)
