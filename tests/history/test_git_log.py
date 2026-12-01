from preflight.history.git_log import count_commits_per_file


def test_counts_each_commit_a_file_appears_in():
    log_output = (
        "\n"
        "10\t2\tsrc/a.py\n"
        "3\t1\tsrc/b.py\n"
        "\n"
        "5\t0\tsrc/a.py\n"
    )

    assert count_commits_per_file(log_output) == {"src/a.py": 2, "src/b.py": 1}


def test_empty_log_returns_empty_dict():
    assert count_commits_per_file("") == {}


def test_blank_lines_are_ignored():
    log_output = "\n\n\n4\t1\tsrc/a.py\n\n"

    assert count_commits_per_file(log_output) == {"src/a.py": 1}


def test_lines_without_three_tab_separated_parts_are_ignored():
    log_output = "not a numstat line\n4\t1\tsrc/a.py\n"

    assert count_commits_per_file(log_output) == {"src/a.py": 1}
