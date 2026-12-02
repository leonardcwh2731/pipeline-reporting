from __future__ import annotations

from datetime import date

import pytest

from pipeline_reporting import charts
from pipeline_reporting import funnel as f
from pipeline_reporting.adapters.postmark import PostmarkSender
from pipeline_reporting.windows import Window


def test_postmark_payload_sends_stored_html_unchanged(monkeypatch):
    monkeypatch.setenv("POSTMARK_SERVER_TOKEN", "test-token")
    monkeypatch.setenv("POSTMARK_FROM_EMAIL", "reports@example.com")
    body = PostmarkSender().payload("founder@example.com", "Weekly", "<p>frozen</p>")
    assert body["HtmlBody"] == "<p>frozen</p>" and body["To"] == "founder@example.com"


def test_postmark_requires_env(monkeypatch):
    monkeypatch.delenv("POSTMARK_SERVER_TOKEN", raising=False)
    with pytest.raises(RuntimeError):
        PostmarkSender()


def test_png_replays_the_funnel_svg(tmp_path, mk):
    pytest.importorskip("matplotlib")
    from pipeline_reporting.adapters.matplotlib_png import svg_to_png

    cs = [mk(str(i), initial_sent=date(2026, 11, 3)) for i in range(4)]
    cs[0].first_reply_on = date(2026, 11, 5)
    svg = charts.funnel_svg(f.count_funnel(cs, Window("month", date(2026, 11, 1),
                                                      date(2026, 11, 30))), "month")
    out = tmp_path / "funnel.png"
    svg_to_png(svg, str(out))
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_png_refuses_elements_it_cannot_draw(tmp_path):
    pytest.importorskip("matplotlib")
    from pipeline_reporting.adapters.matplotlib_png import svg_to_png

    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
           '<circle cx="5" cy="5" r="2"/></svg>')
    with pytest.raises(ValueError):
        svg_to_png(svg, str(tmp_path / "x.png"))
