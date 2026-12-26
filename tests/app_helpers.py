"""A simulated user of the app, without a window or a browser."""

import asyncio

from nicegui import ui
from nicegui.testing import user_simulation

from jobscreener.app.texts import text
from jobscreener.app.window import show_window


def t(key, **values):
    """Return a text of the app in Italian, the language of the tests."""
    return text("it", key, **values)


def use(data, steps, page="profile"):
    """Open a page of the app and run the steps, a function that receives the user."""

    async def run():
        async with user_simulation(lambda: show_window(data.parent / "settings.json")) as user:
            await user.open("/")
            if page != "home":
                click(user, t(page))
                await user.should_see(t(f"{page}_help"))
            await steps(user)

    asyncio.run(run())


def marked(user, marker, position=0):
    """Return one of the elements with a marker, in the order of the page."""
    return sorted(user.find(marker=marker).elements, key=lambda element: element.id)[position]


def put(user, marker, value, position=0):
    """Write a value in one of the elements with a marker."""
    with user:
        marked(user, marker, position).value = value


def click(user, content):
    """Press the button with a text."""
    user.find(kind=ui.button, content=content).click()


async def until(condition):
    """Wait for what the app does after an answer of the user."""
    for _ in range(100):
        if condition():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("the condition never became true")
