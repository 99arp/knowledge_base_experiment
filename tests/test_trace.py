from __future__ import annotations

from temporal_kg.service.trace import run_trace


def test_trace_runs_and_serializes_output(tmp_path, capsys) -> None:
    output_path = tmp_path / "trace.trig"

    run_trace(output_path=output_path, iterations=4)

    captured = capsys.readouterr().out
    assert "Pipeline trace" in captured
    assert "signals:" in captured
    assert "formula outputs:" in captured
    assert "event graph snapshot:" in captured
    assert output_path.exists()
