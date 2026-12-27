"""Build the folder of the desktop app in dist/, with PyInstaller. Only CI runs it.

It uses the command of NiceGUI, which adds the files of NiceGUI. The package is added whole
too: its texts, its zones and its fonts are read as files, and its version from its metadata.
"""

import os
import subprocess
import sys
from pathlib import Path

import jobscreener

ROOT = Path(__file__).resolve().parents[1]
NAME = "jobScreener"


def main() -> int:
    package = Path(jobscreener.__file__).parent
    (metadata,) = package.parent.glob("jobscreener-*.dist-info")
    command = [
        sys.executable,
        "-m",
        "nicegui.scripts.pack",
        *("--name", NAME),
        "--windowed",
        "--onedir",
        "--clean",
        "--noconfirm",
        *("--add-data", f"{package}{os.pathsep}jobscreener"),
        *("--add-data", f"{metadata}{os.pathsep}{metadata.name}"),
        str(ROOT / "packaging" / "jobscreener_app.py"),
    ]
    subprocess.run(command, check=False, cwd=ROOT)
    # The command of NiceGUI does not tell if PyInstaller failed.
    executable = ROOT / "dist" / NAME / f"{NAME}.exe"
    if not executable.exists():
        print(f"{executable} was not built")
        return 1
    size = sum(file.stat().st_size for file in executable.parent.rglob("*") if file.is_file())
    print(f"{executable.parent}: {size / 1_000_000:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
