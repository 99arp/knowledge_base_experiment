from __future__ import annotations

from temporal_kg.service.main import run_service


def main() -> None:
    run_service(enable_live_monitor=True, sleep_seconds=1.0)


if __name__ == "__main__":
    main()
