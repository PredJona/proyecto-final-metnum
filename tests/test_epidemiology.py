import math

import pytest

from src.core.epidemiology import analytical, beta_from_activity, derivative


@pytest.mark.parametrize("m,beta", [(0, 0.08), (0.5, 0.28), (0.65, 0.34), (1, 0.48)])
def test_calibracion_didactica(m, beta):
    assert beta_from_activity(m, 0.08, 0.48) == pytest.approx(beta)


@pytest.mark.parametrize("m", [-0.01, 1.001, float("nan")])
def test_rechaza_actividad_invalida(m):
    with pytest.raises(ValueError):
        beta_from_activity(m, 0, 0.6)


def test_ley_y_equilibrios():
    assert derivative(0, 10, 1000, .28, .15) == pytest.approx(1.272)
    assert derivative(0, 0, 1000, .28, .15) == 0
    assert derivative(0, 1000, 1000, .28, .15) == -150
    limit = 1000 * (1 - .15 / .28)
    assert analytical(25000, 10, 1000, .28, .15) == pytest.approx(limit)
    assert analytical(20000, 10, 1000, .08, .15) == 0


@pytest.mark.parametrize("beta,gamma,expected", [
    (.15, .15, 10 / 1.015), (0, .15, 10 * math.exp(-1.5)), (0, 0, 10),
    (.15 + 1e-14, .15, 10 / 1.015)])
def test_solucion_casos_limite(beta, gamma, expected):
    assert analytical(10, 10, 1000, beta, gamma) == pytest.approx(expected)
    assert analytical(1, 0, 1000, beta, gamma) == 0

