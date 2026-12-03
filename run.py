"""Punto de entrada multiplataforma. Ejecutar con Python 3.11 o posterior."""
import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQUIREMENTS = ROOT / "requirements.txt"
INSTALL_URL = "https://docs.arduino.cc/arduino-cli/installation/"


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Observatorio de movilidad · UTP")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--demo", action="store_true", help="Panel con datos sintéticos y sin placa")
    group.add_argument("--upload", action="store_true", help="Forzar compilación y carga")
    group.add_argument("--no-upload", action="store_true", help="Verificar el firmware ya instalado")
    group.add_argument("--test", action="store_true", help="Ejecutar pytest sin placa")
    parser.add_argument("--port", metavar="PUERTO", help="Puerto explícito, por ejemplo COM5 o /dev/ttyACM0")
    args = parser.parse_args()
    if args.port and (args.test or args.demo):
        parser.error("--port solo se usa en modo físico")
    return args


def ensure_environment() -> None:
    if not PYTHON.is_file():
        print("Creando el entorno virtual del proyecto…", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True, cwd=ROOT)
    # packaging se instala junto a pytest. Un entorno vacío activa pip.
    check = (
        "from importlib.metadata import version\n"
        "from packaging.requirements import Requirement\n"
        "from pathlib import Path\n"
        "import sys\n"
        "reqs = [Requirement(s) for s in Path(sys.argv[1]).read_text().splitlines() if s.strip()]\n"
        "sys.exit(0 if all(version(r.name) in r.specifier for r in reqs) else 1)\n"
    )
    status = subprocess.run([str(PYTHON), "-c", check, str(REQUIREMENTS)],
                            cwd=ROOT, stderr=subprocess.DEVNULL)
    if status.returncode:
        subprocess.run([str(PYTHON), "-m", "pip", "install", "-r", str(REQUIREMENTS)],
                       cwd=ROOT, check=True)


def main() -> int:
    args = arguments()
    if sys.version_info < (3, 11):
        raise RuntimeError("Instale Python 3.11 o posterior con soporte para venv.")
    if not (args.demo or args.test) and not shutil.which("arduino-cli"):
        raise RuntimeError(f"Instale Arduino CLI desde {INSTALL_URL}, agréguelo al PATH y compruebe "
                           "arduino-cli version. El modo --demo funciona sin la herramienta.")
    ensure_environment()
    if Path(sys.prefix).resolve() != VENV.resolve():
        # Vuelve a entrar con el intérprete correcto, sin depender de la shell.
        return subprocess.call([str(PYTHON), str(Path(__file__).resolve()), *sys.argv[1:]], cwd=ROOT)
    print(f"Observatorio UTP · {platform.system()} · Python {platform.python_version()}", flush=True)
    if args.test:
        return subprocess.call([sys.executable, "-m", "pytest", "-q", str(ROOT / "tests")], cwd=ROOT)
    from src.hardware.arduino_cli import prepare
    launch = [sys.executable, "-m", "src.main"]
    if args.demo:
        launch.append("--demo")
    else:
        board = prepare(args.port, args.upload, args.no_upload)
        launch.extend(("--port", board.port))
        if board.serial_number:
            launch.extend(("--device-id", board.serial_number))
    return subprocess.call(launch, cwd=ROOT)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Error · {error}", file=sys.stderr)
        raise SystemExit(1)
    except KeyboardInterrupt:
        raise SystemExit(130)

