"""Последующий сбой другой операции имеет приоритет над ошибкой файла.

Группа: разовый
Красен до реализации: база останавливается на write-first, не достигает следующего сбоя и возвращает первую ошибку вместо late-*.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _io_probe import observe


@pytest.mark.parametrize("fault", ["read", "parse", "sink", "console-write", "console-flush"])
def test_ac4_later_error_survives_write_failure(fault, tmp_path, monkeypatch):
    """После write-first второй запрос достигает своего отличимого сбоя.

    Прямой путь и OutputPump.run исполняются на независимых имитаторах.
    Третья строка не запрашивается, EOF не достигается, файл закрывается.
    Ловит мутацию: безусловный raise сохранённой ошибки в finally заменяет
    late-console-flush (или другой поздний сбой) на write-first; остановка
    на первой записи и подавление позднего исключения тоже меняют исход.
    """
    observations = [(mode, observe(fault, True, mode, tmp_path / "broken.log", monkeypatch))
                    for mode in ["stream", "pump"]]
    for mode, seen in observations:
        assert isinstance(seen.error, OSError), (mode, seen.error)
        assert str(seen.error) == "late-" + fault, (mode, seen.error)
        assert seen.reached == [fault]
        assert seen.requests == ["1\n", "2\n"]
        assert not seen.eof
        assert seen.parsed == (["1\n"] if fault == "read" else ["1\n", "2\n"])
        assert seen.delivered == (["1\n"] if fault in ["read", "parse"] else ["1\n", "2\n"])
        assert seen.writes == ["1\n"]
        assert seen.closed == 1
