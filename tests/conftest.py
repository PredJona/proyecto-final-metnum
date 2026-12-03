"""La suite usa Qt fuera de pantalla y nunca abre puertos físicos."""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication


@pytest.fixture(scope="session")
def app():
    instance = QApplication.instance() or QApplication([])
    if os.name == "nt" and not QFontDatabase.families():
        fonts = Path(os.environ["WINDIR"]) / "Fonts"
        for filename in ("segoeui.ttf", "segoeuib.ttf"):
            QFontDatabase.addApplicationFont(str(fonts / filename))
        instance.setFont(QFont("Segoe UI"))
    return instance

