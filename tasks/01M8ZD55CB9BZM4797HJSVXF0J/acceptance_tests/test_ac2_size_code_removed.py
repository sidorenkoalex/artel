"""AC-2: код проверки метки размера снят из test_lint, guard, профиля, схемы записи и путей amend-tests/preflight.

Группа: разовый
Красен до реализации: на базе код размера на месте — `test_lint.size_findings` есть, первое же утверждение «имени нет у модуля» падает AssertionError.

Факт снятия кода этой задачи: утверждения «имени нет» (`hasattr` ложно),
сигнатуры путей и текст `amend._rule_plank_errors` — на модулях рабочей
копии, без git и настоящих записей проектов. Закрытые имена здесь —
предмет разового теста факта снятия, не поверхность решения (SPEC, AC-2).
Провалидировано стабом: подмена удаляемых имён и сигнатур в процессе
(вне репозитория) — тест зелёный.
"""
import dataclasses
import inspect

from orchestrator import amend, preflight, project_profile, targets, test_lint
from scripts import guard

TEST_LINT_REMOVED = ("size_findings", "_medium_findings", "_small_findings",
                     "heavy_sandbox_names", "has_module_size_mark",
                     "SIZE_MARK", "HEAVY_SANDBOX_ROOTS")
TEST_LINT_KEPT = ("is_sandbox_source_path", "SANDBOX_SOURCE_PATH", "_dotted",
                  "_mark_name", "_function_params", "_carries_child",
                  "_subprocess_calls")
GUARD_REMOVED = ("sandbox_sources_from_dir", "SIZE_ADR", "_size_rules_apply",
                 "PLANK_LABEL_RE")
PROFILE_REMOVED = ("size_marks_required", "sandbox_sources_at")
PATH_FUNCTIONS = (
    (amend, "_labelled_long_lived_errors"),
    (amend, "_long_lived_errors"),
    (amend, "_check_code_head_long_lived"),
    (amend, "_refuse_code_head_static"),
    (preflight, "_groups"),
    (preflight, "_long_lived"),
)


def test_ac2_size_check_code_removed():
    """Имена проверки размера сняты, имена правила «предмет теста» остались, пути не передают размер.

    Сценарий: по модулям рабочей копии — `hasattr` удаляемых имён
    `test_lint`, `guard`, `project_profile`, `targets`, `amend`; поле
    `size_marks` среди полей dataclass `Profile`; ключ `size_marks` в
    `PROFILE_FIELDS`, `COMPONENT_FIELDS`, `PROFILE_OPTIONAL`; параметры
    `size_marks`/`sandbox_sources` в сигнатуре
    `guard.long_lived_errors_from_files`; текст `amend._rule_plank_errors`;
    параметр `sandbox_sources` у шести функций путей `amend-tests` и
    `preflight`. Все промахи собираются и выводятся одним списком.

    Ловит мутацию: оставлена любая из перечисленных частей (например,
    `sandbox_sources_from_dir` в guard или подполе в `PROFILE_OPTIONAL`);
    путь `amend-tests` или `preflight` сохранил параметр либо передачу
    размера в guard; вместе с размером удалено имя, которое зовёт правило
    «предмет теста» (`_mark_name`, `_subprocess_calls` и др.).
    """
    misses = []
    for name in TEST_LINT_REMOVED:
        if hasattr(test_lint, name):
            misses.append(f"test_lint.{name} есть")
    for name in TEST_LINT_KEPT:
        if not hasattr(test_lint, name):
            misses.append(f"test_lint.{name} пропало (его зовёт правило «предмет теста»)")
    for name in GUARD_REMOVED:
        if hasattr(guard, name):
            misses.append(f"guard.{name} есть")
    for name in PROFILE_REMOVED:
        if hasattr(project_profile, name):
            misses.append(f"project_profile.{name} есть")
    profile_fields = {f.name for f in dataclasses.fields(project_profile.Profile)}
    if "size_marks" in profile_fields:
        misses.append("поле Profile.size_marks есть")
    if hasattr(targets, "SIZE_MARKS_REQUIRED"):
        misses.append("targets.SIZE_MARKS_REQUIRED есть")
    for table in ("PROFILE_FIELDS", "COMPONENT_FIELDS", "PROFILE_OPTIONAL"):
        if "size_marks" in getattr(targets, table):
            misses.append(f"ключ size_marks в targets.{table}")
    params = inspect.signature(guard.long_lived_errors_from_files).parameters
    for name in ("size_marks", "sandbox_sources"):
        if name in params:
            misses.append(f"параметр {name} у guard.long_lived_errors_from_files")
    text = inspect.getsource(amend._rule_plank_errors)
    for name in ("size_marks", "sandbox_sources"):
        if name in text:
            misses.append(f"{name} в тексте amend._rule_plank_errors")
    for module, name in PATH_FUNCTIONS:
        func = getattr(module, name)
        if "sandbox_sources" in inspect.signature(func).parameters:
            misses.append(f"параметр sandbox_sources у {module.__name__}.{name}")
    if hasattr(amend, "_sandbox_sources"):
        misses.append("amend._sandbox_sources есть")
    assert misses == [], "код размера не снят:\n" + "\n".join(misses)
