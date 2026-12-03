import json

import pytest

from src.hardware.protocol import Decoder, MAX_LINE, encode, validate

SENSOR = dict(state="ready", samples=100, pir=1, mobility=.65, timestamp_ms=70000)
READY = dict(firmware="utp-movilidad", build="manual", lcd=False)


def test_fragmentos_varias_tramas_y_crlf():
    wire = encode("ready", **READY) + encode("sensor", **SENSOR).replace(b"\n", b"\r\n")
    d = Decoder()
    messages = [msg for i in range(0, len(wire), 3) for msg in d.feed(wire[i:i + 3])]
    assert [m["type"] for m in messages] == ["ready", "sensor"]
    assert messages[1]["mobility"] == .65 and d.errors == 0


def test_resincroniza_despues_de_ruido_y_trama_larga():
    d = Decoder()
    assert d.feed(b"x" * (MAX_LINE + 5)) == []
    assert d.feed(b'{"type":"hello","v":1}\n\xff\n' + encode("ping")) == [{"type": "ping", "v": 1}]
    assert not d.discard and d.errors == 2


@pytest.mark.parametrize("overrides", [
    {"pir": True}, {"pir": 2}, {"samples": 99}, {"mobility": -1},
    {"mobility": float("nan")}, {"mobility": 1.01}, {"timestamp_ms": -1},
    {"v": True}, {"v": 2}, {"state": "warmup"}, {"type": "otro"}])
def test_descarta_campos_invalidos(overrides):
    msg = {"type": "sensor", "v": 1, **SENSOR, **overrides}
    assert Decoder().feed(json.dumps(msg).encode() + b"\n") == []


def test_estabilizacion_y_ventana_sin_medidas():
    for state, count in (("warmup", 0), ("filling", 37)):
        payload = {**SENSOR, "state": state, "samples": count, "pir": None, "mobility": None}
        parsed, = Decoder().feed(encode("sensor", **payload))
        assert parsed["pir"] is None and parsed["mobility"] is None


def test_simulacion_invalida_y_firmware_distinto():
    with pytest.raises(ValueError):
        encode("simulation", infected=3, population=2, day=1, beta=.1)
    with pytest.raises(ValueError):
        validate({"type": "ready", "v": 1, **READY, "firmware": "otro"})

