"""Preparación de la placa con Arduino CLI, identidad USB y firma del sketch."""
import hashlib
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from time import monotonic, sleep

import serial

from src.config import FQBN, ROOT
from src.hardware.serial_manager import handshake, open_serial

SKETCH = ROOT / "firmware" / "propagacion"
CORE = "arduino:renesas_uno"
LIBRARIES = {"ArduinoJson": "7.4.2", "hd44780": "1.3.2"}
CLI_GUIDE = ("Instale Arduino CLI desde https://docs.arduino.cc/arduino-cli/installation/ "
             "y agregue el ejecutable al PATH. Compruebe con arduino-cli version. "
             "Para trabajar sin placa use python run.py --demo.")


@dataclass(frozen=True)
class Board:
    port: str
    serial_number: str | None
    models: tuple[str, ...]


def build_id() -> str:
    digest = hashlib.sha256()
    for path in sorted(SKETCH.glob("*.ino")):
        digest.update(path.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8"))
    digest.update(json.dumps(LIBRARIES, sort_keys=True).encode())
    return "fw_" + digest.hexdigest()[:16]


class ArduinoCLI:
    def __init__(self) -> None:
        self.exe = shutil.which("arduino-cli")
        if not self.exe:
            raise RuntimeError(CLI_GUIDE)

    def run(self, *args: str, capture: bool = False) -> str:
        proc = subprocess.run([self.exe, *args], check=True, cwd=ROOT,
                              stdout=subprocess.PIPE if capture else None,
                              encoding="utf-8", errors="replace")
        return proc.stdout or ""

    def records(self, *args: str, key: str) -> list:
        payload = json.loads(self.run(*args, "--format", "json", capture=True))
        return payload if isinstance(payload, list) else payload.get(key, [])

    def ensure_tools(self) -> None:
        platforms = self.records("core", "list", key="platforms")
        if not any(p.get("id", p.get("ID")) == CORE for p in platforms):
            self.run("core", "update-index")
            self.run("core", "install", CORE)
        installed = self.records("lib", "list", key="installed_libraries")
        versions = {lib["library"]["name"]: lib["library"]["version"] for lib in installed}
        missing = [f"{name}@{version}" for name, version in LIBRARIES.items()
                   if versions.get(name) != version]
        if missing:
            self.run("lib", "update-index")
            self.run("lib", "install", *missing)

    def boards(self) -> list[Board]:
        result = []
        for item in self.records("board", "list", key="detected_ports"):
            port = item["port"]
            if port.get("protocol") != "serial":
                continue
            models = tuple(b.get("fqbn", "") for b in item.get("matching_boards", []))
            result.append(Board(port["address"], port.get("properties", {}).get("serialNumber"), models))
        return result

    def compile_upload(self, board: Board, signature: str) -> None:
        output = ROOT / ".build" / "bin"
        output.mkdir(parents=True, exist_ok=True)
        self.run("compile", "--fqbn", FQBN, "--jobs", "4", "--build-property",
                 f"compiler.cpp.extra_flags=-DPROP_BUILD={signature}",
                 "--output-dir", str(output), str(SKETCH))
        self.run("upload", "--port", board.port, "--fqbn", FQBN, "--input-dir", str(output), str(SKETCH))


def select_board(boards: list[Board], requested: str | None) -> Board:
    if requested:
        for board in boards:
            if board.port == requested:
                if board.models and FQBN not in board.models:
                    raise RuntimeError(f"{requested} corresponde a otra placa.")
                return board
        raise RuntimeError(f"Puerto {requested} ausente. Revise el cable USB y los permisos.")
    compatible = [board for board in boards if FQBN in board.models]
    if not compatible:
        raise RuntimeError("No se identificó un UNO R4 WiFi. Revise el cable USB de datos. "
                           "Use --port PUERTO si conoce la placa o --demo para la demostración.")
    if len(compatible) == 1:
        return compatible[0]
    for n, board in enumerate(compatible, 1):
        print(f"{n}. {board.port}  {board.serial_number or ''}")
    try:
        index = int(input("Seleccione el número del UNO R4 WiFi: "))
        if 1 <= index <= len(compatible):
            return compatible[index - 1]
    except (ValueError, EOFError):
        pass
    raise RuntimeError("Selección inválida. Puede indicar --port PUERTO.")


def probe(port: str, timeout: float = 4.5) -> dict | None:
    try:
        with open_serial(port) as stream:
            return handshake(stream, Event(), timeout)
    except (OSError, serial.SerialException) as exc:
        raise RuntimeError(f"No se pudo abrir {port}. Cierre el monitor serial y compruebe "
                           f"los permisos del dispositivo. Detalle: {exc}") from exc


def after_upload(cli: ArduinoCLI, original: Board, before: list[Board], signature: str) -> Board:
    """Busca primero el identificador USB; excluye placas ajenas ya enumeradas."""
    other_ports = {b.port for b in before if b != original}
    until = monotonic() + 32
    sleep(1.5)
    while monotonic() < until:
        all_boards = cli.boards()
        candidates = [b for b in all_boards if b.port not in other_ports and
                      (FQBN in b.models or (not b.models and b.port == original.port))]
        if original.serial_number:
            candidates = [b for b in candidates if not b.serial_number or b.serial_number == original.serial_number]
        if len(candidates) == 1:
            board = candidates[0]
            try:
                ready = probe(board.port, 2.0)
                if ready and ready["build"] == signature:
                    return board
            except RuntimeError:
                pass  # El cargador de arranque aún puede poseer el puerto.
        sleep(0.6)
    raise RuntimeError("La carga terminó, pero el firmware no confirmó su firma tras el reinicio. "
                       "Revise la conexión y vuelva a iniciar con --no-upload.")


def prepare(requested: str | None, force: bool, skip: bool) -> Board:
    cli = ArduinoCLI()
    if not skip:
        cli.ensure_tools()
    before = cli.boards()
    board = select_board(before, requested)
    signature = build_id()
    if not force:
        ready = probe(board.port)
        if ready and (skip or ready["build"] == signature):
            print(f"Firmware confirmado en {board.port} · {ready['build']}", flush=True)
            return board
        if skip:
            raise RuntimeError("El puerto no confirmó el firmware v1. Use --upload.")
    cli.compile_upload(board, signature)
    return after_upload(cli, board, before, signature)

