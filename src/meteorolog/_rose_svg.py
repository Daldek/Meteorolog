"""The wind rose drawn as SVG: one rose per table, the data's attribution under them.

:func:`rose_svg` draws the roses of a ``wind rose`` result as small multiples in one
picture: per direction sector a wedge whose length is the share of the observations in
it, stacked by speed class from the calm circle outwards, the same radial scale in
every rose, north up and clockwise, rings of equal shares and the four cardinal
spokes; the share of the calms is written in the centre. A legend of the classes and
the lines the providers' terms require (Nogat DEV-20.5) close the picture.

The look is Nogat's kit (``design/tokens.css``), its light theme: the surface, text and
line colours, the font stack (``--font-sans``), sizes of 10 to 15 px, Meteorolog's
mark and accent, and the classes in a sequential ramp from a pale blue (the kit's
``--info`` mixed with white) to ``--info`` and ``--info-ink``. The picture is a
function of its inputs alone, so the same result gives the same bytes on every
machine: no timestamps, no ids, coordinates rounded to two decimals, every text
escaped, Unix line ends.

Examples
--------
>>> panel = RosePanel("Period", (0.0, 90.0, 180.0, 270.0), 90.0,
...                   ((0.25, 0.25), (0.1, 0.0), (0.2, 0.1), (0.1, 0.0)), 0.0, 100)
>>> svg = rose_svg((panel,), class_bounds_m_per_s=(0.5, 5.0), title="Wind rose")
>>> svg.startswith("<svg") and svg.count("<path") - MARK_PATHS
6
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final
from xml.sax.saxutils import escape, quoteattr

__all__ = ["MARK_PATHS", "RosePanel", "class_colours", "rose_svg"]

FONT: Final = (
    'Lato, system-ui, -apple-system, "Segoe UI", Roboto, "Noto Sans", '
    '"DejaVu Sans", sans-serif'
)
"""The kit's sans-serif stack (``--font-sans``)."""
INK: Final = "#2b2b2b"
"""Text (``--text``)."""
INK_2: Final = "#4e4e4e"
"""Secondary text (``--text-2``)."""
INK_3: Final = "#6b6565"
"""Ticks and labels (``--text-3``)."""
LINE: Final = "#e5e5e5"
"""Rings and spokes (``--line``)."""
LINE_2: Final = "#d4cfcf"
"""The calm circle and the swatches' edges (``--line-2``)."""
PAPER: Final = "#ffffff"
"""The background (``--surface``)."""
ACCENT: Final = "#57760f"
"""Meteorolog's accent (``--tool-meteorolog``): the rule under the title."""
_INFO: Final = (0x1D, 0x4E, 0xD8)
"""The kit's ``--info``."""
_INFO_INK: Final = (0x1E, 0x40, 0xAF)
"""The kit's ``--info-ink``."""
_PALE: Final = 0.2
"""The share of ``--info`` in the first class's colour, the rest white."""
_INFO_AT: Final = 0.8
"""Where along the ramp the classes reach ``--info``; ``--info-ink`` ends it."""

_MARK: Final = (
    '<rect width="32" height="32" rx="6" fill="#0d1117"/>',
    '<g fill="none" stroke="#b1d45e" stroke-width="2.5" stroke-linecap="round" '
    'stroke-linejoin="round">',
    '<path d="M10 15.5h12a3.5 3.5 0 0 0 .4-7 5.5 5.5 0 0 0-10.5-1.2A4.2 4.2 0 0 0 '
    '10 15.5z"/>',
    '<path d="M12 18.5l-1 2M16.5 18.5l-1 2M21 18.5l-1 2"/>',
    '<path d="M4 24c1 .8 2 1.5 4 1.5s3-1.5 5-1.5 3 1.5 5 1.5 3-1.5 5-1.5 3 .7 4 1.5"/>',
    "</g>",
)
"""Meteorolog's mark (Nogat ``design/marks/meteorolog.svg``) on a 32 px grid."""
MARK_PATHS: Final = sum(part.count("<path") for part in _MARK)
"""The ``<path>`` elements of the mark, which every drawing holds once."""

