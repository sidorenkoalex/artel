"""AC-22: приспособление тестов перечней 1 и 2 требования 7 к новой проверке
`approve` — только подготовка стенда; утверждения и вызовы `approve` равны
базе ветки; декоратор подмены `approve_refuses` — только у теста третьей
формы; все 84 теста зелёные, и настоящая проверка ни разу не отказала.

Группа: разовый

Красен до реализации: модуля `orchestrator.manual_check` ещё нет — первая
строка теста `assert importlib.util.find_spec(…) is not None` падает
провалом проверки.

Сравнение — по каждому тесту перечней (не по файлу целиком): синтаксические
деревья функции или метода на базе диффа задачи (`git show <база>:<путь>`)
и в рабочей копии кода. `ArtelMergeTest::test_ac2_…` в перечнях нет — его
правку держит AC-17. Прогон — pytest в рабочей копии кода, узлы перечней
по кругу в несколько одновременных процессов, с плагином `_probe_plugin`:
возврат каждого исполнения настоящей `approve_refuses` записывает
профилировщик.
"""
import ast
import importlib.util
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _lists import AC2_CLOSING, AC11_CLOSING, ALL, CLOSING, split  # noqa: E402
from _run import (approve_calls, assertions, base_text, body_skips,  # noqa: E402
                  find_class, find_function, head_text, mentions_name,
                  patches_approve_refuses, run_pytest, skip_marks,
                  iter_test_functions)


@pytest.mark.timeout(280)
def test_ac22_listed_tests_keep_assertions_and_approve_calls_and_are_green():
    """Тесты перечней: (а) утверждения, вызовы `approve` и отсутствие
    пропуска — как на базе; подмена `approve_refuses` декоратором — ровно
    у `test_ac11_unreadable_docs_ref_refuses`, не в `MergeSandbox.setUp`/
    `make_task` и не в `test_ac2_…`; (б) все 84 зелёные, ни один вызов
    настоящей `approve_refuses` не вернул `True`.

    Ловит мутацию: краснеющий тест «починен» правкой утверждения или
    вызова `approve`; тест удалён, переименован или помечен пропуском;
    тест перечня 2 зелёный, но его путь отрезан отказом новой проверки
    (`approve_refuses` вернула `True`); подмена накрыла `test_ac2_…` через
    подготовку файла; декоратор подмены у теста, не названного в SPEC.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    paths = sorted({split(node)[0] for node in ALL})
    base_trees, head_trees = {}, {}
    for path in paths:
        base, head = base_text(path), head_text(path)
        assert base is not None, f"{path}: файла нет на базе"
        assert head is not None, f"{path}: файл удалён"
        base_trees[path], head_trees[path] = ast.parse(base), ast.parse(head)

    # (а) — по каждому тесту перечней.
    problems = []
    for key in sorted({split(node) for node in ALL}, key=str):
        path, cls, name = key
        label = "::".join(p for p in (path, cls, name) if p)
        base_fn, base_chain = find_function(base_trees[path], cls, name)
        head_fn, head_chain = find_function(head_trees[path], cls, name)
        if base_fn is None:
            problems.append(f"{label}: нет на базе")
            continue
        if head_fn is None:
            problems.append(f"{label}: удалён или переименован")
            continue
        if assertions(base_fn) != assertions(head_fn):
            problems.append(f"{label}: утверждения отличаются от базы")
        if approve_calls(base_fn) != approve_calls(head_fn):
            problems.append(f"{label}: вызовы approve отличаются от базы")
        if skip_marks([head_fn, *head_chain]) != skip_marks([base_fn, *base_chain]) \
                or body_skips(head_fn) != body_skips(base_fn):
            problems.append(f"{label}: помечен пропуском")
    assert problems == [], "\n".join(problems)

    closing = head_trees[CLOSING]
    ac11_path, ac11_cls, ac11_name = split(AC11_CLOSING)
    ac11, _ = find_function(closing, ac11_cls, ac11_name)
    assert any(patches_approve_refuses(d) for d in ac11.decorator_list), \
        "у test_ac11_unreadable_docs_ref_refuses нет декоратора подмены approve_refuses"
    sandbox = find_class(closing, "MergeSandbox")
    assert sandbox is not None
    for node in sandbox.body:
        if isinstance(node, ast.FunctionDef) and node.name in ("setUp", "make_task"):
            assert not mentions_name(node, "approve_refuses"), \
                f"MergeSandbox.{node.name} несёт подмену approve_refuses"
    _p, ac2_cls, ac2_name = split(AC2_CLOSING)
    ac2, _ = find_function(closing, ac2_cls, ac2_name)
    assert ac2 is not None and not mentions_name(ac2, "approve_refuses"), \
        "test_ac2_… несёт подмену approve_refuses"

    decorated = []
    for path in paths:
        for qualname, node in iter_test_functions(head_trees[path]):
            if any(patches_approve_refuses(d) for d in node.decorator_list):
                decorated.append(f"{path}::{qualname}")
    assert decorated == [AC11_CLOSING], decorated

    # (б) — прогон всех тестов перечней.
    run = run_pytest(ALL, shards=8, limit=250)
    not_green = [node for node in ALL if run.outcomes.get(node) != "passed"]
    assert not_green == [], f"не зелёные: {not_green}\n{run.tail()}"
    assert "True" not in run.calls, \
        f"настоящая approve_refuses отказала в прогоне перечней: {run.calls}"
