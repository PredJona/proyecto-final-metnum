"""Parámetros y convenciones compartidos por el laboratorio."""
from dataclasses import dataclass, fields
from math import ceil, isfinite
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FQBN = "arduino:renesas_uno:unor4wifi"
BAUD = 115200
VERSION = 1
FIRMWARE = "utp-movilidad"
DEFAULT_SPEED = 0.5  # días simulados por segundo real
FRESH_SECONDS = 2.0
WINDOW_SAMPLES = 100
MAX_STEPS = 100_000
SCENARIOS = {"Baja": 0.1, "Media": 0.5, "Alta": 0.9}


@dataclass(frozen=True)
class Parameters:
    population: int = 1000
    initial: float = 10.0
    gamma: float = 0.15
    step: float = 0.1
    duration: float = 60.0
    beta_min: float = 0.08
    beta_max: float = 0.48

    def __post_init__(self) -> None:
        if any(type(v := getattr(self, f.name)) not in (int, float) or not isfinite(v)
               for f in fields(self)):
            raise ValueError("Todos los parámetros deben ser números finitos.")
        if type(self.population) is not int or not 1 <= self.population <= 1_000_000:
            raise ValueError("La población debe ser un entero entre 1 y 1 000 000.")
        if not 0 <= self.initial <= self.population:
            raise ValueError("Los infectados iniciales deben estar entre cero y N.")
        if not 0 <= self.beta_min <= self.beta_max or self.gamma < 0:
            raise ValueError("Las tasas deben ser no negativas y β mínima ≤ β máxima.")
        if self.duration <= 0 or self.step <= 0:
            raise ValueError("El paso y la duración deben ser positivos.")
        if self.duration / self.step > MAX_STEPS:
            raise ValueError(f"El experimento admite hasta {MAX_STEPS:,} pasos.")
        if min(self.step, self.duration) * (self.beta_max + self.gamma) > 1:
            raise ValueError("Reduzca h para cumplir h·(β máxima + γ) ≤ 1.")

    @property
    def steps(self) -> int:
        return ceil(self.duration / self.step - 1e-12) or 1

