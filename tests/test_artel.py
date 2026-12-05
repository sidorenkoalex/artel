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


def test_ac1_accept_audit_fail_reason_reaches_cmd_approve_and_keeps_sha(
        tmp_root, monkeypatch):
    """Основание `--accept-audit-fail` доходит до `fsm.cmd_approve`, sha
    разбирается по обе стороны пары «ключ и основание», а текст нового
    ключа, ставший значением `--accept-red`, не забирает следующий аргумент.

    Группа: долгоживущий

    Запись вызова связывается с подписью настоящей `fsm.cmd_approve`,
    взятой до подмены: тесту всё равно, передаёт диспетчер значение
    позиционно или по имени.

    Ловит мутацию: основание не прочитано и передаётся `True` — случаи 1 и
    2 по значению `accept_audit_fail`; основание принято за sha — случай 2
    (sha становится «основание два»); sha после пары «ключ и основание»
    потерян — случай 2; позиция нового ключа берётся первым вхождением его
    текста (`rest.index`), и ключ, стоящий значением `--accept-red`,
    забирает следующий аргумент как основание — случаи 3 и 4 (sha
    пропадает, значение ключа не `None`).
    """
    import inspect
    signature = inspect.signature(artel.fsm.cmd_approve)
    calls = []
    monkeypatch.setattr(artel.fsm, "cmd_approve",
                        lambda *args, **kwargs: calls.append((args, kwargs)))
    cases = [
        (("approve", TASK, H, "--accept-audit-fail", "основание два"),
         {"sha": H, "accept_audit_fail": "основание два"}),
        (("approve", TASK, "--accept-audit-fail", "основание два", H),
         {"sha": H, "accept_audit_fail": "основание два"}),
        (("approve", TASK, "--accept-red", "--accept-audit-fail", H),
         {"sha": H, "accept_red": "--accept-audit-fail",
          "accept_audit_fail": None}),
        (("approve", TASK, "--accept-red", "--no-answer", H),
         {"sha": H, "accept_red": "--no-answer", "no_answer": None}),
    ]

    for argv, expected in cases:
        calls.clear()
        dispatch(monkeypatch, *argv)
        assert len(calls) == 1, argv
        args, kwargs = calls[0]
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        for name, value in expected.items():
            assert bound.arguments[name] == value, (argv, name,
                                                    bound.arguments[name])


def test_ac2_approve_reason_flags_refuse_bad_reason_before_cmd_approve(
        tmp_root, monkeypatch):
    """Ключ `--no-answer` или `--accept-audit-fail` последним, с пустым,
    пробельным основанием или с основанием на `--` — отказ диспетчера с
    синтаксисом ключа, `fsm.cmd_approve` не вызван.

    Группа: долгоживущий

    Ловит мутацию: проверка `is None` вместо `strip()` — случаи `""` и
    `"   "`; пробельное основание принято — `"   "`; значение на `--` взято
    за основание — `"--fresh-suite"`; отказ стоит после вызова
    `fsm.cmd_approve` — запись вызова не пуста; проверка только у одного
    ключа — случаи второго ключа; отказ без синтаксиса команды либо с
    синтаксисом другого ключа — сверка текста.
    """
    calls = []
    monkeypatch.setattr(artel.fsm, "cmd_approve",
                        lambda *args, **kwargs: calls.append((args, kwargs)))
    cases = [
        ("--no-answer", ("approve", TASK, "--no-answer")),
        ("--no-answer", ("approve", TASK, "--no-answer", "")),
        ("--no-answer", ("approve", TASK, "--no-answer", "   ")),
        ("--no-answer", ("approve", TASK, "--no-answer", "--fresh-suite")),
        ("--accept-audit-fail", ("approve", TASK, "--accept-audit-fail")),
        ("--accept-audit-fail", ("approve", TASK, "--accept-audit-fail", "")),
        ("--accept-audit-fail",
         ("approve", TASK, "--accept-audit-fail", "   ")),
        ("--accept-audit-fail",
         ("approve", TASK, "--accept-audit-fail", "--fresh-suite")),
    ]

    for flag, argv in cases:
        with pytest.raises(SystemExit) as excinfo:
            dispatch(monkeypatch, *argv)
        assert f'artel.py approve <id> {flag} "<основание>"' in \
            str(excinfo.value), argv
        assert calls == [], argv


def test_ac3_zone_release_passes_reason_by_flag(tmp_root, monkeypatch):
    """`zone-release T001 --reason "основание три"` доходит до команды
    основанием, `zone-release T001` — `None`.

    Группа: долгоживущий

    Подмена записывает значения параметров `(task_id, reason)`, а не форму
    вызова: верна и позиционная передача, и `reason=` по имени.

    Ловит мутацию: диспетчер не передаёт основание — случай 1 (запись
    `("T001", None)`); основание берётся позиционно, а не по ключу
    `--reason` — случай 1 (вторым аргументом приходит `--reason`); без
    ключа подставляется пустая строка вместо `None` — случай 2.
    """
    calls = []
    monkeypatch.setattr(artel.zone_lock, "cmd_zone_release",
                        lambda task_id, reason=None:
                        calls.append((task_id, reason)))
    cases = [
        (("zone-release", TASK, "--reason", "основание три"),
         (TASK, "основание три")),
        (("zone-release", TASK), (TASK, None)),
    ]

    for argv, expected in cases:
        calls.clear()
        dispatch(monkeypatch, *argv)
        assert calls == [expected], argv
