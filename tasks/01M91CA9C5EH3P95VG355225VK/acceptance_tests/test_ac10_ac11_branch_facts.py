"""Факты задачи о ветке: функции признака на реальном дереве tests/ и
состав диффа (новый модуль никем не подключён).

Группа: разовый
Красен до реализации: модуля orchestrator/advance_gates/scenario_limit.py на ветке ещё нет — первое утверждение каждого теста (find_spec либо путь среди changed_paths) падает AssertionError.
"""

import importlib.util
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _pult import CODE_ROOT, DIFF_BASE, changed_paths  # noqa: E402

if CODE_ROOT not in sys.path:
    sys.path.insert(0, CODE_ROOT)

MODULE = "orchestrator.advance_gates.scenario_limit"
NEW_PATH = "orchestrator/advance_gates/scenario_limit.py"
RULES = {"fixtures": ("real_git", "origin_real_git"),
         "sandboxes": ("RealGitSandbox",),
         "launchers": ("subprocess.run", "subprocess.Popen"),
         "max_variants": None}


def test_ac10_scenario_functions_on_real_tests_tree():
    """Признак и число вариантов на каждом tests/test_*.py дерева ветки.

    Обе функции исполняются на всех файлах с `load` (чтение модулей
    `tests/<модуль>.py` рабочей копии ветки) и без него; исключений нет,
    сценариев с `load` не меньше 2000 и строго больше, чем без `load`.

    Ловит мутацию: разбор падает на конструкции, которой нет в малых
    литералах AC-2 — AC-5; `load` не используется либо наследники
    песочницы через промежуточный класс другого файла теряются (число с
    `load` не больше числа без него); песочница или фикстура перечня не
    распознаётся вовсе (число ниже 2000).
    """
    assert importlib.util.find_spec(MODULE) is not None, \
        "модуля orchestrator/advance_gates/scenario_limit.py нет"
    from orchestrator.advance_gates import scenario_limit
    from scripts import guard

    root = Path(CODE_ROOT)

    def load(rel):
        path = root / rel
        return path.read_text(encoding="utf-8") if path.is_file() else None

    files = sorted((root / "tests").glob("test_*.py"))
    functions = with_load = without_load = 0
    for path in files:
        rel = path.relative_to(root).as_posix()
        source = path.read_text(encoding="utf-8")
        names = list(guard.qualified_test_methods(source))
        functions += len(names)
        found = scenario_limit.scenario_functions(source, rel, RULES, load)
        with_load += len(found)
        without_load += len(scenario_limit.scenario_functions(
            source, rel, RULES))
        # Число вариантов — у сценариев (как в узле проверки) и у первой
        # тестовой функции файла, чтобы разбор прошёл по каждому файлу:
        # вызов на каждую функцию разбирает файл заново и упирается в
        # таймаут прогона.
        for name in dict.fromkeys(list(found) + names[:1]):
            count = scenario_limit.variant_count(source, name)
            assert count is None or isinstance(count, int), (rel, name)
    print(f"файлов {len(files)}, тестовых функций {functions}, "
          f"сценариев с load {with_load}, без load {without_load}")
    assert with_load >= 2000, with_load
    assert with_load > without_load, (with_load, without_load)


def _in_base(rel: str) -> bool:
    """Путь `rel` есть в дереве базы диффа задачи."""
    proc = subprocess.run(
        ["git", "-C", CODE_ROOT, "cat-file", "-e", f"{DIFF_BASE}:{rel}"],
        capture_output=True, timeout=60, start_new_session=True)
    return proc.returncode == 0


def test_ac11_new_module_only_and_not_wired():
    """Дифф ветки: новый модуль есть, прежние файлы не тронуты, вызовов нет.

    Ловит мутацию: новый модуль подключён к коду пульта (имя
    `scenario_limit`/`scenario_functions` в прежнем `orchestrator/*.py`);
    правка `orchestrator/targets.py`, `orchestrator/project_profile.py`,
    `scripts/guard.py` или существующего файла tests/; новый модуль не
    написан либо лежит под другим путём.
    """
    paths = changed_paths()
    assert NEW_PATH in paths, f"{NEW_PATH} нет среди путей диффа ветки"
    assert DIFF_BASE, "база диффа не определена"

    stray = [p for p in paths
             if p.startswith(("orchestrator/", "scripts/")) and p != NEW_PATH]
    assert stray == [], stray
    touched_tests = [p for p in paths
                     if p.startswith("tests/") and _in_base(p)]
    assert touched_tests == [], touched_tests

    root = Path(CODE_ROOT)
    wired = []
    for path in sorted((root / "orchestrator").rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        if rel == NEW_PATH or "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        if "scenario_limit" in text or "scenario_functions" in text:
            wired.append(rel)
    assert wired == [], wired