_TITLE_SIZE: Final = 15.0
_SUBTITLE_SIZE: Final = 12.0
_LABEL_SIZE: Final = 11.0
_TICK_SIZE: Final = 10.0
_FOOTER_SIZE: Final = 10.0
_MARGIN: Final = 24.0
_MARK_SIZE: Final = 28.0
_RADIUS: Final = 105.0
_CALM_RADIUS: Final = 22.0
"""The calm circle in the centre of a rose, where the wedges start."""
_GAP: Final = 0.12
"""The share of a sector's angle left empty between two wedges."""
_MAX_COLUMNS: Final = 4
_NBSP: Final = "\u00a0"


def _number(value: float) -> str:
    """Format a coordinate: two decimals at most, no trailing zeros."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def _width(text: str, size: float) -> float:
    """Return the width of a text in pixels, a little more than it is.

    There are no font metrics here, so the width is estimated from the kinds of the
    characters of a typical sans-serif face.
    """
    total = 0.0
    for char in text:
        if char in " \u00a0.,:;'|!il":
            total += 0.32
        elif char in "mwMW":
            total += 0.9
        elif char.isupper() or char in "/%@#&_≥":
            total += 0.7
        else:
            total += 0.6
    return total * size


def _rows(text: str, width: float, size: float) -> list[str]:
    """Break a text into rows at most ``width`` wide, between words."""
    rows: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}" if current else word
        if current and _width(candidate, size) > width:
            rows.append(current)
            current = word
        else:
            current = candidate
    return [*rows, current] if current else rows


def _text(
    x: float,
    y: float,
    content: str,
    *,
    size: float = _LABEL_SIZE,
    fill: str = INK,
    anchor: str = "start",
    bold: bool = False,
    halo: bool = False,
) -> str:
    """Return a ``<text>`` element, its content escaped.

    A ``halo`` outlines the glyphs in the background colour under their fill, so a
    label stays legible over a wedge.
    """
    weight = ' font-weight="bold"' if bold else ""
    middle = f' text-anchor="{anchor}"' if anchor != "start" else ""
    outline = (
        f' stroke="{PAPER}" stroke-width="3" stroke-linejoin="round" '
        'paint-order="stroke"'
        if halo
        else ""
    )
    return (
        f'<text x="{_number(x)}" y="{_number(y)}" font-size="{_number(size)}" '
        f'fill="{fill}"{middle}{weight}{outline}>{escape(content)}</text>'
    )


def _hex(rgb: Sequence[float]) -> str:
    """Return ``#rrggbb`` of a colour's channels (0-255, rounded)."""
    return "#" + "".join(f"{round(channel):02x}" for channel in rgb)


def _mix(start: Sequence[float], end: Sequence[float], fraction: float) -> list[float]:
    return [a + (b - a) * fraction for a, b in zip(start, end, strict=True)]


def class_colours(count: int) -> tuple[str, ...]:
    """Return the colours of ``count`` speed classes, light to dark.

    Parameters
    ----------
    count : int
        Number of classes (at least 1).

    Returns
    -------
    tuple of str
        ``#rrggbb`` colours along the ramp from the kit's ``--info`` mixed with white
        through ``--info`` to ``--info-ink``; one class takes ``--info``.

    Examples
    --------
    >>> class_colours(1)
    ('#1d4ed8',)
    >>> class_colours(3)
    ('#d2dcf7', '#6183e4', '#1e40af')
    """
    if count == 1:
        return (_hex(_INFO),)
    pale = _mix((255.0, 255.0, 255.0), _INFO, _PALE)
    colours = []
    for index in range(count):
        position = index / (count - 1)
        if position <= _INFO_AT:
            rgb = _mix(pale, _INFO, position / _INFO_AT)
        else:
            rgb = _mix(_INFO, _INFO_INK, (position - _INFO_AT) / (1.0 - _INFO_AT))
        colours.append(_hex(rgb))
    return tuple(colours)


