"""Сведение файла тестов возврата с гейта SPEC: набор собираемых тестов и неизменность остающегося содержимого против базы ветки.

Группа: разовый

Красен до реализации: 17 тестов требования 1 SPEC ещё не удалены — файл собирает 44 теста вместо 27, а шесть удаляемых функций и лишние варианты параметризации ещё стоят в модуле, и сверка с базой расходится по длине.

Предмет — факт этой задачи: разница файла
`tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py` с его версией в
базе ветки (`DIFF_BASE` помощника пульта). После мержа сравнивать не с чем.

Долгоживущие тесты критериев AC-3…AC-14, AC-16, AC-17 дописаны методами
существующих классов `tests/test_answer_mandate.py` и
`tests/test_spec_gate_decision.py` (зоны задачи).
"""
# AC-1: manual — критерий проверяет независимый проверяющий приёмки мутационным замером: прогон таблицы мутаций паспорта (170 мутаций × 3 зерна) и свежая выборка мутаций, которую он строит сам на приёмке; выборка не задана заранее, а прогон файла по каждой мутации и зерну многократно превышает предел времени прогона планки (120 с) — детерминированный тест планки невозможен.
# AC-2: manual — вторая часть критерия (время файла по отчёту CI ветки задачи не больше 86 с) — замер CI-раннера ветки, которого в песочнице прогона планки нет; набор идентификаторов первой части держит test_ac2_collected_ids_are_base_without_removed_with_renames.
# AC-3: escalate — тесты AC-3…AC-14, AC-16, AC-17 SPEC требует в tests/test_answer_mandate.py и tests/test_spec_gate_decision.py, а в разделе SPEC «Зелёный с рождения» называет их зелёными на коде базы; гейт «честный FAIL_TO_PASS» снимает требование красноты только с файла ПЛАНКИ с маркером «Зелёный с рождения:» (orchestrator/advance_gates/acceptance.py:542-543 — долгоживущий файл и узел функции всегда green=False; orchestrator/advance_gates/tests_writing.py:1304-1344), поэтому все 14 дописанных функций отклонены «не провал проверки на базе — прошёл», а покраснеть на базе они по SPEC не могут (код пульта задача не меняет). Варианты: (1) Оператор правит гейт отдельным MR/ADR — узлы долгоживущих функций критериев из раздела «Зелёный с рождения» обязаны пройти на базе, как файл планки с маркером (дефолт; тот же класс — docs/backlog.md:128, :299); (2) перенести тесты этих критериев в файл планки «Группа: разовый» с маркером «Зелёный с рождения:» — противоречит требованиям 3, 5 SPEC и матрице мандата ANSWER-4 (держатели — tests/test_spec_gate_decision.py), нужна правка SPEC и матрицы; (3) оставить функции в tests/ под именами без test_ac<n>, а критерии покрыть тестами планки с маркером «Зелёный с рождения:», запускающими эти функции по id узла — обход гейта, только с явного разрешения Оператора.
import ast
import copy
import os
import signal
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, DIFF_BASE  # noqa: E402

FILE = "tests/test_01m6kb0sjhda4d4gnem7pgz40p_decision_reject.py"
NO_ESCAPE = ("disable_test_id_escaping_and_forfeit_all_rights_to_community_"
             "support=true")

# Требование 1: функции, удаляемые целиком.
REMOVED_FUNCTIONS = {
    "test_ac2_blank_lines_and_spaces_before_header_pass",
    "test_ac5_nested_mandate_fragment_not_a_stub",
    "test_ac5_template_stub_refused",
    "test_ac6_all_prior_numbers_with_noise_or_punctuation_pass",
    "test_ac7_id_mandate_with_comma_passes_only_after_answer",
    "test_ac7_text_after_mandate_line_is_part_of_it",
}

