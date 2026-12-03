"""Un único propietario del puerto; la GUI recibe señales en su propio hilo."""
import logging
from threading import Event, Lock
from time import monotonic

import serial
from serial.tools import list_ports
from PySide6.QtCore import QThread, Signal

from src.config import BAUD
from src.hardware.protocol import Decoder, encode

LOG = logging.getLogger(__name__)
USB_IDS = {(0x2341, 0x1002), (0x2341, 0x006D)}


def open_serial(port: str) -> serial.Serial:
    return serial.Serial(port, BAUD, timeout=0.12, write_timeout=0.4)


def receive(stream: serial.Serial, decoder: Decoder) -> list[dict]:
    return decoder.feed(stream.read(min(stream.in_waiting or 1, 1024)))


def handshake(stream: serial.Serial, stop: Event, timeout: float = 4.5) -> dict | None:
    """Pregunta varias veces, incluso si el dispositivo se reinició al abrir."""
    decoder = Decoder()
    until = monotonic() + timeout
    next_hello = 0.0
    while not stop.is_set() and monotonic() < until:
        if monotonic() >= next_hello:
            stream.write(encode("hello"))
            next_hello = monotonic() + 0.6
        for msg in receive(stream, decoder):
            if msg["type"] == "ready":
                return msg
    return None


class SerialWorker(QThread):
    status = Signal(str)
    sample = Signal(dict, float)

    def __init__(self, port: str | None, device_id: str | None = None):
        super().__init__()
        self.port = port
        self.device_id = device_id
        self.stop_event = Event()
        self.lock = Lock()
        self.latest: bytes | None = None

    def publish(self, day: float, infected: float, population: int, beta: float) -> None:
        with self.lock:
            self.latest = encode("simulation", day=day, infected=infected,
                                 population=population, beta=beta)

    def stop(self) -> None:
        self.stop_event.set()

    def resolve(self) -> str:
        ports = list(list_ports.comports())
        matching = [p for p in ports if (p.vid, p.pid) in USB_IDS]
        if self.device_id:
            identified = [p for p in matching if p.serial_number == self.device_id]
            if len(identified) == 1:
                return identified[0].device
            raise OSError("Esperando la placa seleccionada")
        if self.port:
            for p in ports:
                if p.device == self.port:
                    self.device_id = p.serial_number if p in matching else None
                    return self.port
            raise OSError(f"Esperando {self.port}")
        if len(matching) == 1:
            self.port = matching[0].device
            self.device_id = matching[0].serial_number
            return self.port
        if len(matching) > 1:
            raise OSError("Varias placas. Seleccione con python run.py --port PUERTO")
        raise OSError("Esperando UNO R4 WiFi")

    def run(self) -> None:
        while not self.stop_event.is_set():
            try:
                port = self.resolve()
                self.port = port
                with open_serial(port) as stream:
                    self.status.emit(f"Verificando · {port}")
                    if not handshake(stream, self.stop_event):
                        raise OSError("Firmware sin confirmar")
                    self.status.emit(f"Conectado · {port}")
                    self.serve(stream)
            except (OSError, serial.SerialException) as exc:
                LOG.info("serial_retry", extra={"detail": str(exc)})
                if not self.stop_event.is_set():
                    self.status.emit(f"Sin enlace · {exc}")
            with self.lock:
                self.latest = None
            self.stop_event.wait(1.4)

    def serve(self, stream: serial.Serial) -> None:
        decoder = Decoder()
        last_sensor = monotonic()
        next_send = 0.0
        while not self.stop_event.is_set():
            for msg in receive(stream, decoder):
                if msg["type"] == "sensor":
                    last_sensor = monotonic()
                    self.sample.emit(msg, last_sensor)
            now = monotonic()
            if now - last_sensor > 3.0:
                raise OSError("Telemetría agotada")
            if now >= next_send:
                with self.lock:
                    packet, self.latest = self.latest, None
                stream.write(packet or encode("ping"))
                next_send = now + 0.5