@dataclass(frozen=True)
class RosePanel:
    """One rose: the shares of its sectors by speed class.

    Attributes
    ----------
    title : str
        The table's name (``"Period"``, ``"2024"``, ``"DJF"``, ``"January"``).
    sector_centres : sequence of float
        The centre of each sector [degrees clockwise from north].
    sector_width : float
        The width of a sector [degrees].
    shares : sequence of sequence of float
        Per sector, per class, the share of the table's observations (0-1); the
        calms are in no sector.
    calm_share : float
        The share of the calms.
    total : int
        The observations counted, calms and variable winds included.
    variable_share : float
        The share of the winds without one direction; they are in no sector.
    """

    title: str
    sector_centres: Sequence[float]
    sector_width: float
    shares: Sequence[Sequence[float]]
    calm_share: float
    total: int
    variable_share: float = 0.0


def _nice_step(maximum: float) -> float:
    """Return a ring step (a share) giving three to five rings up to ``maximum``."""
    for step in (0.01, 0.02, 0.025, 0.05, 0.1, 0.2, 0.25):
        if maximum / step <= 5:
            return step
    return 0.5


def _point(cx: float, cy: float, radius: float, degrees: float) -> tuple[float, float]:
    """Return the point at a compass angle (clockwise from north) and a radius."""
    angle = math.radians(degrees)
    return cx + radius * math.sin(angle), cy - radius * math.cos(angle)


def _wedge(
    cx: float, cy: float, inner: float, outer: float, start: float, end: float
) -> str:
    """Return the path data of an annular sector between two compass angles."""
    x1, y1 = _point(cx, cy, outer, start)
    x2, y2 = _point(cx, cy, outer, end)
    x3, y3 = _point(cx, cy, inner, end)
    x4, y4 = _point(cx, cy, inner, start)
    large = 1 if end - start > 180.0 else 0
    return (
        f"M{_number(x1)},{_number(y1)} "
        f"A{_number(outer)},{_number(outer)} 0 {large} 1 {_number(x2)},{_number(y2)} "
        f"L{_number(x3)},{_number(y3)} "
        f"A{_number(inner)},{_number(inner)} 0 {large} 0 {_number(x4)},{_number(y4)} Z"
    )


def _percent(share: float) -> str:
    """Format a share as a percentage for a label: ``5 %``, ``2.5 %``."""
    text = f"{share * 100:.1f}".rstrip("0").rstrip(".")
    return f"{text}{_NBSP}%"


def _class_label(bounds: Sequence[float], index: int) -> str:
    """Return the label of a class: ``0.5–1.6`` or ``≥ 32.7``."""
    low = f"{bounds[index]:g}"
    if index + 1 < len(bounds):
        return f"{low}–{bounds[index + 1]:g}"
    return f"≥{_NBSP}{low}"


def _columns(count: int) -> int:
    """Return the columns of a grid of ``count`` panels."""
    if count in (5, 6, 9):
        return 3
    return min(count, _MAX_COLUMNS)


