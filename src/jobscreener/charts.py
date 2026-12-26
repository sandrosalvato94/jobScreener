"""Interactive charts of the statistics. Each function returns a Plotly figure."""

from collections.abc import Iterable
from datetime import date
from html import escape

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from jobscreener import analytics
from jobscreener.matching import Match
from jobscreener.model import Posting
from jobscreener.profile import Profile
from jobscreener.salaries import describe
from jobscreener.words import contains

# The two colors stay distinct also for color-blind readers.
BLUE, ORANGE = "#257de0", "#f47230"
SURFACE, INK, MUTED, GRID = "#ffffff", "#191919", "#666666", "#e4e4e4"
ROW = 28  # pixels for each horizontal bar or line
MARGIN = {"l": 10, "r": 50, "t": 90, "b": 40}
TITLES_SHOWN = 8  # postings listed when the mouse is on a bar
LABEL_LENGTH = 48

# Without these options the toolbar has a button that uploads the chart to Plotly Cloud.
CONFIG = {"showSendToCloud": False, "plotlyServerURL": "", "displaylogo": False}

# Upper limits in days of the groups of ages.
AGE_GROUPS = [
    ("up to 1 month", 30),
    ("1-3 months", 91),
    ("3-6 months", 182),
    ("6-12 months", 365),
    ("over a year", None),
]


def show(figure: go.Figure) -> None:
    """Show a chart in the notebook, without the button that would upload it."""
    figure.show(config=CONFIG)


def skills(matches: list[Match], profile: Profile) -> go.Figure:
    """Show the part of the postings that asks for each skill or word."""
    in_profile = {
        name: [match for match in matches if name in match.found]
        for name, _ in analytics.profile_skills(matches, profile)
    }
    others = {
        word: [match for match in matches if contains(_text(match.posting), word)]
        for word, _ in analytics.other_words(matches, profile)
        if word not in in_profile
    }
    title = f"Skills asked by the {len(matches)} relevant postings"
    figure = _figure(title)
    groups = {"in the profile": (in_profile, BLUE), "not in the profile": (others, ORANGE)}
    for name, (found, color) in groups.items():
        found = {key: group for key, group in found.items() if group}
        if found:
            shares = [len(group) / len(matches) for group in found.values()]
            figure.add_trace(_bars(name, found, shares, color, "%{x:.0%}"))
    return _finish_bars(figure, len(in_profile | others))


def companies(matches: list[Match]) -> go.Figure:
    """Show the number of postings of each company."""
    found = {
        name: [match for match in matches if match.posting.company == name]
        for name, _ in analytics.companies(matches)
    }
    figure = _figure(f"Companies of the {len(matches)} relevant postings")
    if found:
        counts = [len(group) for group in found.values()]
        figure.add_trace(_bars("postings", found, counts, BLUE, "%{x}"))
    return _finish_bars(figure, len(found))


def ages(matches: list[Match], day: date) -> go.Figure:
    """Show how many postings were published in each period before a day."""
    found = {name: [] for name, _ in AGE_GROUPS}
    for match in matches:
        days = (day - match.posting.published).days
        name = next(name for name, limit in AGE_GROUPS if limit is None or days <= limit)
        found[name].append(match)
    figure = _figure(f"Age of the {len(matches)} relevant postings on {day}")
    if matches:
        figure.add_trace(
            go.Bar(
                x=list(found),
                y=[len(group) for group in found.values()],
                width=0.3,
                marker={"color": BLUE, "cornerradius": 4},
                texttemplate="%{y}",
                textposition="outside",
                cliponaxis=False,
                customdata=[_titles(group) for group in found.values()],
                hovertemplate="<b>%{x}: %{y}</b><br>%{customdata}<extra></extra>",
            )
        )
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(visible=False)
    return _finish(figure, 360)


def salaries(matches: list[Match]) -> go.Figure:
    """Show the yearly salaries, with a panel for each currency and nothing converted."""
    groups = {}
    for item in analytics.salaries(matches):
        group = [match for match in matches if _is_yearly_in(match, item.currency)]
        groups[item.currency] = sorted(group, key=lambda match: _ends(match)[1])
    number = sum(len(group) for group in groups.values())
    title = f"Yearly salary in {number} of the {len(matches)} relevant postings"
    if not groups:
        return _finish(_figure(title), 0)

    # A panel needs room for its name and its axis too.
    heights = [len(group) * ROW + 2 * ROW for group in groups.values()]
    figure = make_subplots(
        rows=len(groups),
        row_heights=heights,
        vertical_spacing=min(0.12, 0.6 / len(groups)),
        subplot_titles=[currency or "Currency not declared" for currency in groups],
    )
    for row, group in enumerate(groups.values(), start=1):
        for position, match in enumerate(group):
            figure.add_trace(_salary_line(match, position), row=row, col=1)
        labels = [_label(match.posting) for match in group]
        figure.update_yaxes(
            tickvals=list(range(len(group))),
            ticktext=labels,
            range=[-0.7, len(group) - 0.3],
            showgrid=False,
            row=row,
            col=1,
        )
    figure.update_annotations(x=0, xanchor="left", font={"size": 13, "color": INK})
    figure.update_xaxes(tickformat=",.0f", rangemode="tozero", nticks=6)
    _style(figure, title)
    return _finish(figure, round(sum(heights) * 1.15) + 40)


