import csv
from time import monotonic, sleep
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QImage

from src.hardware import serial_manager as sm
from src.hardware.protocol import Decoder, encode
from src.ui.dashboard import Dashboard
from src.ui.layout import ParameterDialog


def wait_for(app, condition, timeout=5):
    end = monotonic() + timeout
    while not condition() and monotonic() < end:
        app.processEvents()
        sleep(.01)
    assert condition()


def test_demo_controles_tabla_y_cinco_png(app, tmp_path):
    w = Dashboard(True, directory=tmp_path)
    try:
        w.show()
        wait_for(app, lambda: w.sim.iteration >= 2 and w.reference_ready)
        w.ui.start.click()
        day = w.sim.day
        w.last_tick -= 2
        w.tick()
        assert w.sim.day == day and not w.running
        w.ui.nav[3].click()
        assert w.ui.iterations.rowCount() == w.sim.iteration
        assert w.ui.iterations.data(w.ui.iterations.index(0, 0)) == str(w.sim.iteration)
        w.ui.start.click()
        wait_for(app, lambda: w.sim.day > day)
        folder = w.export_to(tmp_path)
        files = list(folder.glob("*.png"))
        assert {f.stem for f in files} == {"infectados", "actividad", "beta", "validacion", "escenarios"}
        for file in files:
            img = QImage(str(file))
            assert img.width() == 2400 and img.height() > 350
        with next(folder.glob("*.csv")).open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == w.sim.iteration and all(row["origen"] == "demostracion" for row in rows)
        path = w.recorder.path
        w.ui.reset.click()
        assert w.sim.day == 0 and not w.running and w.recorder is None and path.exists()
        dialog = ParameterDialog(w.params, w)
        dialog.inputs["initial"].setValue(1001)
        dialog.apply()
        assert dialog.error.text()
        dialog.inputs["population"].setValue(2000)
        dialog.apply()
        assert dialog.result_params.population == 2000
    finally:
        w.close()
        app.processEvents()


class SerialDouble:
    """Dispositivo en memoria. Emite telemetría fragmentada desde el hilo real."""
    def __init__(self, state):
        self.state = state
        self.pending = bytearray()
        self.closed = False
        self.next_frame = 0
        self.received = []
        self.decoder = Decoder()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.closed = True

    @property
    def in_waiting(self):
        return min(17, len(self.pending))

    def read(self, size):
        if not self.state["online"]:
            raise OSError("Desconexión de prueba")
        if not self.pending and monotonic() > self.next_frame:
            ready = self.state["ready"]
            self.pending.extend(encode("sensor", state="ready" if ready else "warmup",
                                       samples=100 if ready else 0, pir=1 if ready else None,
                                       mobility=.65 if ready else None, timestamp_ms=71000))
            self.next_frame = monotonic() + .15
        if not self.pending:
            sleep(.01)
        chunk = bytes(self.pending[:size])
        del self.pending[:size]
        return chunk

    def write(self, packet):
        for msg in self.decoder.feed(packet):
            self.received.append(msg)
            if msg["type"] == "hello":
                self.pending.extend(encode("ready", firmware="utp-movilidad", build="test", lcd=False))
        return len(packet)


def test_enlace_bidir_estabilizacion_desconexion_y_reconexion(app, tmp_path, monkeypatch):
    state = {"online": True, "ready": False, "port": "PUERTO-A"}
    ports = lambda: [SimpleNamespace(device=state["port"], serial_number="unit-test",
                                     vid=0x2341, pid=0x1002)] if state["online"] else []
    streams = []
    def open_port(port):
        assert port == state["port"]
        streams.append(SerialDouble(state))
        return streams[-1]
    monkeypatch.setattr(sm.list_ports, "comports", ports)
    monkeypatch.setattr(sm, "open_serial", open_port)
    w = Dashboard(False, "PUERTO-A", directory=tmp_path)
    try:
        w.show()
        w.ui.start.click()
        wait_for(app, lambda: "Estabilizando" in w.pir_state)
        assert w.sim.day == 0 and w.reading is None
        state["ready"] = True
        wait_for(app, lambda: w.sim.day > 0 and any(m["type"] == "simulation" for m in streams[-1].received))
        assert w.beta() == pytest.approx(.34)
        state["online"] = False
        wait_for(app, lambda: w.reading is None and "Sin enlace" in w.ui.connection.text())
        day = w.sim.day
        w.last_tick -= 1
        w.tick()
        assert w.sim.day == day and streams[0].closed
        state.update(online=True, port="PUERTO-B")
        wait_for(app, lambda: "PUERTO-B" in w.ui.connection.text() and w.sim.day > day)
        assert len(streams) == 2
        w.ui.source.setCurrentIndex(1)
        assert w.sim.day == 0 and w.recorder is None and w.worker is None
    finally:
        w.close()
        app.processEvents()
    assert all(s.closed for s in streams)

