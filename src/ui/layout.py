"""Composición del escritorio y edición de las condiciones del experimento."""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QSpinBox, QStackedWidget, QTableView, QVBoxLayout, QWidget,
)

from src.config import DEFAULT_SPEED, Parameters
from src.ui.charts import Charts
from src.ui.population_view import PopulationView


def label(text: str, style: str = "") -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(style)
    return widget


def panel(style: str = "panel") -> tuple[QFrame, QVBoxLayout]:
    box = QFrame()
    box.setObjectName(style)
    layout = QVBoxLayout(box)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(8)
    return box, layout


class ParameterDialog(QDialog):
    FIELDS = (
        ("population", "Población total", 1, 1_000_000),
        ("initial", "Infectados iniciales", 0, 1_000_000),
        ("gamma", "Recuperación γ (1/día)", 0, 10),
        ("step", "Paso h (días)", 0.001, 100),
        ("duration", "Duración (días)", 0.001, 10000),
        ("beta_min", "Contagio mínimo (1/día)", 0, 10),
        ("beta_max", "Contagio máximo (1/día)", 0, 10),
    )

    def __init__(self, params: Parameters, parent: QWidget):
        super().__init__(parent)
        self.setWindowTitle("Parámetros del experimento")
        layout = QVBoxLayout(self)
        layout.addWidget(label("Condiciones iniciales", "section"))
        hint = label("Aplicar abre un experimento nuevo y conserva el CSV anterior.", "muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        form = QFormLayout()
        self.inputs = {}
        self.result_params = params
        for key, title, low, high in self.FIELDS:
            spin = QSpinBox() if key == "population" else QDoubleSpinBox()
            if isinstance(spin, QDoubleSpinBox):
                spin.setDecimals(4)
                spin.setSingleStep(0.01 if key != "duration" else 1)
            spin.setRange(low, high)
            spin.setValue(getattr(params, key))
            self.inputs[key] = spin
            form.addRow(title, spin)
        layout.addLayout(form)
        self.error = label("", "red")
        self.error.setWordWrap(True)
        layout.addWidget(self.error)
        buttons = QDialogButtonBox()
        buttons.addButton("Aplicar", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.apply)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def apply(self) -> None:
        try:
            self.result_params = Parameters(**{k: w.value() for k, w in self.inputs.items()})
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.accept()


class IterationTable(QAbstractTableModel):
    headers = ("n", "tₙ", "Iₙ", "k₁", "k₂", "k₃", "k₄", "Iₙ₊₁")

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.rows = ()

    def refresh(self, rows) -> None:
        self.beginResetModel()
        self.rows = tuple(reversed(rows))
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.headers)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and index.isValid():
            value = self.rows[index.row()][index.column()]
            return str(value) if index.column() == 0 else f"{value:.6g}"

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.headers[section]


