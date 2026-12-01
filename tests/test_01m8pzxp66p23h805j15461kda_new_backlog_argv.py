"""Разбор `new --backlog <ключ>`: маршрутизация до `catalog.cmd_new`, отказ без значения, справка.

Группа: долгоживущий
Красен до реализации: разбор `new` не знает `--backlog` — параметр отказывает «Нераспознанный аргумент», функция заведения не вызывается; справка `new --help` и общая справка пульта параметра не называют. Методы `test_ac3_flag_without_value_refuses_with_usage` и `test_ac3_without_flag_no_backlog_keyword` зелены и до реализации: они держат отказ без вызова функции заведения и прежний состав её аргументов, которые реализация обязана сохранить.

Малый тест маршрутизации командной строки: `artel.main` с подменённым
`sys.argv` из окружения Оператора, функция заведения
`orchestrator.catalog.cmd_new` подменена записывающей заглушкой — ни git,
ни БД пульта, ни процессов. `config.ROOT` — временный каталог без `.git`
(главная копия, не рабочая копия роли). Ключи — от зерна `random`, зерно
печатается и входит в текст провала.
"""
import contextlib
import io
import random
import sys
from unittest import mock

import pytest

from orchestrator import artel, catalog, config

pytestmark = pytest.mark.size("small")

WORDS = ("наблюдение", "кандидат", "строка", "гейт", "окно", "ревью", "приёмка")


@pytest.fixture
def operator(tmp_path, monkeypatch):
    """Окружение Оператора: корень пульта — временный каталог, признаков процесса роли нет."""
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.delenv(config.ARTEL_ROLE_ENV, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    return random.Random(seed), seed


def run_main(*argv: str) -> tuple:
    """`artel.py <argv>` с подменённой функцией заведения: (вывод, исключение выхода, заглушка)."""
    out = io.StringIO()
    exit_exc = None
    with mock.patch.object(catalog, "cmd_new", return_value="01ZZZZZZZZZZZZZZZZZZZZZZZZ") as cmd_new, \
            mock.patch.object(sys, "argv", ["artel.py", *argv]), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            artel.main()
        except SystemExit as exc:
            exit_exc = exc
    text = out.getvalue()
    if exit_exc is not None and isinstance(exit_exc.code, str):
        text += "\n" + exit_exc.code
    return text, exit_exc, cmd_new


def key(rng) -> str:
    return f"{rng.choice(WORDS)} {rng.choice(WORDS)} {rng.randrange(10 ** 6)}"


@pytest.mark.parametrize("layout", ["после названия", "перед названием", "в конце, после --tz"])
def test_ac3_one_key_anywhere_reaches_cmd_new_as_list(operator, layout):
    """`--backlog <ключ>` в любом месте argv доходит до `cmd_new` именованным `backlog` — списком из одного ключа.

    Сценарий: ключ с пробелами внутри; параметр стоит сразу после
    названия, перед названием либо последним, после `--tz <файл>`. Функция
    заведения вызвана один раз, название и путь ТЗ — прежние,
    `backlog == [ключ]`.

    Ловит мутацию: параметр не снимается до разбора названия — отказ
    «Нераспознанный аргумент» или ключ принят за название; значение
    передаётся строкой, а не списком.
    """
    rng, seed = operator
    value = key(rng)
    argv = {"после названия": ["new", "Название", "--backlog", value, "--tz", "т.md"],
            "перед названием": ["new", "--backlog", value, "Название", "--tz", "т.md"],
            "в конце, после --tz": ["new", "Название", "--tz", "т.md", "--backlog", value],
            }[layout]

    text, exit_exc, cmd_new = run_main(*argv)

    assert exit_exc is None, f"зерно: {seed}; {layout}: {text}"
    cmd_new.assert_called_once()
    args, kwargs = cmd_new.call_args
    assert args[0] == "Название", f"зерно: {seed}; {cmd_new.call_args}"
    assert kwargs.get("tz_path") == "т.md", f"зерно: {seed}; {cmd_new.call_args}"
    assert kwargs.get("backlog") == [value], f"зерно: {seed}; {cmd_new.call_args}"


def test_ac3_two_keys_keep_order(operator):
    """Два параметра `--backlog` — оба ключа в порядке записи.

    Сценарий: `new "Название" --backlog <к1> --target artel --backlog <к2>`.
    `cmd_new` получает `backlog == [к1, к2]`.

    Ловит мутацию: второй ключ потерян (берётся только первое вхождение
    флага) либо порядок обращён.
    """
    rng, seed = operator
    first, second = key(rng), key(rng)
    while second == first:
        second = key(rng)

    text, exit_exc, cmd_new = run_main("new", "Название", "--backlog", first,
                                       "--target", config.DEFAULT_TARGET,
                                       "--backlog", second)

    assert exit_exc is None, f"зерно: {seed}; {text}"
    cmd_new.assert_called_once()
    assert cmd_new.call_args.kwargs.get("backlog") == [first, second], (
        f"зерно: {seed}; {cmd_new.call_args}")


def test_ac3_flag_without_value_refuses_with_usage(operator):
    """`--backlog` последним аргументом без значения — отказ с текстом использования, функция заведения не вызвана.

    Ловит мутацию: флаг без значения молча отброшен (задача заводится без
    связи) либо падает исключением индекса вместо именованного отказа.
    """
    rng, seed = operator

    text, exit_exc, cmd_new = run_main("new", "Название", "--tz", "т.md", "--backlog")

    assert exit_exc is not None and exit_exc.code not in (0, None), f"зерно: {seed}; {text}"
    assert "--backlog" in text, f"зерно: {seed}; {text}"
    assert 'new "<название>"' in text, f"зерно: {seed}; {text}"
    cmd_new.assert_not_called()


def test_ac3_without_flag_no_backlog_keyword(operator):
    """Без параметра функция заведения вызвана без именованного `backlog` — прежний состав.

    Ловит мутацию: новый именованный аргумент передаётся и без параметра
    (`backlog=[]` или `backlog=None`) — прежние сверки вызова `cmd_new`
    ломаются.
    """
    rng, seed = operator

    text, exit_exc, cmd_new = run_main("new", "Название", "--tz", "т.md",
                                       "--target", config.DEFAULT_TARGET)

    assert exit_exc is None, f"зерно: {seed}; {text}"
    cmd_new.assert_called_once()
    assert "backlog" not in cmd_new.call_args.kwargs, f"зерно: {seed}; {cmd_new.call_args}"


@pytest.mark.parametrize("argv", [["new", "--help"], ["new", "-h"], []])
def test_ac3_help_names_the_flag(operator, argv):
    """Справка `new --help` (`-h`) и общая справка пульта называют `--backlog`.

    Ловит мутацию: строка использования `new` или общая справка
    `artel.py` без нового параметра — Оператор не узнаёт о нём.
    """
    rng, seed = operator

    text, exit_exc, cmd_new = run_main(*argv)

    assert "--backlog" in text, f"зерно: {seed}; {argv}: {text}"
    cmd_new.assert_not_called()
