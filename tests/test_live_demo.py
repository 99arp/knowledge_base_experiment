from __future__ import annotations

from temporal_kg.demo.live_demo import run_live_demo


def test_live_demo_generates_html_and_trig(tmp_path) -> None:
    html_path = tmp_path / "live_demo.html"
    trig_path = tmp_path / "kg.trig"

    run_live_demo(
        html_output_path=html_path,
        trig_output_path=trig_path,
        iterations=3,
        step_delay_seconds=0.0,
    )

    html = html_path.read_text(encoding="utf-8")
    assert trig_path.exists()
    assert "Temporal KG Demo" in html
    assert "auto-refresh" in html
    assert "Incoming Signals" in html
