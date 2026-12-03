"""Un CSV por experimento con escritura incremental y marcas horarias locales."""
import csv
from datetime import datetime
from pathlib import Path
from shutil import copy2
from uuid import uuid4

from src.config import Parameters, RESULTS
from src.core.rk4 import Step
from src.core.simulation import Reading

COLUMNS = ("fecha_hora", "segundos_reales", "iteracion", "dia_inicial", "dia_simulado",
           "h_dias", "pir", "movilidad", "beta", "gamma", "poblacion", "I_n",
           "k1", "k2", "k3", "k4", "I_nuevo", "origen", "timestamp_pir_ms",
           "I_inicial", "beta_min", "beta_max", "h_configurado", "duracion_dias")


class Recorder:
    def __init__(self, params: Parameters, source: str, directory: Path = RESULTS):
        directory.mkdir(parents=True, exist_ok=True)
        stem = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
        self.path = directory / f"{stem}-{source}.csv"
        self.params = params
        self.source = source
        self.file = self.path.open("x", encoding="utf-8", newline="")
        self.writer = csv.writer(self.file)
        self.writer.writerow(COLUMNS)
        self.file.flush()

    def append(self, iteration: int, elapsed: float, day: float, reading: Reading,
               beta: float, s: Step, timestamp: int | None) -> None:
        p = self.params
        self.writer.writerow((datetime.now().astimezone().isoformat(timespec="milliseconds"),
                              round(elapsed, 6), iteration, s.t, day, s.h, reading.pir,
                              reading.mobility, beta, p.gamma, p.population, s.before,
                              s.k1, s.k2, s.k3, s.k4, s.after, self.source, timestamp,
                              p.initial, p.beta_min, p.beta_max, p.step, p.duration))

    def flush(self) -> None:
        if not self.file.closed:
            self.file.flush()

    def copy_to(self, directory: Path) -> Path:
        self.flush()
        target = directory / self.path.name
        if target.resolve() != self.path.resolve():
            copy2(self.path, target)
        return target

    def activity_series(self) -> tuple[list[float], list[float]]:
        """Recupera del CSV el índice utilizado por cada iteración y su tiempo real."""
        self.flush()
        times, values = [], []
        with self.path.open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                times.append(float(row["segundos_reales"]))
                values.append(float(row["movilidad"]))
        return times, values

    def close(self) -> None:
        self.file.close()

