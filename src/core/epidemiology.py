"""Ecuación del profesor y solución exacta para coeficientes constantes."""
from math import exp, expm1


def beta_from_activity(mobility: float, minimum: float, maximum: float) -> float:
    if not 0 <= mobility <= 1:
        raise ValueError("M debe pertenecer a [0, 1].")
    return minimum + (maximum - minimum) * mobility


def derivative(t: float, infected: float, population: int, beta: float, gamma: float) -> float:
    """dI/dt, en personas/día. t figura por compatibilidad con RK4 general."""
    return beta * infected * (1 - infected / population) - gamma * infected


def analytical(t: float, initial: float, population: int, beta: float, gamma: float) -> float:
    """Solución para t ≥ 0, incluida la transición β = γ y el estado I₀ = 0."""
    if t < 0 or population <= 0 or not 0 <= initial <= population or min(beta, gamma) < 0:
        raise ValueError("Condiciones iniciales o tiempo fuera del dominio.")
    if initial == 0:
        return 0.0
    rate = beta - gamma
    factor = beta * initial / population
    if rate == 0:
        return initial / (1 + factor * t)
    if rate > 0:
        return initial / (exp(-rate * t) - factor * expm1(-rate * t) / rate)
    return initial * exp(rate * t) / (1 + factor * expm1(rate * t) / rate)

