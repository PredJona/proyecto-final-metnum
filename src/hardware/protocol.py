"""Protocolo NDJSON v1; una trama defectuosa no contamina la siguiente."""
import json
from math import isfinite

from src.config import FIRMWARE, VERSION, WINDOW_SAMPLES

MAX_LINE = 256


def number(value: object, low: float = 0, high: float = float("inf")) -> bool:
    return type(value) in (int, float) and isfinite(value) and low <= value <= high


def validate(msg: object) -> dict:
    if not isinstance(msg, dict) or type(msg.get("v")) is not int or msg["v"] != VERSION:
        raise ValueError("Versión o cabecera de protocolo inválida.")
    kind = msg.get("type")
    if kind in ("hello", "ping"):
        return msg
    if kind == "ready":
        valid = (msg.get("firmware") == FIRMWARE and isinstance(msg.get("build"), str)
                 and 0 < len(msg["build"]) <= 64 and type(msg.get("lcd")) is bool)
    elif kind == "sensor":
        state, count, stamp = msg.get("state"), msg.get("samples"), msg.get("timestamp_ms")
        valid = (type(stamp) is int and 0 <= stamp <= 0xffffffff and type(count) is int
                 and 0 <= count <= WINDOW_SAMPLES and "pir" in msg and "mobility" in msg)
        if state == "ready":
            valid = (valid and count == WINDOW_SAMPLES and type(msg["pir"]) is int
                     and msg["pir"] in (0, 1) and number(msg["mobility"], 0, 1))
        else:
            valid = (valid and state in ("warmup", "filling") and count < WINDOW_SAMPLES
                     and (state != "warmup" or count == 0)
                     and msg["pir"] is None and msg["mobility"] is None)
    elif kind == "simulation":
        n = msg.get("population")
        valid = (type(n) is int and 1 <= n <= 1_000_000 and number(msg.get("infected"), 0, n)
                 and number(msg.get("beta")) and number(msg.get("day")))
    else:
        valid = False
    if not valid:
        raise ValueError("Campos inválidos en el mensaje.")
    return msg


def encode(kind: str, **fields: object) -> bytes:
    msg = validate({"v": VERSION, "type": kind, **fields})
    line = json.dumps(msg, separators=(",", ":"), allow_nan=False).encode("ascii")
    if len(line) > MAX_LINE:
        raise ValueError("Trama demasiado larga.")
    return line + b"\n"


class Decoder:
    """Conserva fragmentos y descarta hasta LF si se excede el límite."""
    def __init__(self) -> None:
        self.buffer = bytearray()
        self.discard = False
        self.errors = 0

    def feed(self, data: bytes) -> list[dict]:
        messages = []
        for byte in data:
            if byte == 10:
                if self.buffer and not self.discard:
                    try:
                        messages.append(validate(json.loads(self.buffer.decode("utf-8"))))
                    except (ValueError, RecursionError, OverflowError):
                        self.errors += 1
                self.buffer.clear()
                self.discard = False
            elif not self.discard:
                if len(self.buffer) >= MAX_LINE:
                    self.errors += 1
                    self.discard = True
                    self.buffer.clear()
                else:
                    self.buffer.append(byte)
        return messages