def _salary_line(match: Match, position: int) -> go.Scatter:
    posting = match.posting
    return go.Scatter(
        x=_ends(match),
        y=[position, position],
        mode="lines+markers",
        line={"color": BLUE, "width": 2},
        marker={"size": 10, "color": BLUE, "line": {"color": SURFACE, "width": 2}},
        showlegend=False,
        hovertemplate=(
            f"<b>{escape(posting.title)}</b><br>{escape(posting.company)}<br>"
            f"{_wrap(describe(posting.salary))}<extra></extra>"
        ),
    )


def _is_yearly_in(match: Match, currency: str | None) -> bool:
    return any(item.currency == currency for item in analytics.salaries([match]))


def _ends(match: Match) -> tuple[float, float]:
    salary = match.posting.salary
    known = [value for value in (salary.minimum, salary.maximum) if value is not None]
    return known[0], known[-1]


def _bars(
    name: str, found: dict[str, list[Match]], values: list[float], color: str, label: str
) -> go.Bar:
    return go.Bar(
        name=name,
        x=values,
        y=[escape(key) for key in found],
        orientation="h",
        marker={"color": color, "cornerradius": 4},
        texttemplate=label,
        textposition="outside",
        cliponaxis=False,
        customdata=[[len(group), _titles(group)] for group in found.values()],
        hovertemplate="<b>%{y}: %{customdata[0]} postings</b><br>%{customdata[1]}<extra></extra>",
    )


def _finish_bars(figure: go.Figure, rows: int) -> go.Figure:
    figure.update_layout(barmode="overlay", bargap=0.3)
    figure.update_xaxes(visible=False)
    # The largest at the top, whatever the color.
    figure.update_yaxes(categoryorder="total ascending", showgrid=False, ticks="")
    return _finish(figure, rows * ROW)


def _figure(title: str) -> go.Figure:
    return _style(go.Figure(), title)


def _style(figure: go.Figure, title: str) -> go.Figure:
    return figure.update_layout(
        title={"text": title, "x": 0, "xref": "container", "pad": {"l": 12}},
        template="plotly_white",
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font={"color": INK, "size": 13},
        legend={"orientation": "h", "x": 0, "y": 1, "yanchor": "bottom"},
        hoverlabel={"align": "left", "bgcolor": SURFACE, "font": {"color": INK}},
        margin=MARGIN,
    )


def _finish(figure: go.Figure, height: int) -> go.Figure:
    figure.update_xaxes(gridcolor=GRID, zeroline=False, tickfont={"color": MUTED}, automargin=True)
    figure.update_yaxes(gridcolor=GRID, zeroline=False, tickfont={"color": INK}, automargin=True)
    figure.update_yaxes(ticklabelstandoff=6)
    if not figure.data:
        figure.add_annotation(text="nothing to show", showarrow=False, font={"color": MUTED})
        figure.update_xaxes(visible=False)
        figure.update_yaxes(visible=False)
    return figure.update_layout(height=max(height, 80) + MARGIN["t"] + MARGIN["b"])


def _text(posting: Posting) -> str:
    return f"{posting.title}\n{posting.text}"


def _titles(matches: Iterable[Match]) -> str:
    """List the first postings. Plotly reads some HTML, so the titles are escaped."""
    titles = [escape(f"{match.posting.title} - {match.posting.company}") for match in matches]
    lines = titles[:TITLES_SHOWN]
    if len(titles) > TITLES_SHOWN:
        lines.append(f"and {len(titles) - TITLES_SHOWN} more")
    return "<br>".join(lines)


def _label(posting: Posting) -> str:
    title = posting.title
    if len(title) > LABEL_LENGTH:
        title = f"{title[: LABEL_LENGTH - 1].rstrip()}…"
    return escape(f"{title} - {posting.company}")


def _wrap(text: str, width: int = 70) -> str:
    lines = [""]
    for word in text.split():
        if len(lines[-1]) + len(word) >= width:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return "<br>".join(escape(line) for line in lines)