class Console(QWidget):
    TITLES = ("Dinámica de propagación", "Señales del experimento", "Comparación numérica", "Iteraciones RK4")
    SUBTITLES = ("Simulación de la población a partir del índice de movilidad.",
                 "Adquisición física y tiempo del modelo en sus respectivas escalas.",
                 "Mismas condiciones iniciales y actividad fija en cada trayectoria.",
                 "Últimos 200 pasos. El CSV conserva el experimento completo.")

    def __init__(self):
        super().__init__()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        side, sidebar = panel("sidebar")
        side.setFixedWidth(200)
        sidebar.setContentsMargins(16, 24, 16, 22)
        sidebar.addWidget(label("UTP · Métodos Numéricos", "brandSmall"))
        sidebar.addWidget(label("Observatorio", "brand"))
        sidebar.addSpacing(26)
        self.pages = QStackedWidget()
        group = QButtonGroup(self)
        self.nav = []
        for idx, name in enumerate(("Panorama", "Movilidad y contagio", "Laboratorio numérico", "Tabla de iteraciones")):
            button = QPushButton(name)
            button.setObjectName("nav")
            button.setCheckable(True)
            group.addButton(button, idx)
            self.nav.append(button)
            sidebar.addWidget(button)
        group.idClicked.connect(self.navigate)
        self.nav[0].setChecked(True)
        sidebar.addStretch()
        sidebar.addWidget(label("ADQUISICIÓN", "eyebrow"))
        self.source = QComboBox()
        self.source.addItems(["Sensor real · USB", "Demostración"])
        sidebar.addWidget(self.source)
        self.connection = label("", "muted")
        self.connection.setWordWrap(True)
        sidebar.addWidget(self.connection)
        self.reconnect = QPushButton("Reconectar Arduino")
        sidebar.addWidget(self.reconnect)
        sidebar.addSpacing(18)
        self.settings = QPushButton("Parámetros")
        self.export = QPushButton("Exportar resultados")
        sidebar.addWidget(self.settings)
        sidebar.addWidget(self.export)
        outer.addWidget(side)

        body = QVBoxLayout()
        body.setContentsMargins(24, 21, 24, 16)
        body.setSpacing(14)
        outer.addLayout(body, 1)
        header = QHBoxLayout()
        titles = QVBoxLayout()
        self.title = label(self.TITLES[0], "title")
        self.subtitle = label(self.SUBTITLES[0], "muted")
        titles.addWidget(self.title)
        titles.addWidget(self.subtitle)
        header.addLayout(titles, 1)
        self.source_badge = label("", "sourceBadge")
        header.addWidget(self.source_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        body.addLayout(header)
        body.addWidget(self.pages, 1)

        self.charts = Charts()
        self.metric = {}
        self.note = {}
        view = QWidget()
        grid = QGridLayout(view)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        for col, (key, caption, color) in enumerate((
                ("i", "Infectados activos", "red"), ("s", "No infectados", "green"),
                ("m", "Índice de actividad", "yellow"), ("b", "Tasa de contagio β", "cyan"))):
            card, layout = panel()
            layout.addWidget(label(caption, "cardTitle"))
            self.metric[key] = label("—", "metric")
            self.metric[key].setProperty("tone", color)
            self.note[key] = label("", "muted")
            layout.addWidget(self.metric[key])
            layout.addWidget(self.note[key])
            grid.addWidget(card, 0, col)
            grid.setColumnStretch(col, 1)
        evolution, chart_box = panel()
        chart_box.setContentsMargins(6, 8, 6, 6)
        chart_box.addWidget(self.charts.infected)
        grid.addWidget(evolution, 1, 0, 1, 2)
        pop, poplayout = panel()
        poplayout.addWidget(label("Distribución de la población", "section"))
        self.population = PopulationView()
        poplayout.addWidget(self.population, 1)
        poplayout.addWidget(label('<span style="color:#50dbaf">●</span> No infectados'
                                  '　 <span style="color:#ff727c">●</span> Infectados', "muted"))
        self.symbols = label("", "muted")
        self.symbols.setWordWrap(True)
        poplayout.addWidget(self.symbols)
        grid.addWidget(pop, 1, 2, 1, 2)
        grid.setRowStretch(1, 1)
        self.state_line = label("", "stateLine")
        self.state_line.setWordWrap(True)
        grid.addWidget(self.state_line, 2, 0, 1, 4)
        self.pages.addWidget(view)

        for plots in ((self.charts.activity, self.charts.beta),
                      (self.charts.validation, self.charts.scenarios)):
            page, layout = panel()
            for plot in plots:
                layout.addWidget(plot, 1)
            if plots[0] is self.charts.validation:
                self.error_label = label("Calculando la referencia…", "muted")
                layout.addWidget(self.error_label)
            self.pages.addWidget(page)
        self.table = QTableView()
        self.iterations = IterationTable(self.table)
        self.table.setModel(self.iterations)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.pages.addWidget(self.table)
        strip, strip_layout = panel("controlStrip")
        strip_layout.setContentsMargins(14, 9, 14, 9)
        controls = QHBoxLayout()
        self.start = QPushButton("Iniciar")
        self.start.setObjectName("primary")
        self.reset = QPushButton("Reiniciar")
        self.speed = QComboBox()
        for value in (0.1, 0.25, DEFAULT_SPEED, 1.0, 2.0, 5.0):
            self.speed.addItem(f"{value:g} días/s", value)
        self.speed.setCurrentIndex(2)
        self.speed.setToolTip("Días simulados por segundo real de integración")
        for w in (self.start, self.reset, self.speed):
            controls.addWidget(w)
        controls.addStretch()
        self.clock = label("", "clock")
        controls.addWidget(self.clock)
        strip_layout.addLayout(controls)
        body.addWidget(strip)
        self.notice = label("", "muted")
        self.notice.setWordWrap(True)
        body.addWidget(self.notice)

    def navigate(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        self.title.setText(self.TITLES[index])
        self.subtitle.setText(self.SUBTITLES[index])

