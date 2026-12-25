"""Check that no notebook holds results: they must never reach the repository.

The filter of nbstripout removes them at every commit, but it has to be enabled by hand
in each clone (see README.md). This check finds the notebooks that escaped it.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def cells_with_results(notebook: Path) -> list[int]:
    """Return the positions, from 1, of the code cells that hold results."""
    cells = json.loads(notebook.read_text(encoding="utf-8"))["cells"]
    return [
        position
        for position, cell in enumerate(cells, start=1)
        if cell["cell_type"] == "code"
        and (cell.get("outputs") or cell.get("execution_count") is not None)
    ]


def main() -> int:
    notebooks = sorted((ROOT / "notebooks").rglob("*.ipynb"))
    failed = False
    for notebook in notebooks:
        name = notebook.relative_to(ROOT).as_posix()
        try:
            positions = cells_with_results(notebook)
        except (ValueError, KeyError, TypeError) as error:
            print(f"{name}: not a valid notebook ({error!r})")
            failed = True
            continue
        if positions:
            print(f"{name}: results in the cells {', '.join(map(str, positions))}")
            failed = True
    print(f"{len(notebooks)} notebooks checked")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
