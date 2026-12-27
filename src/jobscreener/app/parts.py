"""Parts used by more than one page."""

import os
import sys
import webbrowser
from collections.abc import Callable
from pathlib import Path

from nicegui import ui


def title(text: str) -> None:
    """Show the title of a page."""
    ui.label(text).classes("text-2xl font-bold")


def section(text: str, help_text: str) -> None:
    """Show the title of a part of a page, with what to do there."""
    ui.label(text).classes("text-lg font-bold pt-4")
    ui.label(help_text).classes("text-gray-600")


def count(text: Callable[..., str], postings: int) -> str:
    """Return a number of postings in words."""
    return text("postings_one" if postings == 1 else "postings_many", count=postings)


def open_file(path: Path) -> None:
    """Open a file with the program that the system uses for it, or raise an OSError."""
    if sys.platform == "win32":
        os.startfile(path)
    else:
        webbrowser.open(path.as_uri())


async def may_leave(text: Callable[..., str]) -> bool:
    """Ask if the changes not saved yet can be lost."""
    with ui.dialog().props("persistent") as dialog, ui.card().classes("p-6 gap-4"):
        ui.label(text("unsaved_title")).classes("text-lg font-bold")
        ui.label(text("unsaved_help"))
        with ui.row().classes("w-full justify-end"):
            ui.button(text("unsaved_stay"), on_click=lambda: dialog.submit(False)).props("flat")
            ui.button(text("unsaved_leave"), on_click=lambda: dialog.submit(True))
    answer = await dialog
    dialog.delete()
    return bool(answer)
