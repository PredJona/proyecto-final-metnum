"""Punto de entrada del escritorio dentro del entorno virtual."""
import argparse
import json
import logging
import sys
from datetime import datetime

from PySide6.QtWidgets import QApplication

from src.ui.dashboard import Dashboard


class JsonLog(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps({"time": datetime.now().astimezone().isoformat(),
                           "level": record.levelname, "module": record.name,
                           "event": record.getMessage(), "detail": getattr(record, "detail", "")},
                          ensure_ascii=False)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--port")
    parser.add_argument("--device-id")
    args = parser.parse_args()
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLog())
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    app = QApplication([sys.argv[0]])
    app.setApplicationName("Observatorio de movilidad")
    window = Dashboard(args.demo, args.port, args.device_id)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

