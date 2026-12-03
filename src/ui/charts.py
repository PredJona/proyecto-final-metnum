"""Curvas de telemetría y comparaciones controladas del laboratorio."""
from pathlib import Path
from threading import Event

import numpy as np
import pyqtgraph as pg
from pyqtgraph.exporters import ImageExporter
from PySide6.QtCore import QObject, QRunnable, Signal, Qt

from src.config import Parameters, SCENARIOS
from src.core.epidemiology import analytical
from src.core.simulation import Simulation

CYAN, RED, GREEN, YELLOW, VIOLET = "#64dcee", "#ff727c", "#50dbaf", "#f8cc6a", "#b3a1ff"
PLOT_BG = "#101e30"


def make_plot(title: str, units: str, axis: str, legend: bool = False) -> pg.PlotWidget:
    plot = pg.PlotWidget(background=PLOT_BG)
    plot.setTitle(title, color="#e8f0fa", size="12pt")
    plot.setLabel("left", units)
    plot.setLabel("bottom", axis)
    plot.showGrid(x=True, y=True, alpha=0.15)
    plot.setMenuEnabled(False)
    plot.getPlotItem().hideButtons()
    for side in ("bottom", "left"):
        plot.getAxis(side).enableAutoSIPrefix(False)
        plot.getAxis(side).setPen("#39506a")
        plot.getAxis(side).setTextPen("#adbed2")
    if legend:
        plot.addLegend(offset=(64, 8), labelTextColor="#e8f0fa", brush=pg.mkBrush(16, 30, 48, 215))
    return plot


def trace(plot: pg.PlotWidget, color: str, name: str = "", dashed: bool = False):
    pen = pg.mkPen(color, width=2, style=Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine)
    curve = plot.plot([], [], pen=pen, name=name or None)
    return curve


class Charts:
    def __init__(self):
        self.infected = make_plot("Evolución de infectados activos", "Personas", "Tiempo simulado (días)")
        self.activity = make_plot("Actividad del PIR · últimos 180 s", "Índice M", "Tiempo real (s)")
        self.beta = make_plot("Tasa de contagio aplicada", "β (1/día)", "Tiempo simulado (días)")
        self.validation = make_plot("RK4 y solución analítica · M = 0.50", "Personas", "Tiempo simulado (días)", True)
        self.scenarios = make_plot("Escenarios de actividad constante", "Personas", "Tiempo simulado (días)", True)
        self.i_curve = trace(self.infected, RED)
        self.i_curve.setFillLevel(0)
        self.i_curve.setBrush(pg.mkBrush(255, 114, 124, 22))
        self.m_curve = trace(self.activity, YELLOW)
        self.b_curve = trace(self.beta, CYAN)
        self.activity.setYRange(-0.03, 1.03, padding=0)
        self.exact = trace(self.validation, CYAN, "Analítica")
        self.numeric = self.validation.plot([], [], pen=None, symbol="o", symbolSize=6,
                                            symbolPen=RED, symbolBrush=PLOT_BG, name="RK4")
        self.scenario_curves = {name: trace(self.scenarios, color, f"{name} · M={m:.1f}")
                                for (name, m), color in zip(SCENARIOS.items(), (GREEN, YELLOW, RED))}

    def show_reference(self, data: dict) -> None:
        self.exact.setData(data["time"], data["exact"])
        ids = np.unique(np.linspace(0, len(data["time"]) - 1, min(36, len(data["time"])), dtype=int))
        self.numeric.setData(data["time"][ids], data["Media"][ids])
        for name, curve in self.scenario_curves.items():
            curve.setData(data["time"], data[name])

    def export(self, folder: Path, elapsed: list[float], activity: list[float]) -> None:
        # El monitor sigue adquiriendo después del experimento; el informe usa
        # exclusivamente las ventanas que alimentaron sus pasos de integración.
        recorded = make_plot("Actividad utilizada por RK4", "Índice M", "Tiempo real de sesión (s)")
        recorded.setYRange(-0.03, 1.03, padding=0)
        recorded.plot(elapsed, activity, pen=None, symbol="o", symbolSize=4,
                      symbolPen=None, symbolBrush=YELLOW)
        plots = {"infectados": self.infected, "actividad": recorded, "beta": self.beta,
                 "validacion": self.validation, "escenarios": self.scenarios}
        for name, widget in plots.items():
            # Una página de pestaña oculta puede no haber recibido su primer resize.
            if not widget.isVisible():
                widget.resize(900, 420)
                widget.getPlotItem().setGeometry(0, 0, 898, 418)
            widget.getViewBox().updateAutoRange()
            exporter = ImageExporter(widget.getPlotItem())
            exporter.parameters()["width"] = 2400
            if not exporter.export(str(folder / f"{name}.png")):
                raise OSError(f"No se pudo escribir {name}.png.")


class ReferenceSignals(QObject):
    done = Signal(object)
    failed = Signal(str)


class ReferenceJob(QRunnable):
    """Calcula escenarios fuera del hilo gráfico; conserva hasta ~800 puntos/curva."""
    def __init__(self, params: Parameters):
        super().__init__()
        self.params = params
        self.signals = ReferenceSignals()
        self.cancel = Event()

    def run(self) -> None:
        try:
            p = self.params
            data = {"time": [0.0], "exact": [p.initial], "error": 0.0}
            for name, m in SCENARIOS.items():
                sim = Simulation(p)
                values = [p.initial]
                stride = max(1, (p.steps + 799) // 800)
                while not sim.finished:
                    if self.cancel.is_set():
                        return
                    beta, step = sim.advance(m)
                    keep = sim.iteration % stride == 0 or sim.finished
                    if name == "Media":
                        exact = analytical(sim.day, p.initial, p.population, beta, p.gamma)
                        data["error"] = max(data["error"], abs(exact - step.after))
                        if keep:
                            data["time"].append(sim.day)
                            data["exact"].append(exact)
                    if keep:
                        values.append(step.after)
                data[name] = values
            self.signals.done.emit({k: np.asarray(v) if isinstance(v, list) else v
                                    for k, v in data.items()})
        except (ValueError, ArithmeticError) as exc:
            self.signals.failed.emit(str(exc))

