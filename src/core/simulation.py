"""Integración por intervalos con movilidad mantenida durante cada paso."""
from collections import deque
from dataclasses import dataclass
from math import isfinite, sin

from src.config import Parameters, WINDOW_SAMPLES
from src.core.epidemiology import beta_from_activity, derivative
from src.core.rk4 import Step, rk4_step


@dataclass(frozen=True, slots=True)
class Reading:
    pir: int
    mobility: float

    def __post_init__(self) -> None:
        if type(self.pir) is not int or self.pir not in (0, 1) or not 0 <= self.mobility <= 1:
            raise ValueError("Lectura PIR inválida.")


class Simulation:
    def __init__(self, params: Parameters):
        self.params = params
        self.day = 0.0
        self.infected = params.initial
        self.iteration = 0

    @property
    def finished(self) -> bool:
        return self.iteration >= self.params.steps

    @property
    def next_h(self) -> float:
        if self.finished:
            return 0.0
        end = (self.iteration + 1) * self.params.step
        if self.iteration + 1 == self.params.steps:
            end = self.params.duration
        return end - self.day

    def advance(self, mobility: float) -> tuple[float, Step]:
        if self.finished:
            raise StopIteration("La simulación ha finalizado.")
        p = self.params
        beta = beta_from_activity(mobility, p.beta_min, p.beta_max)
        step = rk4_step(lambda t, i: derivative(t, i, p.population, beta, p.gamma),
                        self.day, self.infected, self.next_h)
        if not isfinite(step.after) or not 0 <= step.after <= p.population:
            raise ArithmeticError("Resultado fuera del dominio. Revise el paso h.")
        self.iteration += 1
        self.day = p.duration if self.finished else self.iteration * p.step
        self.infected = step.after
        return beta, step


class DemoSensor:
    """Secuencia binaria reproducible, con 10 s de prehistoria sintética."""
    def __init__(self) -> None:
        self.index = -WINDOW_SAMPLES
        self.window: deque[int] = deque(maxlen=WINDOW_SAMPLES)
        for _ in range(WINDOW_SAMPLES):
            self.sample()

    def sample(self) -> Reading:
        # Ciclo lento de actividad y pulsos discretos de movimiento.
        phase = self.index * 0.1
        threshold = 0.5 + 0.44 * sin(phase / 9.0)
        bit = int((self.index % 20) / 20 < threshold)
        self.window.append(bit)
        self.index += 1
        return Reading(bit, sum(self.window) / len(self.window))

