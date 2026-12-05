"""Граница «кодовая ветка прочитана» на выходе из `tests_writing` (AC-12).

Группа: разовый
Красен до реализации: функции scenario_limit.scenario_gate ещё нет — первое утверждение каждого теста (hasattr) падает провалом проверки.

Стенд — `ModuleSandbox` (настоящий git, `_stand.py`) с записью объявления
в журнале и полем `scenarios` в записи артели; планка стенда заменена
коммитом документов планкой `TWO_PLANK`, покрывающей AC-1 и AC-2, —
иначе задачу без кодовой ветки отклонила бы трассируемость по AC-1
раньше списка гейтов. Кодовой ветки «в git нет» — рабочая копия и ветка
удалены в git песочницы.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator.advance_gates import scenario_limit  # noqa: E402
from _stand import (GOOD_FIELD, add_field, commit_module, declare,  # noqa: E402
                    module_stand, rows_after, two_plank)

DECLARATION = "- AC-1 — связка стенда один\n- AC-2 — связка стенда два"


def test_ac12_without_code_branch_goes_to_in_dev_without_count():
    """Задача без кодовой ветки в git выходит в `in_dev` без записей гейта и без записи счёта.

    Сценарий: объявление AC-1/AC-2 и поле есть, планка покрывает оба
    критерия; рабочая копия и кодовая ветка удалены. `advance` — задача в
    `in_dev`, записей `REFUSAL_ACTION`, `GIT_REFUSAL_ACTION`,
    `COUNTED_ACTION` нет.

    Ловит мутацию: гейт добавлен в список вне ветки «кодовая ветка
    прочитана» (`if code_diff is not None`) — к исполнению списка гейт
    рабочей копии уже завёл ветку от базы, гейт видит её без отличий и
    пишет запись `COUNTED_ACTION` «сценариев 0 из 0».
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    with module_stand() as box:
        add_field(GOOD_FIELD)
        declare(box, DECLARATION)
        two_plank(box)
        box.git("worktree", "remove", "--force", str(box.wt))
        box.git("branch", "-D", box.branch)
        before = box.last_step_id()

        out = box.exit_tests_writing()

        message = "без кодовой ветки — переход в in_dev без записи счёта"
        assert box.state() == "in_dev", f"{message}: {out}"
        actions = {row["action"] for row in rows_after(box, before)}
        for action in (scenario_limit.REFUSAL_ACTION,
                       scenario_limit.GIT_REFUSAL_ACTION,
                       scenario_limit.COUNTED_ACTION):
            assert action not in actions, f"{message}: {action}: {out}"


def test_ac12_with_code_branch_over_limit_refused():
    """Та же задача с кодовой веткой из трёх сценариев с метками AC-1/AC-2 при пределе 2 — отказ, задача в `tests_writing`.

    Сценарий: вход тот же (объявление, поле, планка на оба критерия), но
    кодовая ветка есть и добавляет файл модуля с `test_ac1_a`, `test_ac1_b`,
    `test_ac2_a` (`real_git`). `advance` — отказ `REFUSAL_ACTION`, задача
    остаётся в `tests_writing`.

    Ловит мутацию: гейт снят с выхода из `tests_writing` либо стоит в
    ветке, которая при кодовой ветке не исполняется (задача в `in_dev`).
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    with module_stand() as box:
        add_field(GOOD_FIELD)
        declare(box, DECLARATION)
        two_plank(box)
        commit_module(box, [("test_ac1_a", "real_git"),
                            ("test_ac1_b", "real_git"),
                            ("test_ac2_a", "real_git")])
        before = box.last_step_id()

        out = box.exit_tests_writing()

        assert box.state() == "tests_writing", out
        assert any(row["action"] == scenario_limit.REFUSAL_ACTION
                   for row in rows_after(box, before)), out
