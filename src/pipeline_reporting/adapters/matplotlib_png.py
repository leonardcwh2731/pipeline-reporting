"""Rasterise the funnel SVG to PNG with matplotlib, for email clients that block inline SVG.

It replays our own SVG rather than redrawing the chart, so the PNG cannot drift from the SVG
(and therefore from the tiles). It understands exactly the elements `charts.py` emits:
<rect>, <path> made of straight M/L segments, and <text>. Anything else is a bug in the chart,
so it raises instead of silently dropping it from the email. Optional dependency.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

_NS = "{http://www.w3.org/2000/svg}"
_SUPPORTED = {"svg", "rect", "path", "text"}


def svg_to_png(svg: str, path: str, *, dpi: int = 150, background: str = "#ffffff") -> None:
    """Write `svg` (from `charts.py`) to a PNG file at `path`."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle

    root = ET.fromstring(svg)
    _, _, width, height = (float(v) for v in root.attrib["viewBox"].split())
    fig = plt.figure(figsize=(width / 100, height / 100), dpi=dpi)
    fig.patch.set_facecolor(background)  # opaque: email viewers show transparency badly
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)  # SVG y grows downwards
    ax.axis("off")
    for el in root.iter():
        tag = el.tag.replace(_NS, "")
        if tag not in _SUPPORTED:
            raise ValueError(f"unsupported SVG element: {tag}")
        a = el.attrib
        if tag == "rect":
            ax.add_patch(Rectangle((float(a["x"]), float(a["y"])), float(a["width"]),
                                   float(a["height"]), color=a.get("fill", "#000")))
        elif tag == "path":
            pts = [(float(x), float(y)) for x, y in re.findall(r"[ML]([\d.]+),([\d.]+)",
                                                                a["d"])]
            ax.add_patch(Polygon(pts, closed=True, color=a.get("fill", "#000"),
                                 alpha=float(a.get("opacity", 1))))
        elif tag == "text":
            ha = {"start": "left", "middle": "center", "end": "right"}[
                a.get("text-anchor", "start")]
            ax.text(float(a["x"]), float(a["y"]), el.text or "", ha=ha, va="baseline",
                    fontsize=float(a.get("font-size", 12)) * 0.75, color=a.get("fill", "#000"),
                    fontweight=a.get("font-weight", "normal"), family="sans-serif")
    fig.savefig(path, dpi=dpi, facecolor=background)
    plt.close(fig)
