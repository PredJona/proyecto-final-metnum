import csv
from dataclasses import replace
from pathlib import Path

import pytest

from src.config import Parameters
from src.core.epidemiology import analytical
from src.core.simulation import DemoSensor, Reading, Simulation
from src.services.exporter import COLUMNS, Recorder


@pytest.mark.parametrize("overrides", [
    {"initial": 1001}, {"population": 2.5}, {"population": 0}, {"gamma": -1},
    {"duration": 0}, {"step": 0}, {"beta_min": .5}, {"step": 3},
    {"step": .000001}, {"beta_max": float("inf")}, {"initial": True}])
def test_parametros_invalidos(overrides):
    with pytest.raises(ValueError):
        replace(Parameters(), **overrides)


@pytest.mark.parametrize("duration,step,expected", [(1, .3, 4), (.3, .1, 3), (.03, .1, 1)])
def test_final_exacto(duration, step, expected):
    sim = Simulation(Parameters(duration=duration, step=step))
    steps = []
    while not sim.finished:
        _, s = sim.advance(.5)
        steps.append(s.h)
    assert sum(steps) == pytest.approx(duration)
    assert sim.iteration == expected and sim.day == duration
    with pytest.raises(StopIteration):
        sim.advance(0)


@pytest.mark.parametrize("m", [0, .1, .5, .9, 1])
def test_600_pasos_frente_a_solucion_exacta(m):
    sim = Simulation(Parameters())
    while not sim.finished:
        b, s = sim.advance(m)
        assert 0 <= s.after <= 1000
        assert s.after == pytest.approx(analytical(sim.day, 10, 1000, b, .15), abs=5e-6, rel=0)
    assert sim.iteration == 600


def test_actividad_variable_por_paso():
    s = Simulation(Parameters())
    for m in (0, .5, 1, .2):
        b, step = s.advance(m)
        expected = analytical(step.h, step.before, 1000, b, .15)
        assert s.infected == pytest.approx(expected, abs=5e-8, rel=0)


def test_demo_ventana_binaria():
    demo = DemoSensor()
    bits = [demo.sample().pir for _ in range(99)]
    last = demo.sample()
    assert last.mobility == (sum(bits) + last.pir) / 100


def test_csv_todas_las_etapas_y_fuente(tmp_path):
    p = Parameters()
    sim = Simulation(p)
    r = Recorder(p, "demostracion", tmp_path)
    b, s = sim.advance(.5)
    r.append(1, .2, sim.day, Reading(1, .5), b, s, None)
    r.close()
    with r.path.open(encoding="utf-8", newline="") as file:
        raw = csv.DictReader(file)
        assert tuple(raw.fieldnames) == COLUMNS
        row, = list(raw)
    assert row["origen"] == "demostracion" and row["timestamp_pir_ms"] == ""
    assert float(row["I_nuevo"]) == s.after
    assert [float(row[f"k{n}"]) for n in range(1, 5)] == [s.k1, s.k2, s.k3, s.k4]


def test_reproducir_el_ensayo_fisico_archivado():
    archive = Path(__file__).resolve().parents[1] / "data" / "ensayo_com6_2026-12-03.csv"
    exact = 10.0
    sim = Simulation(Parameters())
    with archive.open(encoding="utf-8", newline="") as file:
        for record in csv.DictReader(file):
            beta, step = sim.advance(float(record["movilidad"]))
            exact = analytical(step.h, exact, 1000, beta, .15)
            assert record["origen"] == "sensor_real"
            assert int(record["iteracion"]) == sim.iteration
            assert float(record["beta"]) == pytest.approx(beta)
            assert float(record["I_nuevo"]) == pytest.approx(step.after, abs=1e-10, rel=0)
            assert abs(exact - step.after) < 1e-8
    assert sim.finished and sim.iteration == 600

