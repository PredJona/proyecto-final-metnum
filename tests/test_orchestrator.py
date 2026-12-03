from unittest.mock import Mock

import pytest

from src.config import FQBN
from src.hardware import arduino_cli as ac

A = ac.Board("A", "uno-1", (FQBN,))
B = ac.Board("B", "uno-2", (FQBN,))


def test_elegir_entre_placas_y_puerto_manual(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "2")
    assert ac.select_board([A, B], None) == B
    assert ac.select_board([A, B], "A") == A
    with pytest.raises(RuntimeError):
        ac.select_board([A], "C")
    with pytest.raises(RuntimeError):
        ac.select_board([ac.Board("X", None, ("arduino:avr:uno",))], "X")
    with pytest.raises(RuntimeError):
        ac.select_board([ac.Board("X", None, ())], None)


def test_idempotencia_y_no_upload(monkeypatch):
    cli = Mock()
    cli.boards.return_value = [A]
    monkeypatch.setattr(ac, "ArduinoCLI", lambda: cli)
    monkeypatch.setattr(ac, "probe", lambda _: {"build": ac.build_id()})
    assert ac.prepare(None, False, False) == A
    cli.compile_upload.assert_not_called()
    monkeypatch.setattr(ac, "probe", lambda _: {"build": "manual"})
    assert ac.prepare("A", False, True) == A
    monkeypatch.setattr(ac, "probe", lambda _: None)
    with pytest.raises(RuntimeError):
        ac.prepare("A", False, True)
    cli.compile_upload.assert_not_called()


@pytest.mark.parametrize("force", [False, True])
def test_carga_y_redeteccion_no_elige_otra_placa(monkeypatch, force):
    cli = Mock()
    new = ac.Board("C", "uno-1", (FQBN,))
    cli.boards.side_effect = [[A, B], [new, B]]
    monkeypatch.setattr(ac, "ArduinoCLI", lambda: cli)
    monkeypatch.setattr(ac, "sleep", lambda _: None)
    monkeypatch.setattr(ac, "probe", lambda port, *args: {"build": ac.build_id() if port == "C" else "viejo"})
    assert ac.prepare("A", force, False) == new
    cli.compile_upload.assert_called_once_with(A, ac.build_id())


def test_instalacion_solo_si_falta(monkeypatch):
    monkeypatch.setattr(ac.shutil, "which", lambda _: "arduino-cli")
    cli = ac.ArduinoCLI()
    cli.records = Mock(side_effect=[[], [], [{"id": ac.CORE}],
                                    [{"library": {"name": k, "version": v}} for k, v in ac.LIBRARIES.items()]])
    cli.run = Mock()
    cli.ensure_tools()
    assert ("core", "install", ac.CORE) in [call.args for call in cli.run.call_args_list]
    assert any(call.args[:2] == ("lib", "install") for call in cli.run.call_args_list)
    cli.run.reset_mock()
    cli.ensure_tools()
    cli.run.assert_not_called()


def test_puerto_ocupado_no_desencadena_carga(monkeypatch):
    cli = Mock()
    cli.boards.return_value = [A]
    monkeypatch.setattr(ac, "ArduinoCLI", lambda: cli)
    monkeypatch.setattr(ac, "open_serial", Mock(side_effect=PermissionError("ocupado")))
    with pytest.raises(RuntimeError, match="monitor serial"):
        ac.prepare(None, False, False)
    cli.compile_upload.assert_not_called()

