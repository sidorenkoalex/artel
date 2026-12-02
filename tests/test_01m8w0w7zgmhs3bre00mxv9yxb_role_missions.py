"""Миссии test_author и аналитика без противоречий скилам: пункт 2а артели называет дописывание в файл тестов модуля, пункт 2 — стиль pytest, бюджет аналитика — в обе стороны в пределах потолка ролей.

Группа: долгоживущий
Красен до реализации: в `orchestrator/role_prompt.py` нет публичной `long_lived_author_note` (первый `assert hasattr` AC-1/AC-2 проваливается), пункт 2 задания test_author требует «unittest … метод test_ac<n>_», а миссия аналитика — «budget_usd … только вниз от дефолта».

Миссии собираются публичным `role_prompt.mission_brief_package` по строке
задачи из БД песочницы (фикстура `tmp_root`, `tests.sandbox.TmpRootTest`);
брифы ролей (`brief.*`) подменены пустыми — предмет только текст миссии.
Внешний проект — запись с `test_profile` в `config.TARGETS` песочницы и её
клон. Идентификаторы задач, ветки, каталоги и примеры путей — из `random`,
зерно печатается и входит в текст каждого провала.
"""
import random
from unittest import mock

import pytest

from orchestrator import brief, config, review, role_prompt, store
from tests.sandbox import artel_target_entry, make_project_repo

CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
LETTERS = "abcdefghijkmnpqrstuvwxyz"
ARTEL = config.DEFAULT_TARGET
# Каталог документов задач — без литерала с косой чертой (правило
# долгоживущего файла).
TASKS_DIR = "tasks"

SLED_ENTRY = """  {name}:
    forge: github
    url: file:///nonexistent/{name}
    base: {base}
    token_slot: {name}-token
    no_paths: []
    project_skills: []
    merge_gate: operator
    test_profile:
      command: [python3, -m, pytest]
      long_lived_dir: backend/tests
      long_lived_name: test_<id>_<name>.py
      weakening_scope: [backend/tests/**/*.py]
      mutation_claim_scope: [backend/tests/test_*.py]
      report: junit-xml
      install: []
"""

ARTEL_2A_REQUIRED = ("дописывать тестовые функции", "файл тестов модуля",
                     "точным путём в зонах SPEC", "skills/test-authoring.md",
                     "пульт откатит")


@pytest.fixture
def seed():
    value = random.randrange(1 << 30)
    print(f"зерно: {value}")
    return value


@pytest.fixture
def quiet_briefs():
    """Брифы ролей и ревью-пакет подменены пустыми: предмет — миссия."""
    patchers = (
        mock.patch.object(brief, "analyst_map_component", return_value=""),
        mock.patch.object(brief, "test_author_answer_component",
                          return_value=None),
        mock.patch.object(brief, "developer_brief", return_value=""),
        mock.patch.object(brief, "spec_auditor_brief", return_value=""),
        mock.patch.object(brief, "step_notes_block", return_value=""),
        mock.patch.object(review, "review_package", return_value=""),
        mock.patch.object(review, "previous_verdict_sha", return_value=""))
    for patcher in patchers:
        patcher.start()
    yield
    for patcher in reversed(patchers):
        patcher.stop()


@pytest.fixture
def world(tmp_root, quiet_briefs, seed):
    """Песочница с БД и `targets.yaml` (артель + внешний проект с
    `test_profile` и клоном); ничего не утверждает."""
    rng = random.Random(seed)
    store.create_schema(store.db())
    sled = "s" + word(rng)
    config.TARGETS.write_text(
        "targets:\n" + artel_target_entry()
        + SLED_ENTRY.format(name=sled, base=config.MAIN_BRANCH),
        encoding="utf-8")
    make_project_repo(sled, origin=False)
    return {"rng": rng, "seed": seed, "conn": store.db(), "sled": sled}


def word(rng: random.Random, size: int = 6) -> str:
    return "".join(rng.choice(LETTERS) for _ in range(size))


def ulid(rng: random.Random) -> str:
    return "01" + "".join(rng.choice(CROCKFORD) for _ in range(24))


def mission(world: dict, target: str, role: str) -> tuple:
    """(миссия роли, id задачи) свежей задачи проекта `target`."""
    rng = world["rng"]
    task_id = ulid(rng)
    branch = f"task/{task_id.lower()}-{word(rng)}"
    store.insert_task(world["conn"], task_id, "Учебная задача", "tests_writing",
                      branch, target, config.DEFAULT_BUDGET_USD)
    t = store.get_task(world["conn"], task_id)
    text, _brief, _package = role_prompt.mission_brief_package(
        world["conn"], task_id, t, role, f"/tmp/cwd-{word(rng)}")
    return text, task_id


