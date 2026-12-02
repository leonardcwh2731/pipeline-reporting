"""SVG charts drawn from the same counts dict the tiles come from.

Nothing here is hand-positioned. Every bar size is computed from a count, and every printed
number is taken from `build_tiles(counts, kind)`, so the chart cannot show a figure the tiles
do not.
"""
from __future__ import annotations

from html import escape
from typing import Dict, List, Sequence, Tuple

from . import funnel as f

W = 960
_COL_W = 96
_BAR_MAX_H = 200.0
_ZERO_H = 4.0      # a zero stage still draws a sliver so the column is visible
_MIN_H = 10.0      # a non-zero stage is never thinner than this
_TOP = 70.0

_COLOR = {
    f.SUGGESTED: "#8d9bb0", f.REACHED_OUT: "#3fa9d8", f.REPLIES: "#3455d1",
    f.MEETINGS: "#7b3fc4", f.REFERRALS: "#17a398", f.PROPOSAL: "#e0913a",
    f.CLOSED: "#2e9e5b",
}
_INK, _MUTED = "#1f2933", "#6b7684"


def _text(x: float, y: float, s: str, *, size: int = 13, weight: str = "normal",
          fill: str = _INK, anchor: str = "middle") -> str:
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="Arial, sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}">{escape(s)}</text>')


def chain_for(kind: str) -> List[Tuple[str, ...]]:
    """Columns of the funnel. A column with two keys is a fork drawn as two stacked bars."""
    chain: List[Tuple[str, ...]] = [(f.SUGGESTED,), (f.REACHED_OUT,), (f.REPLIES,),
                                    (f.MEETINGS,)]
    if kind in ("month", "quarter", "all_time"):
        chain.append((f.REFERRALS, f.PROPOSAL))
    if kind in ("quarter", "all_time"):
        chain.append((f.CLOSED,))
    return chain


def bar_height(count: float, scale_base: float) -> float:
    """Bar height for a count. Proportional to the largest stage, with visible minimums."""
    if count <= 0:
        return _ZERO_H
    if scale_base <= 0:
        return _MIN_H
    return max(_MIN_H, _BAR_MAX_H * count / scale_base)


def funnel_svg(counts: Dict[str, float], kind: str = "week") -> str:
    """A left-to-right funnel: one column per stage, joined by tapered necks.

    Returns "" when nothing was suggested and nothing happened, so callers show an empty state.
    """
    tiles = f.tiles_by_key(f.build_tiles(counts, kind))
    chain = chain_for(kind)
    base = max([counts.get(k, 0) for col in chain for k in col] + [0])
    if base <= 0:
        return ""

    cy = _TOP + _BAR_MAX_H / 2 + 30
    margin = 80  # room for centred captions on the first and last column
    gap = (W - 2 * margin - _COL_W * len(chain)) / max(1, len(chain) - 1)
    parts: List[str] = []
    prev_box = None  # (x_right, y_top, y_bottom)
    for i, col in enumerate(chain):
        x = margin + i * (_COL_W + gap)
        boxes = _column_boxes(col, counts, base, cy)
        for key, (y0, y1) in boxes:
            if prev_box is not None:
                px, py0, py1 = prev_box
                parts.append(
                    f'<path d="M{px:.1f},{py0:.1f} L{x:.1f},{y0:.1f} L{x:.1f},{y1:.1f} '
                    f'L{px:.1f},{py1:.1f} Z" fill="{_COLOR[key]}" opacity="0.18"/>')
            parts.append(f'<rect x="{x:.1f}" y="{y0:.1f}" width="{_COL_W}" '
                         f'height="{y1 - y0:.1f}" rx="4" fill="{_COLOR[key]}" '
                         f'data-stage="{key}"/>')
            parts.extend(_labels(tiles[key], x + _COL_W / 2, y0, y1))
        # The next column continues from this column's last box: Closed follows Proposal.
        _, (fy0, fy1) = boxes[-1]
        prev_box = (x + _COL_W, fy0, fy1)

    h = cy + _BAR_MAX_H / 2 + 90
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h:.0f}" '
            f'width="100%" role="img" aria-label="Pipeline funnel">{"".join(parts)}</svg>')


