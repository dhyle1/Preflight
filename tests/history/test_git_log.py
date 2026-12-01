import subprocess
from pathlib import Path

import pytest

from preflight.history.git_log import (
    GitLogError,
    parse_commits_per_file,
    read_commits_per_file,
)


def test_parse_commits_per_file_counts_each_commit_a_file_appears_in():
    log_output = (
        "\n"
        "10\t2\tsrc/a.py\n"
        "3\t1\tsrc/b.py\n"
        "\n"
        "5\t0\tsrc/a.py\n"
    )

    assert parse_commits_per_file(log_output) == {"src/a.py": 2, "src/b.py": 1}


def test_parse_commits_per_file_empty_log_returns_empty_dict():
    assert parse_commits_per_file("") == {}


def test_parse_commits_per_file_ignores_blank_lines():
    log_output = "\n\n\n4\t1\tsrc/a.py\n\n"

    assert parse_commits_per_file(log_output) == {"src/a.py": 1}


def test_parse_commits_per_file_ignores_lines_without_three_parts():
    log_output = "not a numstat line\n4\t1\tsrc/a.py\n"

    assert parse_commits_per_file(log_output) == {"src/a.py": 1}


def run_git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def commit_file(repo: Path, name: str, content: str) -> None:
    (repo / name).write_text(content)
    run_git(repo, "add", name)
    run_git(repo, "commit", "-m", f"change {name}")


def test_read_commits_per_file_counts_commits(tmp_path: Path):
    run_git(tmp_path, "init")
    commit_file(tmp_path, "a.py", "x = 1\n")
    commit_file(tmp_path, "b.py", "y = 1\n")
    commit_file(tmp_path, "a.py", "x = 2\n")

    assert read_commits_per_file(tmp_path) == {"a.py": 2, "b.py": 1}


def test_read_commits_per_file_only_counts_files_in_subdirectory(tmp_path: Path):
    run_git(tmp_path, "init")
    (tmp_path / "src").mkdir()
    commit_file(tmp_path, "README.md", "readme\n")
    commit_file(tmp_path, "src/a.py", "x = 1\n")

    assert read_commits_per_file(tmp_path / "src") == {"a.py": 1}


def test_read_commits_per_file_raises_when_not_a_git_repo(tmp_path: Path):
    with pytest.raises(GitLogError, match="not a git repository"):
        read_commits_per_file(tmp_path)


def test_read_commits_per_file_raises_when_directory_is_missing(tmp_path: Path):
    with pytest.raises(GitLogError, match="is not a directory"):
        read_commits_per_file(tmp_path / "missing")
