"""Start the app: python -m jobscreener.app."""

from nicegui import app, ui
from starlette.middleware.trustedhost import TrustedHostMiddleware

from jobscreener.app.settings import settings_file
from jobscreener.app.window import show_window

HOST = "127.0.0.1"  # never reachable from other computers


def main(*, native: bool = True, port: int | None = None) -> None:
    """Open the window, or only serve its content on a port when native is False."""
    # A web site cannot reach the app by giving its own name to this address.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"])
    ui.run(
        lambda: show_window(settings_file()),
        host=HOST,
        port=port,
        title="jobScreener",
        native=native,
        window_size=(1100, 700) if native else None,  # it fits a laptop screen
        reload=False,
        show=False,
        show_welcome_message=False,
    )


if __name__ == "__main__":
    main()
