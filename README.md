# Preflight

Preflight is a small Python CLI with three commands:

- `preflight` runs Ruff, MyPy and Pytest with one command and reports a combined pass/fail result.
- `preflight analyze [DIR]` finds the Python files in a directory and reports the cyclomatic complexity and length of each function.
- `preflight hotspots [DIR]` ranks the Python files in a directory by how often they change in Git multiplied by how complex they are.

`analyze` and `hotspots` can also ask Claude to explain their results in plain language with `--explain`. This is optional and off by default.

The plan is to grow it into a lightweight tool for analyzing code maintainability. For now, `analyze` and `hotspots` only report numbers: there are no thresholds, findings or pass/fail results for them yet.

## What it does

### Running checks

Running `preflight` runs these commands, in order, in the current directory:

1. `ruff check .`
2. `mypy src`
3. `pytest`

All three always run, even if an earlier one fails. Their output is printed as-is, followed by a short summary of which checks passed. A check passes if its tool exits with code 0.

### Analyzing functions

Running `preflight analyze [DIR]` walks `DIR` (the current directory by default), parses every `.py` file it finds, and prints two metrics for each function: its cyclomatic complexity, computed with [Radon](https://radon.readthedocs.io/), and its length.

- Regular, nested and async functions are included, as well as class methods. Methods are shown as `ClassName.method` and nested functions as `outer.inner`.
- Length is the physical line span from the `def` line to the function's last statement. It includes blank lines and docstrings, and excludes decorators and comments after the last statement. A nested function counts toward both itself and its parent.
- Radon doesn't score methods of classes defined inside a function, and doesn't add them to the parent's complexity. They are listed with their length and `-` for complexity.
- Files are read using their declared source encoding (for example `# -*- coding: latin-1 -*-`), defaulting to UTF-8.
- Files that can't be read or parsed are listed with an error, and the rest are still analyzed.
- Symlinked directories aren't followed, and these directories are skipped at any depth: `.git`, `.venv`, `venv`, `.env`, `__pycache__`, `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `.tox`, `.nox`, `.idea`, `.vscode` and `node_modules`.

### Finding hotspots

Running `preflight hotspots [DIR]` combines the analysis above with the Git history of `DIR` (the current directory by default) to show which files are both complex and often changed. Those are usually the best places to start refactoring.

- Commits are counted per file with `git log --no-merges --numstat --relative`, so only history inside `DIR` is counted and merge commits are skipped.
- A file's complexity is the sum of the cyclomatic complexity of its scored functions.
- The score is commits × complexity. The 10 files with the highest score are shown, highest first, with ties sorted by path.
- Files with a score of 0 (no commits or no scored functions) and files that can't be read or parsed are left out.
- Test files are left out by default, since test functions rarely branch and a file's CC then mostly reflects how many tests it has. A file counts as a test file if it is named `test_*.py`, `*_test.py` or `conftest.py`, or sits in a `tests` or `test` directory below `DIR`. Pass `--include-tests` to rank them too.
- `DIR` must be inside a Git repository.

### Explaining results with Claude

Adding `--explain` to `analyze` or `hotspots` prints the normal output first, then sends a summary of the results to the [Claude API](https://platform.claude.com/docs) and prints Claude's explanation under its own heading, marked as AI-generated.

- The numbers above it are still the source of truth. Claude is told to use only the results it is given and not to add findings of its own, but its explanation can still be wrong.
- For `analyze`, Claude gets the totals, how many functions have a CC above 10 and above 20, the 20 most complex functions and any files with errors. For `hotspots`, it gets the ranked files. No source code is sent.
- It uses the `claude-opus-5-5` model. Each run is one API call and is billed to your Anthropic account.
- If the call fails (no API key, rejected key, network error), Preflight prints an error and exits with code 1 after the normal output.

## Requirements

- Python 3.11+
- Radon, which is installed automatically as a dependency.
- For `preflight` only:
  - Ruff, MyPy and Pytest installed in the same environment. Preflight calls them by name, so they need to be on your `PATH`.
  - Code in a `src/` directory, since MyPy is run on `src`.
- For `--explain` only:
  - The `anthropic` package, installed with the `llm` extra (see [Installation](#installation)).
  - An Anthropic API key, created at [console.anthropic.com](https://console.anthropic.com/), in the `ANTHROPIC_API_KEY` environment variable.

If one of the tools isn't installed, Preflight reports that check as failed with a "not found" message and still runs the others.

## Installation

Clone the repository, create a virtual environment, and install Preflight in editable mode together with Ruff, MyPy and Pytest:

```bash
git clone https://github.com/dhyle1/Preflight.git
cd Preflight
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

On Windows, activate the environment with `.venv\Scripts\activate` instead.

The `dev` extra also installs the `anthropic` package needed by `--explain`. To install Preflight with only that, use `pip install -e ".[llm]"`.

## Usage

### `preflight`

Run Preflight from the root of the project you want to check:

```bash
preflight
```

The output from each tool comes first, followed by Preflight's summary:

```text
... output from ruff, mypy and pytest ...
✓ Ruff passed
x MyPy failed
✓ Pytest passed

Summary
-------
2/3 checks passed
```

### `preflight analyze`

```bash
preflight analyze             # analyze the current directory
preflight analyze src/        # analyze a specific directory
preflight analyze --explain   # also explain the results with Claude
```

Files are listed in path order. Within each file, functions are sorted from most to least complex, with their starting line (`LINE`), cyclomatic complexity (`CC`) and length in lines (`LEN`). Functions without a complexity score come last. A summary at the end gives the totals and the most complex function, if any were scored:

```text
Preflight Analysis
-----------------------------------------------------------------

pkg/__init__.py
  No functions found.

pkg/orders.py
                  LINE    CC   LEN
  Order.validate     2     4     6
  load.parse        10     2     3
  load               9     1     5

pkg/utils.py
  Error: invalid syntax (<unknown>, line 1)

Summary
-------
Files:        3
Functions:    3
Errors:       1
Most complex: Order.validate (CC 4) at pkg/orders.py:2
```

### `preflight hotspots`

```bash
preflight hotspots                   # rank files in the current directory
preflight hotspots src/              # rank files in a specific directory
preflight hotspots --include-tests   # include test files in the ranking
preflight hotspots --explain         # also explain the ranking with Claude
```

Each row shows the file path, its number of commits (`COMMITS`), its total cyclomatic complexity (`CC`) and the score (`SCORE`):

```text
Preflight Hotspots
-----------------------------------------------------------------

  FILE           COMMITS    CC   SCORE
  pkg/orders.py        4     4      16
  pkg/utils.py         6     2      12
```

With `--explain`, Claude's explanation follows the table. Running `preflight hotspots --explain` on Preflight itself gives something like this (shortened):

```text
  FILE                                      COMMITS    CC   SCORE
  src/preflight/cli.py                           14    31     434
  src/preflight/checks/runner.py                 12    15     180
  src/preflight/analyzers/ast_analyzer.py         8     9      72
  ...

Explanation (AI-generated, based only on the results above)
-----------------------------------------------------------------
**`src/preflight/cli.py` is the clear hotspot.** It has both the most commits (14) and the highest total complexity (CC=31) of any file. Its score of 434 is more than double the next file. ...

## Where to start

Start with `cli.py`. Look at which functions contribute most to its CC of 31, and see whether the frequent changes cluster in the same places. ...
```

## Exit codes

For `preflight`:

| Exit code | Description               |
| --------- | ------------------------- |
| 0         | All checks passed         |
| 1         | One or more checks failed |

A check counts as failed whenever its tool exits with a non-zero code or isn't installed.

For `preflight analyze`:

| Exit code | Description                                       |
| --------- | ------------------------------------------------- |
| 0         | Analysis finished, whatever the complexity values |
| 1         | The given path isn't a directory                  |
| 1         | `--explain` was given and the explanation failed  |

For `preflight hotspots`:

| Exit code | Description                                                       |
| --------- | ----------------------------------------------------------------- |
| 0         | Ranking finished, whatever the scores                             |
| 1         | The given path isn't a directory or its Git history can't be read |
| 1         | `--explain` was given and the explanation failed                  |

## Limitations

- `analyze` only reports numbers. It has no complexity thresholds, doesn't produce findings, and can't fail a build, so it isn't usable as a CI gate yet.
- `analyze` only takes a directory, not a single file.
- `hotspots` doesn't follow renames: commits made before a file was renamed aren't counted.
- `hotspots` always shows the top 10. The limit can't be configured.
- Complexity and function length are the only metrics so far. File size isn't measured yet.
- Radon doesn't score methods of classes defined inside a function. They show `-` for complexity and are left out of the `--explain` counts and function list.
- The `preflight` checks always run on `.` and `src`. Their paths can't be configured.
- There is no configuration file.

## Development

Install with the dev dependencies (see [Installation](#installation)), then run the tests:

```bash
pytest
```

Preflight can also be run on itself:

```bash
preflight
preflight analyze src/
preflight hotspots
```

## Roadmap

See [ROADMAP.md](ROADMAP.md) for what's done and where Preflight is heading.
