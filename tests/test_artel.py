"""Тесты `orchestrator/artel.py`: подключение команды Оператора
`manual-check` к диспетчеру `artel.main` — отказ процессу роли и число
позиционных аргументов.

Группа: долгоживущий

Красен до реализации: модуля `orchestrator.manual_check` ещё нет — первая
строка каждого теста `assert importlib.util.find_spec(…) is not None`
падает провалом проверки.

Фикстура `tmp_root`: пути `config` во временном каталоге (`config.ROOT` —
не git-worktree), признак роли снят песочницей и выставляется тестом
заново там, где он нужен. Реализация команды
(`artel.manual_check.cmd_manual_check`) подменена записью вызова.
"""
import importlib.util
import sys

import pytest

from orchestrator import artel, config

TASK = "T001"
H = "7cf184f4c67ad58283ecb19349720b0cae756829"
USAGE = 'Использование: manual-check <id> AC-<n> <sha> pass|fail "<итог>"'


def dispatch(monkeypatch, *argv: str) -> None:
    monkeypatch.setattr(sys, "argv", ["artel.py", *argv])
    artel.main()


def record_calls(monkeypatch) -> list:
    calls = []
    monkeypatch.setattr(artel.manual_check, "cmd_manual_check",
                        lambda *args, **kwargs: calls.append((args, kwargs)))
    return calls


def test_ac11_dispatcher_refuses_role_and_passes_arguments_in_order(
        tmp_root, monkeypatch):
    """Под признаком роли диспетчер отказывает `manual-check` до
    реализации; без признака — зовёт реализацию с аргументами в порядке
    командной строки.

    Ловит мутацию: команда попала в белый список ролей (реализация вызвана
    под ролью); аргументы передаются не в том порядке.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    calls = record_calls(monkeypatch)
    argv = ("manual-check", TASK, "AC-1", H, "pass", "итог")

    monkeypatch.setenv(config.ARTEL_ROLE_ENV, "developer")
    with pytest.raises(SystemExit) as excinfo:
        dispatch(monkeypatch, *argv)
    assert "недоступна процессу роли" in str(excinfo.value)
    assert calls == []

    monkeypatch.delenv(config.ARTEL_ROLE_ENV)
    dispatch(monkeypatch, *argv)
    assert calls == [((TASK, "AC-1", H, "pass", "итог"), {})]


def test_ac20_dispatcher_refuses_wrong_argument_count(tmp_root, monkeypatch):
    """Четыре и шесть позиционных аргументов `manual-check` — выход с
    текстом использования без вызова реализации.

    Ловит мутацию: диспетчер принимает неверное число аргументов
    (недостающий итог или лишний аргумент уходят в реализацию).
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    calls = record_calls(monkeypatch)

    for argv in (("manual-check", TASK, "AC-1", H, "pass"),
                 ("manual-check", TASK, "AC-1", H, "pass", "итог", "лишний")):
        with pytest.raises(SystemExit) as excinfo:
            dispatch(monkeypatch, *argv)
        assert USAGE in str(excinfo.value), argv
    assert calls == []
