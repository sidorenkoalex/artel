"""Разовая сверка методов совместимости, перечисленных в AC-8.

Группа: разовый
Зелёный с рождения: существующие проверки проходят на базе; новые постоянные дубли не создаются.
"""
import importlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import artifact_text, branch_diff


def test_ac8_existing_compatibility_methods():
    """Исполняются прежние проверки, чьи исходы затрагивала проба D1.

    Синтетические проверки совместимости запускаются теми же неизменными
    методами; исходные средовые падения/пропуски полного D1 этот малый
    запуск не переопределяет. Их отдельное свидетельство остаётся в PLAN
    разработчика, как требует AC-8.
    Ловит мутацию: безусловный вывод до ID или новая подсказка под старой
    меткой ломают существующие проверки молчания; удаление старой проверки
    из диффа также не допускается.
    """
    methods = [
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "CallersTest", "test_ac7_names_at_or_below_labels_are_not_candidates"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "CallersTest", "test_ac7_paths_in_backticks_are_neither_candidates_nor_near_names"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "NoGitArtelTest", "test_ac12_plain_tz_with_unavailable_artel_tree_is_silent"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "RefsTest", "test_ac1_host_and_branch_texts_are_not_refs"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "RefsTest", "test_ac3_bare_file_name_refs"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "RefsTest", "test_ac4_name_near_ref_checked_in_window"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "TreeTest", "test_ac12_plain_tz_output_unchanged"),
        ("tests.test_analyst_role", "CmdNewTzTest", "test_tz_flag_creates_a_guard_valid_artifact"),
        ("tests.test_tz_check", "HeaderTest", "test_header_counts_agree_in_number"),
        ("tests.test_catalog_tz_path_check", "CmdNewRefusesBeforeSideEffectsTest", "test_refusal_happens_before_id_row_and_branch"),
        ("tests.test_catalog_tz_path_check", "TzSectionsTest", "test_ac4_new_refuses_appendix_before_id_and_changes"),
        ("tests.test_catalog_tz_path_check", "TzSectionsTest", "test_ac5_new_creates_mixed_task_with_common_zone"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "CallersTest", "test_ac11_warnings_pass_without_flag_refuse_with_strict"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "TreeTest", "test_ac12_canary_and_subtask_skip_the_check"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "TreeTest", "test_ac13_tree_is_project_base_or_artel_head"),
        ("tests.test_01m598ky8v2p2grd5q67drazna_tz_check", "TreeTest", "test_ac14_unavailable_project_tree_warns_or_refuses_under_strict"),
        ("tests.test_analyst_role", "CmdNewTzTest", "test_without_tz_flag_behaves_as_before"),
        ("tests.test_analyst_role", "CmdNewTzTest", "test_unreadable_tz_path_exits_with_reason"),
        ("tests.test_analyst_role", "CmdNewTzTest", "test_unreadable_tz_path_leaves_no_half_created_task"),
    ]
    suite = unittest.TestSuite()
    for module_name, class_name, method in methods:
        module = importlib.import_module(module_name)
        cls = getattr(module, class_name)
        assert hasattr(cls, method), f"потерян прежний метод {module_name}::{class_name}::{method}"
        suite.addTest(cls(method))
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    assert result.wasSuccessful(), stream.getvalue()
    assert not result.skipped, stream.getvalue()
    assert result.testsRun == len(methods)
    # Только названные старые проверки: добавления новых методов разрешены.
    protected = {name.replace(".", "/") + ".py" for name, _, _ in methods}
    current = None
    implementation_changed = False
    for line in branch_diff().splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
            if current in {"orchestrator/catalog.py", "orchestrator/tz_check.py"}:
                implementation_changed = True
        elif current in protected and line.startswith("-") and not line.startswith("---"):
            assert not line[1:].strip(), f"изменён прежний код {current}: {line}"
    # На базе нет реализации и PLAN разработчика; это прямо разрешённая
    # зелёная фаза AC-8, а не свидетельство совместимости будущей реализации.
    if implementation_changed:
        plan = artifact_text("PLAN.md")
        assert plan is not None, "для сдаваемой реализации отсутствует свидетельство PLAN"
        for _, _, method in methods[:8]:
            assert method in plan, f"PLAN не называет исход затронутого метода {method}"
        for method in [
            "test_ac1_helper_assertion_flag_is_not_applicable",
            "test_ac1_outcome_carries_relative_assertion_location",
            "test_ac1_relative_location_on_colliding_seed",
            "test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc",
            "test_ac1_cycle_started_after_shift_is_not_named_with_proc",
            "test_ac15_full_suite_check_without_ci_module",
            "test_ac17_real_docker_compose_run",
        ]:
            assert method in plan, f"PLAN не отделяет средовой исход D1: {method}"
        for context in ["PYTHONPATH", "ImportError", "/proc", "job_test_report", "Docker"]:
            assert context in plan, f"не назван контекст исходов D1: {context}"
