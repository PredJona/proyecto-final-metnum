import math

import pytest

from src.config import Parameters
from src.core.epidemiology import analytical, derivative
from src.core.rk4 import rk4_step
from src.core.simulation import Simulation


def test_etapas_y_tiempos_no_autonomos():
    times = []
    def f(t, y):
        times.append(t)
        return t + y
    result = rk4_step(f, 2, 1, .5)
    assert times == [2, 2.25, 2.25, 2.5]
    assert (result.k1, result.k2, result.k3, result.k4) == (3, 4, 4.25, 5.625)


def test_iteracion_del_informe():
    s = rk4_step(lambda t, i: derivative(t, i, 1000, .28, .15), 0, 10, .1)
    assert (s.k1, s.k2, s.k3, s.k4, s.after) == pytest.approx(
        (1.272, 1.279910707411, 1.279959897880, 1.287918113897, 10.127994322075), abs=1e-11)


def test_convergencia_orden_cuatro():
    errors = []
    for h in (1, .5, .25, .125):
        sim = Simulation(Parameters(duration=20, step=h))
        while not sim.finished:
            beta, _ = sim.advance(.5)
        errors.append(abs(sim.infected - analytical(20, 10, 1000, beta, .15)))
    orders = [math.log2(a / b) for a, b in zip(errors, errors[1:])]
    assert all(3.85 < order < 4.1 for order in orders)


@pytest.mark.parametrize("h", [0, -1, math.nan, math.inf])
def test_paso_invalido(h):
    with pytest.raises(ValueError):
        rk4_step(lambda t, y: y, 0, 1, h)