# Требование 1: варианты параметризации, удаляемые у четырёх функций, —
# по ключу варианта (строка либо первый элемент кортежа).
REMOVED_VARIANTS = {
    "test_ac3_empty_missing_or_repeated_field_refused": {
        "Текст", "Чем проверяется", "Существующие тесты", "Прежние решения",
        "Зоны"},
    "test_ac4_field_in_form_passes": {
        "Утверждения о коде и поведении", "Существующие тесты"},
    "test_ac4_field_not_in_form_refused": {"Чем проверяется"},
    "test_ac5_nested_fragment_angle_brackets_and_comment_pass": {
        "nested_experience", "angle_id"},
}

# AC-2: идентификаторы базы без 17 удалённых, с тремя переименованиями.
EXPECTED_IDS = {
    "test_ac1_accepted_decision_returns_task_with_full_text",
    "test_ac2_header_section_and_numbering_refused",
    "test_ac3_empty_missing_or_repeated_field_refused[Утверждения о коде и поведении]",
    "test_ac3_free_order_multiline_and_mid_line_label_pass",
    "test_ac4_field_not_in_form_refused[Утверждения о коде и поведении-values0]",
    "test_ac4_field_not_in_form_refused[Существующие тесты-values1]",
    "test_ac4_field_not_in_form_refused[Зоны-values2]",
    "test_ac4_field_in_form_passes[Зоны-values0]",
    "test_ac5_nested_fragment_angle_brackets_and_comment_pass[comment]",
    "test_ac6_prior_decisions_refused",
    "test_ac6_first_decision_without_prior_returns_passes",
    "test_ac7_id_mandate_prefix_before_comma_refused",
    "test_ac7_two_mandate_lines_each_checked[both]",
    "test_ac7_two_mandate_lines_each_checked[one]",
    "test_ac7_non_test_mandate_refused",
    "test_ac8_prior_decisions_listed[refusal]",
    "test_ac8_prior_decisions_listed[auto]",
    "test_ac8_command_refusals_print_no_list",
    "test_ac8_help_names_decision_form",
    "test_ac9_text_reject_still_returns_with_warning",
    "test_ac9_text_reason_with_decision_header_refused",
    "test_ac11_parser_module_has_no_templates_and_no_file_reads",
    "test_ac11_parse_outcome_independent_of_template_file",
    "test_ac12_decision_without_value_refused",
    "test_ac13_missing_or_unreadable_file_refused",
    "test_ac14_decision_with_positional_reason_refused",
    "test_ac15_decision_outside_spec_gate_refused",
}