def _rose(
    panel: RosePanel,
    cx: float,
    cy: float,
    scale: float,
    step: float,
    colours: Sequence[str],
) -> list[str]:
    """Return the elements of one rose centred at (cx, cy)."""
    span = _RADIUS - _CALM_RADIUS
    elements: list[str] = []
    rings = max(1, math.floor(scale / step + 1e-9))
    for ring in range(1, rings + 1):
        r = _CALM_RADIUS + span * ring * step / scale
        elements.append(
            f'<circle cx="{_number(cx)}" cy="{_number(cy)}" r="{_number(r)}" '
            f'fill="none" stroke="{LINE}" stroke-width="1"/>'
        )
    for angle in (0.0, 90.0, 180.0, 270.0):
        x1, y1 = _point(cx, cy, _CALM_RADIUS, angle)
        x2, y2 = _point(cx, cy, _RADIUS, angle)
        elements.append(
            f'<line x1="{_number(x1)}" y1="{_number(y1)}" x2="{_number(x2)}" '
            f'y2="{_number(y2)}" stroke="{LINE}" stroke-width="1"/>'
        )
    half = panel.sector_width * (1.0 - _GAP) / 2.0
    for centre, shares in zip(panel.sector_centres, panel.shares, strict=True):
        cumulative = 0.0
        for index, share in enumerate(shares):
            if share <= 0.0:
                continue
            inner = _CALM_RADIUS + span * cumulative / scale
            cumulative += share
            outer = _CALM_RADIUS + span * cumulative / scale
            path = _wedge(cx, cy, inner, outer, centre - half, centre + half)
            elements.append(
                f'<path d="{path}" fill="{colours[index]}" stroke="{PAPER}" '
                'stroke-width="0.5"/>'
            )
    elements.append(
        f'<circle cx="{_number(cx)}" cy="{_number(cy)}" r="{_number(_CALM_RADIUS)}" '
        f'fill="{PAPER}" stroke="{LINE_2}" stroke-width="1"/>'
    )
    elements.append(
        _text(
            cx,
            cy + 3.5,
            _percent(panel.calm_share),
            size=_TICK_SIZE,
            fill=INK_2,
            anchor="middle",
        )
    )
    for ring in range(1, rings + 1):
        x, y = _point(cx, cy, _CALM_RADIUS + span * ring * step / scale, 22.5)
        elements.append(
            _text(
                x + 2, y, _percent(ring * step), size=_TICK_SIZE, fill=INK_3, halo=True
            )
        )
    for label, compass in (("N", 0.0), ("E", 90.0), ("S", 180.0), ("W", 270.0)):
        x, y = _point(cx, cy, _RADIUS + 12.0, compass)
        elements.append(
            _text(x, y + 4, label, size=_LABEL_SIZE, fill=INK_2, anchor="middle")
        )
    return elements


def _header(title: str, subtitle: str, width: float) -> tuple[list[str], float]:
    """Return the mark, the title and its subtitle rows, and the y below them."""
    scale = _number(_MARK_SIZE / 32.0)
    left = _MARGIN + _MARK_SIZE + 10.0
    elements = [
        f'<g transform="translate({_number(_MARGIN)},{_number(_MARGIN)}) '
        f'scale({scale})">',
        *_MARK,
        "</g>",
        _text(left, _MARGIN + 20.0, title, size=_TITLE_SIZE, bold=True),
    ]
    y = _MARGIN + _MARK_SIZE + 4.0
    elements.append(
        f'<rect x="{_number(_MARGIN)}" y="{_number(y)}" '
        f'width="{_number(width - 2 * _MARGIN)}" height="2" fill="{ACCENT}"/>'
    )
    y += 2.0
    for row in _rows(subtitle, width - 2 * _MARGIN, _SUBTITLE_SIZE):
        y += _SUBTITLE_SIZE * 1.45
        elements.append(_text(_MARGIN, y, row, size=_SUBTITLE_SIZE, fill=INK_2))
    return elements, y + 12.0


def _legend(
    bounds: Sequence[float], colours: Sequence[str], width: float, top: float
) -> tuple[list[str], float]:
    """Return the legend of the classes and the y of its last row."""
    elements = [
        _text(
            _MARGIN,
            top + _LABEL_SIZE,
            f"Speed [m/s]; the centre: calms (below{_NBSP}{bounds[0]:g}{_NBSP}m/s)",
            size=_LABEL_SIZE,
            fill=INK_2,
            bold=True,
        )
    ]
    x = _MARGIN
    y = top + _LABEL_SIZE + 10.0
    for index, colour in enumerate(colours):
        label = _class_label(bounds, index)
        item = 16.0 + _width(label, _TICK_SIZE) + 14.0
        if x + item > width - _MARGIN:
            x = _MARGIN
            y += 18.0
        elements.append(
            f'<rect x="{_number(x)}" y="{_number(y)}" width="12" height="12" '
            f'fill="{colour}" stroke="{LINE_2}" stroke-width="0.5"/>'
        )
        elements.append(_text(x + 16, y + 10, label, size=_TICK_SIZE, fill=INK_2))
        x += item
    return elements, y + 12.0