def old_point_2a(task_ref: str, long_lived) -> str:
    """Эталон пункта 2а, снятый с `_long_lived_author_note` кода базы."""
    directory, example, _star, has_dir = long_lived
    dir_note = (f"; <каталог> — каталог модуля: ноль или больше подкаталогов "
                f"{directory}/, ни один не начинается с точки"
                if has_dir else "")
    return (
        "2а) Долгоживущий файл (`Группа: долгоживущий`, "
        "skills/test-authoring.md) пиши не в каталог приёмочных тестов, "
        f"а в каталог {directory}/ кодовой ветки, с именем "
        f"{example} (<имя> — строчные латинские буквы, "
        f"цифры, подчёркивание{dir_note}). Существующие файлы {directory}/ "
        "не трогай — их правку, переименование и удаление, как и любую другую "
        f"правку вне {task_ref}/, пульт откатит; свои новые файлы с этим "
        "префиксом он сам закоммитит в ветку на чекпоинте шага.\n")


def artel_long_lived(low: str) -> tuple:
    return ("tests", f"tests/test_{low}_<имя>.py", f"tests/test_{low}_*.py",
            False)


# ---------------------------------------------------------------- AC-1

@pytest.mark.parametrize("has_dir", [False, True])
def test_ac1_artel_point_2a_names_appending(world, has_dir):
    """Пункт 2а артели называет дописывание в файл тестов модуля, и задание test_author артели несёт ровно его.

    Сценарий: на нескольких случайных id задачи и примерах пути вывод
    `long_lived_author_note(<ref>, long_lived, True)` с каталогом `tests`
    содержит все обязательные фрагменты требования 1 и не содержит
    «Существующие файлы tests/ не трогай»; затем у свежей задачи артели
    задание test_author содержит этот вывод для её `long_lived` и не
    содержит вывода с `artel=False`.

    Ловит мутацию: пункт 2а не изменён — фрагмента «дописывать тестовые
    функции» нет, запрет «Существующие файлы tests/ не трогай» остался;
    признак артели перепутан — `mission_brief_package` зовёт функцию с
    `artel=False` (или с инверсией), и задание артели несёт прежний пункт.
    """
    seed = world["seed"]
    assert hasattr(role_prompt, "long_lived_author_note"), (
        f"зерно: {seed}; нет публичной role_prompt.long_lived_author_note")
    rng = world["rng"]
    for _ in range(3):
        low = ulid(rng).lower()
        task_ref = f"{TASKS_DIR}/{ulid(rng)}"
        long_lived = ("tests", f"tests/test_{low}_<имя>.py",
                      f"tests/test_{low}_*.py", has_dir)
        note = role_prompt.long_lived_author_note(task_ref, long_lived, True)
        for fragment in ARTEL_2A_REQUIRED:
            assert fragment in note, (
                f"зерно: {seed}; во фрагменте нет «{fragment}»:\n{note}")
        assert "Существующие файлы tests/ не трогай" not in note, (
            f"зерно: {seed}; запрет остался:\n{note}")
    for _ in range(2):
        text, task_id = mission(world, ARTEL, "test_author")
        task_ref = f"{TASKS_DIR}/{task_id}"
        long_lived = artel_long_lived(task_id.lower())
        note = role_prompt.long_lived_author_note(task_ref, long_lived, True)
        other = role_prompt.long_lived_author_note(task_ref, long_lived, False)
        assert note and note in text, (
            f"зерно: {seed}; задание артели не несёт пункт 2а "
            f"artel=True:\n{note}\nзадание:\n{text}")
        assert other not in text, (
            f"зерно: {seed}; задание артели несёт пункт 2а "
            f"artel=False:\n{text}")


# ---------------------------------------------------------------- AC-2

