"""Модуль подмен дочернего pytest планки: подключается `-p _probe`.

Подмены живут только в памяти дочернего процесса — файлы `orchestrator/`
на диске не меняются (SPEC, вводная к «Критериям приёмки»). Режимы —
перечнем через запятую в `ARTEL_PROBE_MODES` (`имя` или `имя=значение`),
итоги — JSON в файл `ARTEL_PROBE_OUT`:

- `clock_shift=<с>` — с загрузки модуля (до сбора) `time.time()` идёт со
  сдвигом: пауза между двумя сборами без ожидания по реальному времени;
- `no_age_check` — мутация `_failed_age`: условие `age < 0` снято;
- `nan_mtime` — мутация `_failed_age`: нечисловое содержимое отметки
  читается временем изменения файла;
- `clock_at=<с>` — на время вызова варианта с числовым `content` часы
  `time.time()` не меньше значения и идут дальше;
- `twin_ids` — каждый id из `idgen.new_task_id` после заведения задачи
  «Живая зависимость» совпадает с её id во всех знаках, кроме последнего;
- `shortest_prefix` — `unique_prefix` берёт нижнюю границу случайной
  длины, выбор формы ссылки — префикс;
- `raw_merge_after` — мутация: `merge_after.check` возвращает элементы
  как есть вместо найденных полных id.
"""
import contextlib
import json
import os
import time
from unittest import mock

import pytest

DEPENDENCY_TITLE = "Живая зависимость"


def _modes() -> dict:
    out = {}
    for part in os.environ.get("ARTEL_PROBE_MODES", "").split(","):
        name, _, value = part.strip().partition("=")
        if name:
            out[name] = value
    return out


MODES = _modes()
RECORD = {"modes": MODES, "reports": [], "picks": [], "twins": [],
          "dependency": None}
_REAL_TIME = time.time

if "clock_shift" in MODES:
    _SHIFT = float(MODES["clock_shift"])
    time.time = lambda: _REAL_TIME() + _SHIFT


def _read_mark(mark: str):
    try:
        with open(mark, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return None


def _age_without_negative_check(mark: str):
    from orchestrator import acceptance
    text = _read_mark(mark)
    if text is None:
        return None
    try:
        age = time.time() - float(text)
    except ValueError:
        age = None
    if age is None or age != age:
        acceptance._remove_tree(mark)
        return None
    return age


def _age_nonnumeric_by_mtime(mark: str):
    from orchestrator import acceptance
    text = _read_mark(mark)
    if text is None:
        return None
    try:
        age = time.time() - float(text)
    except ValueError:
        age = time.time() - os.path.getmtime(mark)
    if age != age or age < 0:
        acceptance._remove_tree(mark)
        return None
    return age


def _content(item):
    callspec = getattr(item, "callspec", None)
    return callspec.params.get("content") if callspec else None


def _arm_twins(stack):
    from orchestrator import idgen, store
    real_insert, real_new = store.insert_task, idgen.new_task_id
    used = set()

    def insert(conn, task_id, title, *args, **kwargs):
        if title == DEPENDENCY_TITLE and RECORD["dependency"] is None:
            RECORD["dependency"] = task_id
        return real_insert(conn, task_id, title, *args, **kwargs)

    def new_id():
        dep = RECORD["dependency"]
        if dep is None:
            return real_new()
        for ch in idgen._ENCODING:
            twin = dep[:-1] + ch
            if twin != dep and twin not in used:
                used.add(twin)
                RECORD["twins"].append(twin)
                return twin
        raise RuntimeError("подмена id: знаки последней позиции исчерпаны")

    stack.enter_context(mock.patch.object(store, "insert_task", insert))
    stack.enter_context(mock.patch.object(idgen, "new_task_id", new_id))


def _arm_shortest(stack, item):
    module = item.module
    real_unique = module.unique_prefix

    def shortest(stand, task_id):
        rng = stand.rng
        rng.randint = lambda low, high: low
        try:
            prefix = real_unique(stand, task_id)
        finally:
            del rng.randint
        RECORD["picks"].append(
            {"dependency": task_id, "prefix": prefix, "chosen": None})
        return prefix

    # Выбор формы подменяется до вызова метода: `stand.rng.choice` в
    # выражении метода берётся раньше, чем вычисляется `unique_prefix`.
    rng = item.funcargs["stand"].rng
    real_choice = rng.choice

    def choice(seq):
        for pick in RECORD["picks"]:
            if pick["chosen"] is None and pick["prefix"] in seq:
                pick["chosen"] = pick["prefix"]
                return pick["prefix"]
        return real_choice(seq)

    stack.enter_context(mock.patch.object(rng, "choice", choice, create=True))
    stack.enter_context(mock.patch.object(module, "unique_prefix", shortest))


def _arm_raw_merge_after(stack):
    from orchestrator import merge_after
    real_check = merge_after.check

    def raw(conn, task_id, items, *args, **kwargs):
        ids, reasons = real_check(conn, task_id, items, *args, **kwargs)
        return (list(items) if not reasons else ids), reasons

    stack.enter_context(mock.patch.object(merge_after, "check", raw))


def _arm(stack, item):
    if "no_age_check" in MODES or "nan_mtime" in MODES:
        from orchestrator import acceptance
        fake = (_age_without_negative_check if "no_age_check" in MODES
                else _age_nonnumeric_by_mtime)
        stack.enter_context(mock.patch.object(acceptance, "_failed_age", fake))
    content = _content(item)
    if "clock_at" in MODES and isinstance(content, str) and content.isdigit():
        offset = float(MODES["clock_at"]) - _REAL_TIME()
        stack.enter_context(mock.patch.object(
            time, "time", lambda: _REAL_TIME() + offset))
    if "twin_ids" in MODES:
        _arm_twins(stack)
    if "shortest_prefix" in MODES:
        _arm_shortest(stack, item)
    if "raw_merge_after" in MODES:
        _arm_raw_merge_after(stack)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    with contextlib.ExitStack() as stack:
        _arm(stack, item)
        yield


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" or report.failed:
        RECORD["reports"].append({
            "nodeid": report.nodeid, "when": report.when,
            "outcome": report.outcome, "content": _content(item),
            "text": report.longreprtext})


def pytest_sessionfinish(session):
    path = os.environ.get("ARTEL_PROBE_OUT")
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(RECORD, fh, ensure_ascii=False)
