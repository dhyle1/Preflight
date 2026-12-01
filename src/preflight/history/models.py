from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Hotspot:
    path: Path
    commits: int
    complexity: int

    @property
    def score(self) -> int:
        return self.commits * self.complexity
