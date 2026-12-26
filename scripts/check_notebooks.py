"""Check that no notebook holds results: they must never reach the repository.

The filter of nbstripout removes them at every commit, but it has to be enabled by hand
in each clone (see README.md). This check finds the notebooks that escaped it.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find_results(notebook: Path) -> list[str]:
    """Return the parts of a notebook that hold results."""
    content = json.loads(notebook.read_text(encoding="utf-8"))
    found = [
        f"cell {position}"
        for position, cell in enumerate(content["cells"], start=1)
        if cell["cell_type"] == "code"
        and (cell.get("outputs") or cell.get("execution_count") is not None)
    ]
    # The values written in a form, such as the profile.
    if "widgets" in content["metadata"]:
        found.append("state of the widgets")
    return found


def main() -> int:
    notebooks = sorted((ROOT / "notebooks").rglob("*.ipynb"))
    failed = False
    for notebook in notebooks:
        name = notebook.relative_to(ROOT).as_posix()
        try:
            found = find_results(notebook)
        except (ValueError, KeyError, TypeError) as error:
            print(f"{name}: not a valid notebook ({error!r})")
            failed = True
            continue
        if found:
            print(f"{name}: results in {', '.join(found)}")
            failed = True
    print(f"{len(notebooks)} notebooks checked")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
