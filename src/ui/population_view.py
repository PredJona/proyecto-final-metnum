"""Pictograma proporcional estable, con transición visual entre posiciones."""
import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

RED, GREEN = "#ff727c", "#50dbaf"


class PopulationView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.population = 1000
        self.infected = 10.0
        self.phase = 0.0
        self.setMinimumHeight(132)

    @property
    def symbols(self) -> int:
        return min(self.population, 240)

    def set_values(self, population: int, infected: float, phase: float) -> None:
        self.population, self.infected, self.phase = population, infected, phase
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        n = self.symbols
        red_count = math.floor(n * self.infected / self.population + 0.5)
        cols = max(1, min(n, round(math.sqrt(n * self.width() / max(self.height(), 1)))))
        rows = math.ceil(n / cols)
        dx, dy = self.width() / cols, self.height() / rows
        radius = min(4.2, min(dx, dy) * 0.26)
        # El orden de llenado uniforme evita agrupar casos en una zona ficticia.
        for j in range(n):
            is_red = ((j + 1) * red_count // n) != (j * red_count // n)
            x = (j % cols + 0.5 + 0.10 * math.sin(j + self.phase)) * dx
            y = (j // cols + 0.5 + 0.12 * math.cos(j * 0.7 + self.phase)) * dy
            painter.setBrush(QColor(RED if is_red else GREEN))
            painter.drawEllipse(QPointF(x, y), radius, radius)

