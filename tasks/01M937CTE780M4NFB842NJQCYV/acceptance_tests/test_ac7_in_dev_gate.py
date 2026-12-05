"""Гейт предела сценариев на переходе `in_dev → verifying` (AC-7).

Группа: разовый
Красен до реализации: функции scenario_limit.scenario_gate ещё нет — первое утверждение теста (hasattr) падает провалом проверки, а переход in_dev → verifying гейта не зовёт.

Стенд — `ModuleSandbox` (настоящий git, `_stand.py`); переход из `in_dev`
— `advance_in_dev` того же стенда (гейты вне предмета подменены проходом
в самом стенде, гейт формы, гейт по исходам и прогон приёмки — настоящие).
Фикстура перечня — `tmp_path`: она есть в наборе песочницы, поэтому без
гейта ветка доходит до `verifying` (проверено опытом на коде базы), и
вызов гейта вне `if _run_gates(...)` виден по состоянию задачи.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator.advance_gates import scenario_limit  # noqa: E402
from _stand import (MODULE, add_field, commit_module, declare,  # noqa: E402
                    module_stand, rows_after)

DEV_FILE = "tests/test_dev_extra.py"  # файл разработчика, не в перечне лока
DEV_TEXT = '''"""Тест разработчика."""


def test_dev_flow(tmp_path):
    """Сценарий разработчика без метки критерия.

    Ловит мутацию: фикстура стенда.
    """
    assert tmp_path is not None
'''


def test_ac7_in_dev_refused_over_limit_then_counted_after_removal():
    """Третий сценарий без метки, добавленный разработчиком, останавливает `in_dev → verifying`; после его удаления — запись счёта.

    Сценарий: запись артели с полем `scenarios` (`fixtures: [tmp_path]`),
    в журнале — объявление AC-1 и AC-2; test_author добавляет файл модуля
    с `test_ac1_one(tmp_path)` и `test_ac2_two(tmp_path)`, выход в
    `in_dev`; разработчик коммитом добавляет `test_dev_flow(tmp_path)` в
    отдельный файл. `advance` из `in_dev`: задача в `in_dev`, записи
    перехода в `verifying` нет, есть отказ `REFUSAL_ACTION` от «fsm»,
    деталь называет три узла и «без метки критерия» у третьего. Разработчик
    удаляет файл — `advance`: отказа этого действия нет, есть запись
    `COUNTED_ACTION` с «сценариев 2 из».

    Ловит мутацию: гейт не подключён к `in_dev → verifying` (задача в
    `verifying`, отказа нет); гейт вызван, но исход не возвращён переходу
    (отказ записан, а задача ушла в `verifying`); сценарий разработчика без
    метки в счёт не идёт (нет третьего узла и находки); запись счёта не
    пишется при проходе.
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    with module_stand() as box:
        add_field("    scenarios:\n      fixtures: [tmp_path]\n")
        declare(box, "- AC-1 — связка стенда один\n- AC-2 — связка стенда два")
        commit_module(box, [("test_ac1_one", "tmp_path"),
                            ("test_ac2_two", "tmp_path")])
        out = box.exit_tests_writing()
        assert box.state() == "in_dev", out

        box.wt_commit({DEV_FILE: DEV_TEXT})
        before = box.last_step_id()
        out = box.advance_in_dev()

        assert box.state() == "in_dev", out
        rows = rows_after(box, before)
        assert not any(row["action"] == "state -> verifying" for row in rows), out
        refusals = [row for row in rows
                    if row["action"] == scenario_limit.REFUSAL_ACTION]
        assert len(refusals) == 1, out
        assert refusals[0]["actor"] == "fsm"
        detail = refusals[0]["detail"] or ""
        for node in (f"{MODULE}::test_ac1_one", f"{MODULE}::test_ac2_two",
                     f"{DEV_FILE}::test_dev_flow"):
            assert node in detail, (node, detail)
        assert any(f"{DEV_FILE}::test_dev_flow" in part
                   and "без метки критерия" in part
                   for part in detail.split("; ")), detail

        box.wt_commit(remove=[DEV_FILE])
        before = box.last_step_id()
        out = box.advance_in_dev()

        rows = rows_after(box, before)
        assert not any(row["action"] == scenario_limit.REFUSAL_ACTION
                       for row in rows), out
        counted = [row["detail"] or "" for row in rows
                   if row["action"] == scenario_limit.COUNTED_ACTION]
        assert counted and "сценариев 2 из" in counted[-1], out