@pytest.mark.parametrize("has_dir", [False, True])
def test_ac2_external_point_2a_unchanged(world, has_dir):
    """Пункт 2а внешнего проекта — байт в байт эталон базы; без `long_lived` — пустая строка при обоих значениях признака.

    Сценарий: на случайных каталогах, примерах пути и id задачи вывод
    `long_lived_author_note(<ref>, long_lived, False)` равен эталону,
    снятому с `_long_lived_author_note` базы (с фразой о `<каталог>` при
    шаблоне с `<dir>` и без неё); `long_lived=None` даёт «» и при
    `artel=True`, и при `artel=False`; задание test_author задачи
    внешнего проекта с `test_profile` содержит прежний пункт 2а.

    Ловит мутацию: дописывание обещано внешнему проекту, где чекпоинт его
    откатит — `artel` не учитывается и новый текст идёт всем; фраза о
    `<каталог>` потеряна при новой ветке; при `None` возвращается непустой
    текст для артели.
    """
    seed = world["seed"]
    assert hasattr(role_prompt, "long_lived_author_note"), (
        f"зерно: {seed}; нет публичной role_prompt.long_lived_author_note")
    rng = world["rng"]
    for _ in range(3):
        directory = f"{word(rng, 4)}/{word(rng, 5)}"
        low = ulid(rng).lower()
        task_ref = f"{TASKS_DIR}/{ulid(rng)}"
        example = (f"{directory}/<каталог>/{low}_<имя>.test.js" if has_dir
                   else f"{directory}/test_{low}_<имя>.py")
        long_lived = (directory, example, example.replace("<имя>", "*"),
                      has_dir)
        expected = old_point_2a(task_ref, long_lived)
        got = role_prompt.long_lived_author_note(task_ref, long_lived, False)
        assert got == expected, (
            f"зерно: {seed}; ожидалось:\n{expected!r}\nполучено:\n{got!r}")
        for artel in (True, False):
            empty = role_prompt.long_lived_author_note(task_ref, None, artel)
            assert empty == "", (
                f"зерно: {seed}; при long_lived=None и artel={artel}: "
                f"{empty!r}")
    text, task_id = mission(world, world["sled"], "test_author")
    low = task_id.lower()
    expected = old_point_2a(
        f"{TASKS_DIR}/{task_id}",
        ("backend/tests", f"backend/tests/test_{low}_<имя>.py",
         f"backend/tests/test_{low}_*.py", False))
    assert expected in text, (
        f"зерно: {seed}; задание внешнего проекта без прежнего пункта 2а:\n"
        f"{expected}\nзадание:\n{text}")


# ---------------------------------------------------------------- AC-3

@pytest.mark.parametrize("kind", ["artel", "test_profile"])
def test_ac3_point_2_names_pytest_style(world, kind):
    """Пункт 2 задания test_author без компонента с меткой называет стиль pytest и функцию `test_ac<n>_`.

    Сценарий: у нескольких свежих задач артели и внешнего проекта с
    `test_profile` задание содержит «стиле pytest», «функция test_ac<n>_»,
    путь `<каталог задач>/<id>/acceptance_tests/test_*.py` (с id задачи
    или с `<id>`) и не содержит «unittest» и «метод test_ac».

    Ловит мутацию: стиль поправлен только у одного вида проекта — у
    другого осталось «напиши unittest … метод test_ac<n>_...»; пункт
    поправлен, но слово «unittest» осталось.
    """
    seed = world["seed"]
    target = ARTEL if kind == "artel" else world["sled"]
    for _ in range(2):
        text, task_id = mission(world, target, "test_author")
        context = f"зерно: {seed}; проект {kind}; задание:\n{text}"
        assert "стиле pytest" in text, context
        assert "функция test_ac<n>_" in text, context
        paths = (f"{TASKS_DIR}/{task_id}/acceptance_tests/test_*.py",
                 f"{TASKS_DIR}/<id>/acceptance_tests/test_*.py")
        assert any(path in text for path in paths), context
        assert "unittest" not in text, context
        assert "метод test_ac" not in text, context


# ---------------------------------------------------------------- AC-4

@pytest.mark.parametrize("kind", ["artel", "test_profile"])
def test_ac4_analyst_budget_both_ways(world, kind):
    """Миссия аналитика о `budget_usd` — в обе стороны в пределах потолка ролей, выше — командой `budget`.

    Сценарий: у нескольких свежих задач артели и внешнего проекта с
    `test_profile` миссия аналитика содержит «потолка ролей», «в обе
    стороны», «командой `budget`» и не содержит «только вниз».

    Ловит мутацию: прежняя строка «budget_usd по классу задачи и только
    вниз от дефолта» осталась; поправлена только ветка артели либо только
    внешнего проекта.
    """
    seed = world["seed"]
    target = ARTEL if kind == "artel" else world["sled"]
    for _ in range(2):
        text, _task_id = mission(world, target, "analyst")
        context = f"зерно: {seed}; проект {kind}; миссия:\n{text}"
        for fragment in ("потолка ролей", "в обе стороны", "командой `budget`"):
            assert fragment in text, context
        assert "только вниз" not in text, context
