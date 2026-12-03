"""Implementación explícita del método clásico de cuarto orden."""
from collections.abc import Callable
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class Step:
    t: float
    before: float
    h: float
    k1: float
    k2: float
    k3: float
    k4: float
    after: float


def rk4_step(f: Callable[[float, float], float], t: float, y: float, h: float) -> Step:
    """Devuelve tanto yₙ₊₁ como las cuatro pendientes sin multiplicar por h."""
    if h <= 0 or not isfinite(h):
        raise ValueError("RK4 requiere un paso positivo y finito.")
    k1 = f(t, y)
    k2 = f(t + h / 2, y + h * k1 / 2)
    k3 = f(t + h / 2, y + h * k2 / 2)
    k4 = f(t + h, y + h * k3)
    after = y + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    return Step(t, y, h, k1, k2, k3, k4, after)

