"""AC-17: правка `ArtelMergeTest::test_ac2_closing_retro_carries_outcome_cost_and_counters`
(требование 5) — только вызовы `manual-check` до `approve` и утверждения их
успеха, утверждения базы на месте; функция зелёная на закреплённом входе с
`manual >= 1`.

Группа: разовый

Красен до реализации: модуля `orchestrator.manual_check` ещё нет — первая
строка теста `assert importlib.util.find_spec(…) is not None` падает
провалом проверки.

Сравнение — синтаксические деревья функции на базе диффа задачи
(`git show <база>:<путь>`) и в рабочей копии кода; прогон — pytest в
рабочей копии кода с плагином `_probe_plugin` (зерно стенда закреплено
литералом `_run.CLOSING_SEED`, число пометок manual планки стенда плагин
записывает из вызова `plank_text`).
"""
import ast
import difflib
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _lists import AC2_CLOSING, CLOSING, split  # noqa: E402
from _run import (CLOSING_SEED, approve_calls, assertions, base_text,  # noqa: E402
                  find_function, head_text, is_assertion, run_pytest, skip_marks)


def _has_manual_check(node) -> bool:
    return any(isinstance(sub, ast.Constant) and sub.value == "manual-check"
               for sub in ast.walk(node))


def _has_assertion(node) -> bool:
    return any(is_assertion(sub) for sub in ast.walk(node))


def _is_subsequence(part: list, whole: list) -> bool:
    it = iter(whole)
    return all(item in it for item in part)


def test_ac17_closing_test_adds_only_manual_check_and_is_green_with_manual():
    """Правка теста закрытия: (а) утверждения базы на месте без изменений,
    добавлены только вызовы `manual-check` перед `approve` и утверждения;
    (б) функция зелёная на зерне стенда с пометками manual в планке.

    Ловит мутацию: правка ослабила или переписала утверждение базы (строки
    RETRO, исход `done`); вызов `approve` изменён; прогон при `manual = 0`
    проходит без отметок, а при `manual >= 1` функция красна.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    path, cls, name = split(AC2_CLOSING)
    assert path == CLOSING
    base, head = base_text(path), head_text(path)
    assert base is not None and head is not None, path
    base_fn, base_chain = find_function(ast.parse(base), cls, name)
    head_fn, head_chain = find_function(ast.parse(head), cls, name)
    assert base_fn is not None, "функции нет на базе"
    assert head_fn is not None, "функция удалена или переименована"

    # (а) — утверждения и вызовы approve базы на месте, без изменений.
    base_asserts, head_asserts = assertions(base_fn), assertions(head_fn)
    assert _is_subsequence(base_asserts, head_asserts), \
        "утверждение базы изменено или удалено"
    assert len(head_asserts) > len(base_asserts), \
        "успех вызовов manual-check не утверждается"
    assert approve_calls(base_fn) == approve_calls(head_fn), \
        "вызов approve изменён"
    assert skip_marks([head_fn, *head_chain]) == skip_marks([base_fn, *base_chain]), \
        "функция помечена пропуском"
    base_body = [ast.dump(s) for s in base_fn.body]
    head_body = [ast.dump(s) for s in head_fn.body]
    opcodes = difflib.SequenceMatcher(a=base_body, b=head_body,
                                      autojunk=False).get_opcodes()
    changed = [op for op in opcodes if op[0] in ("replace", "delete")]
    assert changed == [], f"операторы базы изменены или удалены: {changed}"
    inserted = [i for tag, _a1, _a2, b1, b2 in opcodes if tag == "insert"
                for i in range(b1, b2)]
    approve_at = min(i for i, stmt in enumerate(head_fn.body)
                     if approve_calls(stmt))
    assert any(_has_manual_check(head_fn.body[i]) for i in inserted), \
        "вызовов manual-check нет"
    assert any(_has_assertion(head_fn.body[i]) for i in inserted), \
        "успех вызовов manual-check не утверждается"
    for i in inserted:
        stmt = head_fn.body[i]
        assert i < approve_at, f"добавлено после approve: {ast.unparse(stmt)}"
        assert not approve_calls(stmt), f"добавлен approve: {ast.unparse(stmt)}"

    # (б) — прогон на закреплённом входе с manual >= 1.
    run = run_pytest([AC2_CLOSING], seed=CLOSING_SEED, limit=110)
    assert run.plank, f"планка стенда не построена: {run.tail()}"
    assert run.plank[-1][1] >= 1, f"при зерне {CLOSING_SEED} manual = 0: {run.plank}"
    assert run.outcomes.get(AC2_CLOSING) == "passed", run.tail()
