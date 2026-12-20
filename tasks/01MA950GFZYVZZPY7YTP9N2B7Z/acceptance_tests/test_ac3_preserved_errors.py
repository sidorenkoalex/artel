"""Сохранение границ ошибок при исправном открытом логе.

Группа: разовый
Зелёный с рождения: база распространяет ошибки чтения, parse, sink и консоли и сохраняет их в pump.error.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _io_probe import observe


@pytest.mark.parametrize("fault", ["read", "parse", "sink", "console-write", "console-flush"])
def test_ac3_healthy_log_preserves_other_operation_errors(fault, tmp_path, monkeypatch):
    """Исправный файл не превращает чужой OSError в успешную перекачку.

    На независимых потоках наблюдаем прямое исключение и ошибку насоса;
    обработка второй строки прекращается на заданной операции без повторов.
    Ловит мутацию: широкий except OSError подавляет console.flush либо
    другую операцию, доводя поток до EOF вместо распространения ошибки.
    """
    observations = [(mode, observe(fault, False, mode, tmp_path / "ok.log", monkeypatch))
                    for mode in ["stream", "pump"]]
    for mode, seen in observations:
        assert isinstance(seen.error, OSError), (mode, seen.error)
        assert str(seen.error) == "healthy-" + fault, (mode, seen.error)
        assert seen.reached == [fault]
        assert seen.requests == ["1\n", "2\n"]
        assert not seen.eof
        assert seen.parsed == (["1\n"] if fault == "read" else ["1\n", "2\n"])
        assert seen.delivered == (["1\n"] if fault in ["read", "parse"] else ["1\n", "2\n"])
        assert seen.closed == 1
