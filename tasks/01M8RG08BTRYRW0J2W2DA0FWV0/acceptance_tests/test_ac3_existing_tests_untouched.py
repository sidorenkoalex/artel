"""Существующие тесты признака 422 и статуса CI в ветке задачи не изменены относительно main.

Группа: разовый

Зелёный с рождения: ветка задачи ещё не трогает эти файлы — тест держит запрет их правки (раздел «Не входит» SPEC) на всё время задачи.

Пути задачи — `changed_paths()` помощника пульта (закоммиченный дифф от
базы диффа плюс неотслеживаемые файлы). Зелёный прогон самих файлов
(вторая половина AC-3) держит полный набор `tests/` пульта и CI ветки:
вместе четыре файла идут около пяти с половиной минут и в предел планки
(120 с на тест) не помещаются; эта планка их не перезапускает.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import changed_paths  # noqa: E402


@pytest.mark.parametrize("path", [
    "tests/test_ci_status.py",
    "tests/test_01m44enqcrk02t2mwzb9hc3xhh_origin_push.py",
    "tests/test_01m55v7wb94c9bzxtxtth83ywv_project_gh.py",
    "tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py",
])
def test_ac3_existing_test_file_not_changed(path):
    """Файл существующего теста отсутствует среди путей, изменённых задачей.

    Ловит мутацию: разработчик чинит нестабильность правкой генератора
    идентификатора в `test_01m574a6…_actions_verdict.py` или подгоняет
    `CommitNotFoundInOriginTest` в `test_ci_status.py` — путь появляется в
    диффе задачи.
    """
    changed = changed_paths()
    assert path not in changed, f"{path} изменён задачей: {sorted(changed)}"