def _run(cmd: list[str], timeout: int = 100) -> subprocess.CompletedProcess:
    """Дочерний процесс в своей группе с пределом времени; по пределу
    снимается вся группа."""
    proc = subprocess.Popen(cmd, cwd=CODE_ROOT, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, err = proc.communicate()
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def _base_source() -> str:
    result = _run(["git", "-C", str(CODE_ROOT), "show", f"{DIFF_BASE}:{FILE}"])
    assert result.returncode == 0, (
        f"версия {FILE} в базе {DIFF_BASE} не прочитана: {result.stderr}")
    return result.stdout


def _variant_key(node: ast.AST):
    if isinstance(node, ast.Tuple) and node.elts:
        node = node.elts[0]
    assert isinstance(node, ast.Constant), ast.dump(node)
    return node.value


def _parametrize(function: ast.AST) -> ast.Call:
    for decorator in function.decorator_list:
        if (isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and decorator.func.attr == "parametrize"):
            return decorator
    raise AssertionError(f"у {function.name} нет pytest.mark.parametrize")


def _variants(call: ast.Call) -> ast.AST:
    """Список вариантов `pytest.mark.parametrize(<имена>, <варианты>)`.

    SPEC (AC-15) называет его «первым позиционным аргументом (список
    вариантов)»; в записи `parametrize("field", [...])` список вариантов —
    позиционный аргумент после строки имён, его и сверяет тест; строка
    имён сверяется вместе с остальным узлом функции."""
    return call.args[1]


def _without_variants(function: ast.AST) -> ast.AST:
    """Копия функции, у которой список вариантов parametrize заменён
    пустой меткой: сверка остального узла по `ast.dump`."""
    clone = copy.deepcopy(function)
    _parametrize(clone).args[1] = ast.Constant(None)
    return clone


def test_ac2_collected_ids_are_base_without_removed_with_renames():
    """Файл собирает ровно 27 тестов, и набор их идентификаторов — идентификаторы базы без 17 удалённых, с тремя переименованиями `test_ac4_*`.

    Сценарий: `pytest --collect-only -q` по файлу из рабочей копии с
    флагом, отключающим экранирование не-ASCII в id (кириллица
    сравнивается как есть); id берутся после «::» и сравниваются с
    перечнем, построенным из 44 id базы по требованию 1 и списку
    переименований AC-2.

    Ловит мутацию: удалён не тот вариант параметризации (например у
    `test_ac3_*` оставлен «Зоны» вместо «Утверждения о коде и
    поведении», как в описке ТЗ) либо удалена лишняя функция или
    оставлена удаляемая — набор id и их число расходятся с перечнем;
    варианты получили явные `ids=` — id `test_ac4_*` не совпадают с
    «-values0/1/2».
    """
    result = _run([sys.executable, "-m", "pytest", "--collect-only", "-q",
                   "-p", "no:cacheprovider", "-o", NO_ESCAPE, FILE])
    assert result.returncode == 0, result.stdout + result.stderr
    collected = [line.split("::", 1)[1] for line in result.stdout.splitlines()
                 if line.startswith(FILE + "::")]

    assert len(collected) == 27, "\n".join(collected)
    assert set(collected) == EXPECTED_IDS, (
        f"лишние: {sorted(set(collected) - EXPECTED_IDS)}; "
        f"недостающие: {sorted(EXPECTED_IDS - set(collected))}")


def test_ac15_remaining_module_matches_base_by_ast():
    """Остающееся содержимое файла попарно совпадает с базой ветки по `ast.dump`; отличаются только списки вариантов parametrize четырёх функций — ровно на удалённые варианты.

    Сценарий: операторы уровня модуля базы без шести функций, удалённых
    целиком, сверяются по позиции с операторами новой версии (та же
    длина, тот же порядок, `ast.dump` каждого — докстринг модуля,
    импорты, константы, помощники, фикстуры, тесты с докстрингами,
    декораторами и телами). У четырёх функций требования 1 список
    вариантов новой версии равен списку базы без названных вариантов
    (порядок и `ast.dump` элементов прежние), прочий узел функции — как в
    базе.

    Ловит мутацию: при удалении задета остающаяся функция или помощник
    (снята строка утверждения, правлен литерал, поменян докстринг или
    порядок функций), добавлен явный `ids=` к parametrize либо удалён
    лишний/оставлен удаляемый вариант — пара операторов или список
    вариантов расходятся с базой.
    """
    base = ast.parse(_base_source())
    new = ast.parse((Path(CODE_ROOT) / FILE).read_text(encoding="utf-8"))
    base_names = {getattr(n, "name", None) for n in base.body}
    assert REMOVED_FUNCTIONS <= base_names, "удаляемых функций нет в базе"
    expected = [node for node in base.body
                if getattr(node, "name", None) not in REMOVED_FUNCTIONS]

    assert len(new.body) == len(expected), (
        [getattr(n, "name", type(n).__name__) for n in new.body])
    for position, (was, now) in enumerate(zip(expected, new.body)):
        name = getattr(was, "name", type(was).__name__)
        where = f"оператор {position} ({name})"
        if name in REMOVED_VARIANTS:
            assert getattr(now, "name", None) == name, where
            removed = REMOVED_VARIANTS[name]
            base_items = _variants(_parametrize(was)).elts
            assert removed <= {_variant_key(e) for e in base_items}, where
            kept = [ast.dump(e) for e in base_items
                    if _variant_key(e) not in removed]
            now_list = _variants(_parametrize(now))
            assert isinstance(now_list, ast.List), where
            assert [ast.dump(e) for e in now_list.elts] == kept, where
            assert (ast.dump(_without_variants(now))
                    == ast.dump(_without_variants(was))), where
        else:
            assert ast.dump(now) == ast.dump(was), where