def _column_boxes(col: Sequence[str], counts: Dict[str, float], base: float,
                  cy: float) -> List[Tuple[str, Tuple[float, float]]]:
    if len(col) == 1:
        h = bar_height(counts.get(col[0], 0), base)
        return [(col[0], (cy - h / 2, cy + h / 2))]
    # Fork: two bars stacked, top and bottom of the centre line, same scale as the rest.
    top_h = bar_height(counts.get(col[0], 0), base)
    bot_h = bar_height(counts.get(col[1], 0), base)
    return [(col[0], (cy - 40 - top_h, cy - 40)), (col[1], (cy + 40, cy + 40 + bot_h))]


def _labels(tile: f.Tile, cx: float, y0: float, y1: float) -> List[str]:
    out = []
    label_y = y0 - 26
    out.append(_text(cx, label_y, tile.label, size=12, fill=_MUTED))
    out.append(_text(cx, label_y + 16, tile.value, size=15, weight="bold"))
    if tile.rate:
        out.append(_text(cx, y1 + 18, f"{tile.rate} {tile.caption}", size=11, fill=_MUTED))
    if tile.rate2 or tile.caption2:
        out.append(_text(cx, y1 + 33, f"{tile.rate2} {tile.caption2}".strip(), size=11,
                         fill=_MUTED))
    return out


# ── where the suggested contacts went ───────────────────────────────────────────────────
_SEGMENTS = ((f.COHORT_REACHED, "Reached Out", "#3fa9d8"),
             (f.PENDING, "Pending Initial Outreach", "#a9b4c6"),
             (f.AFTER_ACTIONS, "After Actions", "#c58a92"))
_SEG_MIN_W = 3.0


def segment_widths(counts: Dict[str, float], width: float) -> List[Tuple[str, float]]:
    """Widths for the 100% bar. Non-zero segments get a visible floor; zero ones get nothing.

    The floor is taken back from the widest segment so the bar always spans `width` exactly.
    """
    total = counts.get(f.SUGGESTED, 0)
    if total <= 0:
        return []
    raw = [(k, width * counts.get(k, 0) / total) for k, _, _ in _SEGMENTS
           if counts.get(k, 0) > 0]
    widths = [(k, max(_SEG_MIN_W, w)) for k, w in raw]
    excess = sum(w for _, w in widths) - width
    if excess and widths:
        i = max(range(len(widths)), key=lambda j: widths[j][1])
        widths[i] = (widths[i][0], widths[i][1] - excess)
    return widths


def stacked_bar_svg(counts: Dict[str, float]) -> str:
    """A 100% stacked bar of where this period's suggested contacts went.

    The three parts are mutually exclusive and sum to Suggested. Each segment carries its
    count and share, with its name directly underneath in the same colour (no legend).
    """
    total = counts.get(f.SUGGESTED, 0)
    widths = segment_widths(counts, W - 40)
    if not widths:
        return ""
    meta = {k: (name, color) for k, name, color in _SEGMENTS}
    parts = [_text(20, 24, f"Where the {int(total)} suggested contacts went", size=14,
                   weight="bold", anchor="start"),
             _text(20, 42, "This period's suggestions only. The Reached Out tile also counts "
                   "emails to contacts suggested earlier.", size=11, fill=_MUTED,
                   anchor="start")]
    x, y, h = 20.0, 56.0, 40.0
    for key, w in widths:
        name, color = meta[key]
        n = int(counts.get(key, 0))
        share = f.fmt_pct(f.pct(n, total))
        parts.append(f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" '
                     f'fill="{color}" data-segment="{key}"/>')
        cx = x + w / 2
        parts.append(_text(cx, y + h + 18, f"{n} · {share}", size=12, weight="bold",
                           fill=color))
        parts.append(_text(cx, y + h + 34, name, size=11, fill=color))
        x += w
    zero = [meta[k][0] for k, _, _ in _SEGMENTS if counts.get(k, 0) == 0]
    if zero:
        parts.append(_text(W - 20, 24, "0 in " + ", ".join(zero), size=11, fill=_MUTED,
                           anchor="end"))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} 142" width="100%" '
            f'role="img" aria-label="Where suggested contacts went">{"".join(parts)}</svg>')
