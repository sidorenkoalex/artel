"""Запись объявления на гейте SPEC: отказы и проходы без записи (AC-9).

Группа: разовый
Красен до реализации: функции scenario_limit.approve_declaration ещё нет — первое утверждение каждого теста (hasattr) падает провалом проверки.

Стенд — `LightTransitionSandbox` (фикстура `light_transition`) с
настоящим `fsm.cmd_approve`, как у сценария AC-5: SPEC задачи — на диске
песочницы, запись артели — в её `targets.yaml`.
"""
from orchestrator import config, fsm, store
from orchestrator.advance_gates import scenario_limit
from tests.sandbox import capture

GOOD_SECTION = "- AC-1 — связка гейта SPEC и журнала"
FIELD = "    scenarios:\n      fixtures: [real_git]\n"
BAD_DIVISION = """## Оценка объёма и деление

Фикстура.

## Деление

### Часть первая

Зоны: orchestrator/catalog.py
Порядок: первая, без зависимостей
Рамка: тридцать

Текст ТЗ части.

"""
SPEC = """---
task: {task}
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/catalog.py
budget_usd: 35
---

# SPEC: фикстура гейта

## Контекст

Фикстура.

## Требования

1. Фикстура.

## Критерии приёмки

AC-1. Фикстура.

## Долгоживущие сценарии

{section}

{extra}## Не входит

Ничего.

## Материалы

Нет.
"""


def approve(box, section: str, extra: str = "") -> str:
    """SPEC на диске песочницы, задача на `spec_gate`, один `approve`."""
    box.tdir.mkdir(parents=True, exist_ok=True)
    (box.tdir / "SPEC.md").write_text(
        SPEC.format(task=box.TASK, section=section, extra=extra),
        encoding="utf-8")
    box.set_state("spec_gate")
    return capture(fsm.cmd_approve, box.TASK)


def journal(box) -> list:
    return [dict(row) for row in store.task_steps(store.db(), box.TASK)]


def add_field() -> None:
    old = config.TARGETS.read_text(encoding="utf-8").rstrip("\n")
    config.TARGETS.write_text(old + "\n" + FIELD, encoding="utf-8")


def test_ac9_division_refusal_leaves_no_record(light_transition):
    """Годный раздел и негодная заявка «Деление» — `approve` отклонён, записи `DECLARED_ACTION` нет.

    Сценарий: поле в записи артели есть, раздел «Долгоживущие сценарии» с
    пунктом AC-1, в «Деление» часть с «Рамка: тридцать». Задача остаётся на
    `spec_gate`, записи объявления нет.

    Ловит мутацию: запись объявления пишется до отказа заявки на деление.
    """
    assert hasattr(scenario_limit, "approve_declaration"), "функции ещё нет"
    box = light_transition
    add_field()

    out = approve(box, GOOD_SECTION, BAD_DIVISION)

    assert box.state() == "spec_gate", out
    assert "деление" in out, out
    assert not any(row["action"] == scenario_limit.DECLARED_ACTION
                   for row in journal(box)), out


def test_ac9_section_error_refuses_approve(light_transition):
    """Строка «AC-1» без связки — `approve` отклонён с причиной о разделе «Долгоживущие сценарии».

    Сценарий: поле в записи артели есть, раздел несёт строку `- AC-1` без
    связки. Задача остаётся на `spec_gate`, запись «approve отклонён»
    называет «Долгоживущие сценарии», записи объявления нет.

    Ловит мутацию: ошибка формы раздела не отклоняет `approve` (задача
    уходит в `tests_writing`).
    """
    assert hasattr(scenario_limit, "approve_declaration"), "функции ещё нет"
    box = light_transition
    add_field()

    out = approve(box, "- AC-1")

    assert box.state() == "spec_gate", out
    refusals = [row["detail"] or "" for row in journal(box)
                if row["action"] == "approve отклонён"]
    assert refusals and "Долгоживущие сценарии" in refusals[-1], out
    assert not any(row["action"] == scenario_limit.DECLARED_ACTION
                   for row in journal(box)), out


def test_ac9_record_without_field_passes_without_record(light_transition):
    """Запись артели без поля — `approve` проходит, записи объявления нет.

    Сценарий: поля `scenarios` в записи нет, раздел годный. Задача уходит
    в `tests_writing`, записи `DECLARED_ACTION` нет.

    Ловит мутацию: отсутствие поля отклоняет `approve` либо оставляет
    запись объявления.
    """
    assert hasattr(scenario_limit, "approve_declaration"), "функции ещё нет"
    box = light_transition

    out = approve(box, GOOD_SECTION)

    assert box.state() == "tests_writing", out
    assert not any(row["action"] == scenario_limit.DECLARED_ACTION
                   for row in journal(box)), out


def test_ac9_unreadable_targets_passes_with_notice(light_transition):
    """Испорченный файл записей проектов — `approve` проходит, печатается «объявление сценариев не записано», записи нет.

    Сценарий: файл `targets.yaml` песочницы испорчен (`targets.target`
    бросает `TargetsError`), раздел годный. Задача уходит в
    `tests_writing`, вывод содержит «объявление сценариев не записано»,
    записи `DECLARED_ACTION` нет.

    Ловит мутацию: нечитаемая запись проекта отклоняет `approve`; строка о
    непрочитанной записи не печатается.
    """
    assert hasattr(scenario_limit, "approve_declaration"), "функции ещё нет"
    box = light_transition
    original = config.TARGETS.read_text(encoding="utf-8")
    config.TARGETS.write_text("targets: [не закрыто\n", encoding="utf-8")
    try:
        out = approve(box, GOOD_SECTION)
        state = box.state()
    finally:
        config.TARGETS.write_text(original, encoding="utf-8")

    assert state == "tests_writing", out
    assert "объявление сценариев не записано" in out, out
    assert not any(row["action"] == scenario_limit.DECLARED_ACTION
                   for row in journal(box)), out
