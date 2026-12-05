"""Общий код разовых тестов планки: стенд выхода из `tests_writing` с
файлом модуля в зонах (`ModuleSandbox` из
`tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py`, настоящий git) и
тексты его входов. Новых стендов нет: здесь только сборка сценария поверх
существующего.

Имена, которые вводит задача (`scenario_limit.COUNTED_ACTION` и прочие),
здесь читаются только внутри функций: на коде базы модуль импортируется,
а тест сначала утверждает наличие нового имени.
"""
import contextlib

from orchestrator import config, store
from orchestrator.advance_gates import scenario_limit
from tests.test_01m8se352g4bym2tdh4ghyyn86_module_exit import (
    CLASSY, SHARED, TWO_PLANK, ModuleSandbox)

MODULE = "tests/test_scen_flow.py"  # новый файл модуля кодовой ветки
PLANK = "acceptance_tests/test_ac1_plank.py"  # планка стенда
GOOD_FIELD = "    scenarios:\n      fixtures: [real_git]\n"
BAD_FIELD = "    scenarios: {fixtures: 5}\n"  # yamlmini: строка, не отображение
BROKEN_TARGETS = "targets: [не закрыто\n"  # targets.target → TargetsError

FUNCTION = '''

def {name}({param}):
    """Функция стенда {name}.

    Ловит мутацию: фикстура стенда.
    """
    assert {check}
'''


@contextlib.contextmanager
def module_stand():
    """`ModuleSandbox` после `setUp`; уборка — при любом исходе."""
    box = ModuleSandbox()
    try:
        box.setUp()
        yield box
    finally:
        box.doCleanups()


def add_field(text: str) -> None:
    """Дописывает строки `text` к записи артели — последней записи
    `targets.yaml` песочницы."""
    old = config.TARGETS.read_text(encoding="utf-8").rstrip("\n")
    config.TARGETS.write_text(old + "\n" + text, encoding="utf-8")


def declare(box, text: str) -> None:
    """Запись объявления гейта SPEC в журнале задачи стенда."""
    store.journal(store.db(), box.TASK, "operator",
                  scenario_limit.DECLARED_ACTION, text)


def module_text(functions) -> str:
    """Файл модуля: строка группы и функции `(имя, фикстура либо "")`."""
    text = '"""Файл модуля сценариев стенда.\n\nГруппа: долгоживущий\n"""\n'
    for name, param in functions:
        check = f"{param} is not None" if param else "1 + 1 == 2"
        text += FUNCTION.format(name=name, param=param, check=check)
    return text


def commit_module(box, functions, rel: str = MODULE) -> None:
    """Коммит кодовой ветки: новый файл модуля `rel` в зонах задачи."""
    box.set_row(zones=f"{SHARED}, {CLASSY}, {rel}")
    box.wt_commit({rel: module_text(functions)})


def two_plank(box) -> None:
    """Планка стенда заменена планкой, покрывающей AC-1 и AC-2."""
    box.artifact_commit({PLANK: TWO_PLANK}, "планка покрывает AC-1 и AC-2")


def rows_after(box, step_id: int) -> list:
    """Записи журнала задачи стенда после записи `step_id`."""
    return [dict(row) for row in store.task_steps(store.db(), box.TASK)
            if row["id"] > step_id]


def gate_actions() -> tuple:
    """Четыре действия журнала гейта предела сценариев."""
    return (scenario_limit.REFUSAL_ACTION, scenario_limit.GIT_REFUSAL_ACTION,
            scenario_limit.RECORD_REFUSAL_ACTION,
            scenario_limit.COUNTED_ACTION)