def _footer(lines: Sequence[str], width: float, top: float) -> tuple[list[str], float]:
    """Return the elements of the footer lines and the bottom they reach."""
    elements: list[str] = []
    step = _FOOTER_SIZE * 1.4
    y = top
    for line in lines:
        for row in _rows(line, width - 2 * _MARGIN, _FOOTER_SIZE):
            y += step
            elements.append(_text(_MARGIN, y, row, size=_FOOTER_SIZE, fill=INK_2))
    return elements, y


def rose_svg(
    panels: Sequence[RosePanel],
    *,
    class_bounds_m_per_s: Sequence[float],
    title: str,
    subtitle: str = "",
    footer: Sequence[str] = (),
) -> str:
    """Draw wind roses as SVG: one per table, the same scale and classes in each.

    Parameters
    ----------
    panels : sequence of RosePanel
        The roses, in reading order (rows of up to four).
    class_bounds_m_per_s : sequence of float
        The lower bound of each speed class [m/s], the first the calm threshold; the
        last class is open.
    title : str
        The drawing's title.
    subtitle : str, optional
        The line under it (the period, the sectors); the convention of the
        directions is added after it.
    footer : sequence of str, optional
        Lines drawn under the legend, each broken between words to the width: the
        attribution and terms lines of the data (DEV-20.5).

    Returns
    -------
    str
        An SVG document (UTF-8 text, Unix line ends, a final newline).

    Raises
    ------
    ValueError
        If there is no panel, or a panel's shares do not have one value per class.
    """
    if not panels:
        raise ValueError("a rose drawing needs at least one panel")
    bounds = tuple(class_bounds_m_per_s)
    if any(len(shares) != len(bounds) for p in panels for shares in p.shares):
        raise ValueError("every sector of a rose needs one share per speed class")
    colours = class_colours(len(bounds))
    columns = _columns(len(panels))
    rows = math.ceil(len(panels) / columns)
    cell_width = 2 * _RADIUS + 70.0
    cell_height = 2 * _RADIUS + 96.0
    width = max(2 * _MARGIN + columns * cell_width, 600.0)
    direction = "Directions: where the wind blows from, clockwise from north."
    header, top = _header(
        title, f"{subtitle}. {direction}" if subtitle else direction, width
    )
    maximum = max((sum(shares) for p in panels for shares in p.shares), default=0.0)
    step = _nice_step(max(maximum, 1e-9))
    scale = max(step * math.ceil(maximum / step - 1e-9), step)
    body = list(header)
    for index, panel in enumerate(panels):
        row, column = divmod(index, columns)
        left = (width - columns * cell_width) / 2.0 + column * cell_width
        cell_top = top + row * cell_height
        cx = left + cell_width / 2.0
        cy = cell_top + 54.0 + _RADIUS
        body.append(
            _text(
                cx,
                cell_top + 12,
                panel.title,
                size=_LABEL_SIZE,
                bold=True,
                anchor="middle",
            )
        )
        observed = f"n{_NBSP}={_NBSP}{panel.total}"
        if panel.variable_share:
            observed += f", variable direction{_NBSP}{_percent(panel.variable_share)}"
        body.append(
            _text(
                cx,
                cell_top + 25,
                observed,
                size=_TICK_SIZE,
                fill=INK_3,
                anchor="middle",
            )
        )
        body.extend(_rose(panel, cx, cy, scale, step, colours))
    legend, bottom = _legend(bounds, colours, width, top + rows * cell_height)
    body.extend(legend)
    lines, bottom = _footer(footer, width, bottom + 8.0)
    body.extend(lines)
    height = bottom + _MARGIN
    w, h = _number(width), _number(height)
    label = f"{title}: {len(panels)} rose(s) of wind speed and direction"
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label={quoteattr(label)} width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family={quoteattr(FONT)}>',
        f"<title>{escape(label)}</title>",
        f'<rect width="{w}" height="{h}" fill="{PAPER}"/>',
        *body,
        "</svg>",
    ]
    return "\n".join(parts) + "\n"
