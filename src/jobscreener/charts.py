"""Interactive charts of the statistics. Each function returns a Plotly figure.

Their texts are in English, unless another function gives them: see english().
"""

from collections.abc import Callable, Iterable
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

# Upper limits in days of the groups of ages, with the keys of their names.
AGE_GROUPS = [
    ("age_month", 30),
    ("age_3_months", 91),
    ("age_6_months", 182),
    ("age_year", 365),
    ("age_more", None),
]
# The texts of the charts, with the values that each one needs.
TEXTS = {
    "skills": "Skills asked by the {count} relevant postings",
    "in_profile": "in the profile",
    "not_in_profile": "not in the profile",
    "companies": "Companies of the {count} relevant postings",
    "postings": "postings",
    "ages": "Age of the {count} relevant postings on {day}",
    "age_month": "up to 1 month",
    "age_3_months": "1-3 months",
    "age_6_months": "3-6 months",
    "age_year": "6-12 months",
    "age_more": "over a year",
    "salaries": "Yearly salary in {number} of the {count} relevant postings",
    "no_currency": "Currency not declared",
    "more": "and {count} more",
    "nothing": "nothing to show",
}
# A function that returns the text of a key of TEXTS, with its values in place.
Text = Callable[..., str]


def english(key: str, /, **values: object) -> str:
    """Return a text of the charts in English."""
    return TEXTS[key].format(**values)


def show(figure: go.Figure) -> None:
    """Show a chart in the notebook, without the button that would upload it."""
    figure.show(config=CONFIG)


def skills(matches: list[Match], profile: Profile, text: Text = english) -> go.Figure:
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
    figure = _figure(text("skills", count=len(matches)))
    groups = {text("in_profile"): (in_profile, BLUE), text("not_in_profile"): (others, ORANGE)}
    for name, (found, color) in groups.items():
        found = {key: group for key, group in found.items() if group}
        if found:
            shares = [len(group) / len(matches) for group in found.values()]
            figure.add_trace(_bars(name, found, shares, color, "%{x:.0%}", text))
    return _finish_bars(figure, len(in_profile | others), text)


def companies(matches: list[Match], text: Text = english) -> go.Figure:
    """Show the number of postings of each company."""
    found = {
        name: [match for match in matches if match.posting.company == name]
        for name, _ in analytics.companies(matches)
    }
    figure = _figure(text("companies", count=len(matches)))
    if found:
        counts = [len(group) for group in found.values()]
        figure.add_trace(_bars(text("postings"), found, counts, BLUE, "%{x}", text))
    return _finish_bars(figure, len(found), text)


def ages(matches: list[Match], day: date, text: Text = english) -> go.Figure:
    """Show how many postings were published in each period before a day."""
    found = {key: [] for key, _ in AGE_GROUPS}
    for match in matches:
        days = (day - match.posting.published).days
        key = next(key for key, limit in AGE_GROUPS if limit is None or days <= limit)
        found[key].append(match)
    figure = _figure(text("ages", count=len(matches), day=day))
    if matches:
        figure.add_trace(
            go.Bar(
                x=[text(key) for key in found],
                y=[len(group) for group in found.values()],
                width=0.3,
                marker={"color": BLUE, "cornerradius": 4},
                texttemplate="%{y}",
                textposition="outside",
                cliponaxis=False,
                customdata=[_titles(group, text) for group in found.values()],
                hovertemplate="<b>%{x}: %{y}</b><br>%{customdata}<extra></extra>",
            )
        )
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(visible=False)
    return _finish(figure, 360, text)


def salaries(matches: list[Match], text: Text = english) -> go.Figure:
    """Show the yearly salaries, with a panel for each currency and nothing converted."""
    groups = {}
    for item in analytics.salaries(matches):
        group = [match for match in matches if _is_yearly_in(match, item.currency)]
        groups[item.currency] = sorted(group, key=lambda match: _ends(match)[1])
    number = sum(len(group) for group in groups.values())
    title = text("salaries", number=number, count=len(matches))
    if not groups:
        return _finish(_figure(title), 0, text)

    # A panel needs room for its name and its axis too.
    heights = [len(group) * ROW + 2 * ROW for group in groups.values()]
    figure = make_subplots(
        rows=len(groups),
        row_heights=heights,
        vertical_spacing=min(0.12, 0.6 / len(groups)),
        subplot_titles=[currency or text("no_currency") for currency in groups],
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
    return _finish(figure, round(sum(heights) * 1.15) + 40, text)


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
    name: str,
    found: dict[str, list[Match]],
    values: list[float],
    color: str,
    label: str,
    text: Text,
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
        customdata=[[len(group), _titles(group, text)] for group in found.values()],
        hovertemplate=(
            f"<b>%{{y}}: %{{customdata[0]}} {escape(text('postings'))}</b><br>"
            "%{customdata[1]}<extra></extra>"
        ),
    )


def _finish_bars(figure: go.Figure, rows: int, text: Text) -> go.Figure:
    figure.update_layout(barmode="overlay", bargap=0.3)
    figure.update_xaxes(visible=False)
    # The largest at the top, whatever the color.
    figure.update_yaxes(categoryorder="total ascending", showgrid=False, ticks="")
    return _finish(figure, rows * ROW, text)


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


def _finish(figure: go.Figure, height: int, text: Text) -> go.Figure:
    figure.update_xaxes(gridcolor=GRID, zeroline=False, tickfont={"color": MUTED}, automargin=True)
    figure.update_yaxes(gridcolor=GRID, zeroline=False, tickfont={"color": INK}, automargin=True)
    figure.update_yaxes(ticklabelstandoff=6)
    if not figure.data:
        figure.add_annotation(text=text("nothing"), showarrow=False, font={"color": MUTED})
        figure.update_xaxes(visible=False)
        figure.update_yaxes(visible=False)
    return figure.update_layout(height=max(height, 80) + MARGIN["t"] + MARGIN["b"])


def _text(posting: Posting) -> str:
    return f"{posting.title}\n{posting.text}"


def _titles(matches: Iterable[Match], text: Text) -> str:
    """List the first postings. Plotly reads some HTML, so the titles are escaped."""
    titles = [escape(f"{match.posting.title} - {match.posting.company}") for match in matches]
    lines = titles[:TITLES_SHOWN]
    if len(titles) > TITLES_SHOWN:
        lines.append(escape(text("more", count=len(titles) - TITLES_SHOWN)))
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
