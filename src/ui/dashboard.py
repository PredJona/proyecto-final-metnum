"""Control de sesión, adquisición y presentación; sin acceso serial en el hilo GUI."""
from collections import deque
from math import isclose
from pathlib import Path
from tempfile import mkdtemp
from time import monotonic

from PySide6.QtCore import QThreadPool, QTimer, Slot
from PySide6.QtWidgets import QFileDialog, QMainWindow

from src.config import FRESH_SECONDS, Parameters, RESULTS
from src.core.epidemiology import beta_from_activity, derivative
from src.core.simulation import DemoSensor, Reading, Simulation
from src.hardware.serial_manager import SerialWorker
from src.services.exporter import Recorder
from src.ui.charts import ReferenceJob
from src.ui.layout import Console, ParameterDialog


def thin(values: list, stride: int) -> list:
    result = values[::stride]
    if (len(values) - 1) % stride:
        result.append(values[-1])
    return result


class Dashboard(QMainWindow):
    def __init__(self, demo: bool, port: str | None = None, device_id: str | None = None,
                 directory: Path = RESULTS):
        super().__init__()
        self.setWindowTitle("Observatorio de movilidad · Universidad Tecnológica de Panamá")
        self.resize(1240, 760)
        self.setMinimumSize(910, 610)
        self.ui = Console()
        self.setCentralWidget(self.ui)
        self.setStyleSheet(Path(__file__).with_name("styles.qss").read_text(encoding="utf-8"))
        self.directory = directory
        self.params = Parameters()
        self.port, self.device_id = port, device_id
        self.demo = demo
        self.ui.source.setCurrentIndex(int(demo))
        self.worker: SerialWorker | None = None
        self.retired: list[SerialWorker] = []
        self.recorder: Recorder | None = None
        self.job: ReferenceJob | None = None
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.reference_ready = False
        self.ui.start.clicked.connect(self.toggle)
        self.ui.reset.clicked.connect(self.new_experiment)
        self.ui.settings.clicked.connect(self.configure)
        self.ui.export.clicked.connect(self.choose_export)
        self.ui.source.currentIndexChanged.connect(self.change_source)
        self.ui.reconnect.clicked.connect(self.connect_serial)
        self.ui.pages.currentChanged.connect(self.draw_table)
        self.new_experiment()
        self.refresh_reference()
        if not demo:
            self.connect_serial()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(100)
        if demo:
            self.toggle()

    def refresh_reference(self) -> None:
        if self.job:
            self.job.cancel.set()
        self.reference_ready = False
        self.ui.error_label.setText("Calculando la referencia…")
        self.job = ReferenceJob(self.params)
        self.job.signals.done.connect(self.reference_complete)
        self.job.signals.failed.connect(self.reference_failed)
        self.pool.start(self.job)

    @Slot(object)
    def reference_complete(self, data: dict) -> None:
        if self.job and self.sender() is self.job.signals:
            self.ui.charts.show_reference(data)
            self.ui.error_label.setText(f"Error absoluto máximo en todos los pasos · {data['error']:.3g} personas")
            self.reference_ready = True

    @Slot(str)
    def reference_failed(self, detail: str) -> None:
        if self.job and self.sender() is self.job.signals:
            self.ui.error_label.setText(detail)

    def new_experiment(self) -> None:
        if self.recorder:
            self.recorder.close()
        self.recorder = None
        self.sim = Simulation(self.params)
        self.running = False
        self.fault = False
        self.epoch = self.last_tick = monotonic()
        self.budget = 0.0
        self.demo_sensor = DemoSensor()
        self.next_demo = self.epoch
        self.reading: Reading | None = None
        self.stamp: int | None = None
        self.last_reading = 0.0
        self.pir_state = "En espera"
        self.times, self.infected = [0.0], [self.params.initial]
        self.beta_time: list[float] = []
        self.betas: list[float] = []
        self.activity: deque[tuple[float, float]] = deque(maxlen=2000)
        self.rows: deque = deque(maxlen=200)
        self.table_dirty = True
        self.ui.iterations.refresh(())
        self.ui.source_badge.setText("Datos sintéticos" if self.demo else "Sensor real")
        self.ui.reconnect.setEnabled(not self.demo)
        if self.demo:
            self.ui.connection.setText("Generador sintético local")
            self.demo_sample(self.epoch)
        self.ui.notice.setText("Configuración lista · Los pasos se guardan automáticamente en results/.")
        self.update_display(self.epoch)

    def configure(self) -> None:
        dialog = ParameterDialog(self.params, self)
        if dialog.exec():
            changed = self.params != dialog.result_params
            self.params = dialog.result_params
            self.new_experiment()
            if changed:
                self.refresh_reference()

    def change_source(self, index: int) -> None:
        self.stop_worker()
        self.demo = bool(index)
        self.new_experiment()
        if not self.demo:
            self.connect_serial()

    def stop_worker(self) -> None:
        if self.worker:
            old, self.worker = self.worker, None
            self.port, self.device_id = old.port, old.device_id
            old.stop()
            self.retired.append(old)

    def connect_serial(self) -> None:
        self.stop_worker()
        self.invalidate("Esperando PIR")
        self.ui.connection.setText("Buscando Arduino…")
        self.worker = SerialWorker(self.port, self.device_id)
        self.worker.status.connect(self.link_status)
        self.worker.sample.connect(self.serial_sample)
        self.worker.start()

    @Slot(str)
    def link_status(self, status: str) -> None:
        if self.sender() is self.worker:
            self.ui.connection.setText(status)
            self.invalidate("Esperando PIR")

    def invalidate(self, state: str) -> None:
        if self.reading and self.activity:
            self.activity.append((monotonic() - self.epoch, float("nan")))
        self.reading = None
        self.stamp = None
        self.budget = 0.0
        self.pir_state = state

    @Slot(dict, float)
    def serial_sample(self, msg: dict, received: float) -> None:
        if self.worker is None or self.sender() is not self.worker or received < self.epoch:
            return
        if msg["state"] != "ready":
            status = ("Estabilizando · 60 s" if msg["state"] == "warmup"
                      else f"Ventana · {msg['samples']}/100")
            self.invalidate(status)
            return
        self.accept(Reading(msg["pir"], msg["mobility"]), received, msg["timestamp_ms"])

    def accept(self, reading: Reading, now: float, stamp: int | None) -> None:
        if self.reading is None or now - self.last_reading > FRESH_SECONDS:
            self.last_tick = max(self.last_tick, now)
            self.budget = 0.0
        self.reading, self.last_reading, self.stamp = reading, now, stamp
        self.pir_state = "Movimiento" if reading.pir else "Sin movimiento"
        self.activity.append((now - self.epoch, reading.mobility))

    def demo_sample(self, now: float) -> None:
        # Avanza el reloj de adquisición sintético a intervalos de 100 ms.
        if now - self.next_demo > FRESH_SECONDS:
            self.next_demo = now
        while self.next_demo <= now:
            self.accept(self.demo_sensor.sample(), self.next_demo, None)
            self.next_demo += 0.1

    def toggle(self) -> None:
        if self.fault or self.sim.finished:
            return
        if not self.running and self.recorder is None:
            try:
                self.recorder = Recorder(self.params, "demostracion" if self.demo else "sensor_real",
                                         self.directory)
            except OSError as exc:
                self.ui.notice.setText(f"No se pudo crear el CSV · {exc}")
                return
        self.running = not self.running
        self.last_tick = monotonic()
        self.ui.notice.setText(f"Archivo del experimento · {self.recorder.path.name}")
        self.update_display(self.last_tick)

    def tick(self) -> None:
        now = monotonic()
        self.retired = [w for w in self.retired if w.isRunning()]
        if self.demo:
            self.demo_sample(now)
        elif self.reading and now - self.last_reading > FRESH_SECONDS:
            self.invalidate("Sin telemetría reciente")
        delta, self.last_tick = max(0.0, now - self.last_tick), now
        if self.running and self.reading and delta <= FRESH_SECONDS:
            self.budget += delta * self.ui.speed.currentData()
            try:
                self.integrate(now)
            except (OSError, ArithmeticError, ValueError) as exc:
                self.running, self.fault = False, True
                self.ui.notice.setText(f"Experimento detenido · {exc}")
        if self.worker and self.reading:
            self.worker.publish(self.sim.day, self.sim.infected, self.params.population, self.beta())
        self.update_display(now)

    def integrate(self, now: float) -> None:
        # Presupuesto acotado por refresco; el excedente se procesa en el siguiente.
        for _ in range(128):
            if self.sim.finished or self.budget + 1e-12 < self.sim.next_h:
                break
            beta, s = self.sim.advance(self.reading.mobility)
            self.budget = max(0, self.budget - s.h)
            self.recorder.append(self.sim.iteration, now - self.epoch, self.sim.day,
                                 self.reading, beta, s, self.stamp)
            self.times.append(self.sim.day)
            self.infected.append(s.after)
            self.beta_time.extend((s.t, self.sim.day))
            self.betas.extend((beta, beta))
            self.rows.append((self.sim.iteration, s.t, s.before, s.k1, s.k2, s.k3, s.k4, s.after))
            self.table_dirty = True
        self.recorder.flush()
        if self.sim.finished:
            self.running = False
            self.recorder.close()
            self.ui.notice.setText(f"Experimento completado · {self.recorder.path.name}")

    def beta(self) -> float:
        return beta_from_activity(self.reading.mobility, self.params.beta_min, self.params.beta_max)

    def update_display(self, now: float) -> None:
        u, p, sim = self.ui, self.params, self.sim
        fraction = sim.infected / p.population
        u.metric["i"].setText(f"{sim.infected:,.1f}")
        u.metric["s"].setText(f"{p.population - sim.infected:,.1f}")
        u.metric["m"].setText(f"{self.reading.mobility:.0%}" if self.reading else "—")
        u.metric["b"].setText(f"{self.beta():.3f}" if self.reading else "—")
        u.note["i"].setText(f"{fraction:.2%} de la población")
        u.note["s"].setText(f"Población N = {p.population:,}")
        u.note["m"].setText("Ventana de 10 s")
        u.note["b"].setText(f"Por día   ·   γ = {p.gamma:g}")
        u.population.set_values(p.population, sim.infected, (now - self.epoch) * 0.9)
        u.symbols.setText(f"{u.population.symbols} puntos a escala proporcional. Animación ilustrativa sin seguimiento individual.")
        trend = "En espera"
        if self.reading:
            slope = derivative(sim.day, sim.infected, p.population, self.beta(), p.gamma)
            trend = "Equilibrio" if isclose(slope, 0, abs_tol=1e-10) else ("Crecimiento" if slope > 0 else "Descenso")
        state = ("Error" if self.fault else "Finalizada" if sim.finished else
                 ("En curso" if self.reading else "Esperando datos") if self.running else
                 "Pausada" if self.recorder else "Lista")
        u.state_line.setText(f"PIR · {self.pir_state}     /     Propagación didáctica · {trend}     /     {state}")
        u.start.setText("Pausar" if self.running else "Reanudar" if self.recorder and not sim.finished else "Iniciar")
        u.start.setEnabled(not sim.finished and not self.fault)
        sec = max(0, int(now - self.epoch))
        u.clock.setText(f"Día {sim.day:.2f} / {p.duration:g}     ·     Real {sec // 60:02d}:{sec % 60:02d}")
        stride = max(1, len(self.times) // 1200)
        u.charts.i_curve.setData(thin(self.times, stride), thin(self.infected, stride))
        u.charts.infected.setXRange(0, max(min(2, p.duration), sim.day), padding=0.02)
        u.charts.b_curve.setData(thin(self.beta_time, stride), thin(self.betas, stride))
        while self.activity and self.activity[0][0] < now - self.epoch - 180:
            self.activity.popleft()
        u.charts.m_curve.setData(*zip(*self.activity) if self.activity else ([], []), connect="finite")
        self.draw_table()

    def draw_table(self, *_args) -> None:
        if self.ui.pages.currentIndex() != 3 or not self.table_dirty:
            return
        self.ui.iterations.refresh(self.rows)
        self.table_dirty = False

    def export_to(self, parent: Path) -> Path:
        if not self.recorder or not self.reference_ready:
            raise ValueError("Inicie un experimento y espere a que la referencia esté lista.")
        folder = Path(mkdtemp(prefix=self.recorder.path.stem + "-", dir=parent))
        self.recorder.copy_to(folder)
        self.ui.charts.export(folder, *self.recorder.activity_series())
        return folder

    def choose_export(self) -> None:
        if not self.recorder or not self.reference_ready:
            self.ui.notice.setText("Inicie un experimento y espere el cálculo de las referencias para exportar.")
            return
        dest = QFileDialog.getExistingDirectory(self, "Carpeta de exportación", str(self.directory))
        if dest:
            try:
                folder = self.export_to(Path(dest))
                self.ui.notice.setText(f"CSV y cinco gráficas PNG · {folder}")
            except (OSError, ValueError, RuntimeError) as exc:
                self.ui.notice.setText(f"Exportación interrumpida · {exc}")

    def closeEvent(self, event) -> None:
        self.timer.stop()
        self.stop_worker()
        for worker in self.retired:
            worker.wait()
        self.job.cancel.set()
        self.pool.waitForDone()
        if self.recorder:
            self.recorder.close()
        super().closeEvent(event)

