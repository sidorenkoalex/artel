"""Правило «случайный вход без закреплённого зерна» для новых долгоживущих файлов на выходе из `tests_writing` и в предпроверке автора тестов (AC-1 — AC-4).

Группа: долгоживущий
Красен до реализации: функции `tests_writing.new_file_random_input_errors` ещё нет — первая проверка каждого теста `hasattr(tests_writing, "new_file_random_input_errors")` падает провалом утверждения.

AC-1 и AC-2 — малые тесты функции на литеральных текстах, без песочницы,
git и БД. AC-3 и AC-4 — сценарии на стенде `ModuleSandbox`
(`tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py`: пульт со ссылкой
документов, bare `origin`, рабочая копия кодовой ветки, задача артели в
`tests_writing`, файлы модуля в зонах, зерно стенда закреплено). Держат
связку «дифф кодовой ветки — гейт выхода `fsm.cmd_advance` — журнал» (AC-3)
и «рабочая копия кода — `preflight.cmd_preflight` — вывод и код выхода»
(AC-4). Ожидаемые строки — вывод `new_file_random_input_errors` на тех же
текстах (функция зовётся в теле теста). Контроль условия «артель и не
канарейка» — тот же вход у задачи с `is_canary=1` и у задачи внешнего
проекта с профилем тестов артели (`FunctionsSandbox.as_external`); во
вход всех трёх вариантов входит файл по шаблону без строки группы — его
находка показывает, что пункт долгоживущих файлов исполнился.

Провалидировано временным стабом реализации (снят, не закоммичен): все
тесты файла зелёные.
"""
import pytest

from orchestrator import preflight, store, test_lint
from orchestrator.advance_gates import test_form, tests_writing
from tests.fixtures import _sandbox
from tests.test_01m8se352g4bym2tdh4ghyyn86_module_exit import ModuleSandbox
from tests.test_long_lived_transitions import capture_call

pytestmark = pytest.mark.size("medium")

NOT_YET = "функции tests_writing.new_file_random_input_errors ещё нет"
PROBE = "tests/test_probe.py"
FRESH = "tests/test_fresh.py"
LONG_LIVED = tests_writing.LONG_LIVED_ACTION
REFUSAL_PREFIX = "переход отклонён"
SECTION = "долгоживущие файлы: "

SOURCE = '''"""Образец нового долгоживущего файла.

Группа: долгоживущий
"""
import random

import pytest

pytestmark = pytest.mark.size("small")

RNG = random.Random()


def test_bad():
    """Незакреплённое зерно.

    Ловит мутацию: образец песочницы.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    assert seed >= 0


def test_seeded():
    """Закреплённое зерно.

    Ловит мутацию: образец песочницы.
    """
    rng = random.Random(20261203)
    assert rng.randrange(10) < 10


def test_module_rng():
    """Генератор уровня модуля.

    Ловит мутацию: образец песочницы.
    """
    assert RNG.random() < 1


def test_plain():
    """Без random.

    Ловит мутацию: образец песочницы.
    """
    assert 1 + 1 == 2
'''

PLAIN_SOURCE = '''"""Образец без random.

Группа: долгоживущий
"""


def test_plain():
    """Без random.

    Ловит мутацию: образец песочницы.
    """
    assert 1 + 1 == 2
'''

OWN_OLD = '''"""Файл задачи по шаблону имени.

Группа: долгоживущий
"""
import random

import pytest

pytestmark = pytest.mark.size("small")


def test_ac1_old():
    """Незакреплённое зерно.

    Ловит мутацию: образец песочницы.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    assert seed >= 0
'''

# Файл по шаблону без строки группы: находка пункта долгоживущих файлов не
# из правила случайного входа.
NO_GROUP = '''"""Файл задачи по шаблону имени без строки группы."""
import pytest

pytestmark = pytest.mark.size("small")


def test_ac2_extra():
    """Функция файла без строки группы.

    Ловит мутацию: образец песочницы.
    """
    assert 1 + 1 == 2
'''


@pytest.fixture
def box():
    """Стенд ModuleSandbox после setUp."""
    yield from _sandbox(ModuleSandbox)


def extra_path(box) -> str:
    return f"tests/test_{box.TASK.lower()}_beta.py"


def add_fresh_zone(box) -> None:
    box.set_row(zones=f"{box.row()['zones']}, {FRESH}")


def long_lived_refusals(box, before: int) -> list[str]:
    return [row["detail"] or "" for row in store.task_steps(store.db(), box.TASK)
            if row["id"] > before and row["action"] == LONG_LIVED]


def all_journal(box) -> str:
    return "\n".join(f"{row['action']} {row['detail'] or ''}"
                     for row in store.task_steps(store.db(), box.TASK))


def exit_branch(box) -> tuple[str, int]:
    """Ветка задачи: новый файл модуля `FRESH`, файл по шаблону с
    `test_ac1_old`, файл по шаблону без строки группы; выход из
    `tests_writing`. (вывод перехода, id последней записи до него)."""
    add_fresh_zone(box)
    box.wt_commit({FRESH: SOURCE, box.own: OWN_OLD, extra_path(box): NO_GROUP})
    before = box.last_step_id()
    return box.exit_tests_writing(), before


def preflight_copy(box) -> str:
    """Незакоммиченные новые файлы `SOURCE` (по шаблону и модуля `FRESH`)
    и файл по шаблону без строки группы; вывод предпроверки."""
    add_fresh_zone(box)
    for rel, text in ((box.own, SOURCE), (FRESH, SOURCE), (extra_path(box), NO_GROUP)):
        (box.wt / rel).write_text(text, encoding="utf-8")
    return capture_call(preflight.cmd_preflight, box.TASK)


def section_lines(shown: str) -> list[str]:
    """Заголовок пункта «долгоживущие файлы» и его строки ошибок."""
    lines = shown.splitlines()
    start = next((n for n, line in enumerate(lines) if line.startswith(SECTION)), None)
    if start is None:
        return []
    found = [lines[start]]
    for line in lines[start + 1:]:
        if not line.startswith("  "):
            break
        found.append(line.strip())
    return found


# ---------------------------------------------------------------- AC-1

def test_ac1_new_file_errors_match_form_node():
    """Образец с `test_bad`, `test_seeded`, `test_module_rng`, `test_plain` — ровно две находки (`test_bad`, `test_module_rng`), те же строки, что даёт гейт формы.

    Сценарий: функция зовётся на `SOURCE` без базы; результат сверяется
    с префиксами узлов, с `test_lint.RANDOM_INPUT` и равенством со
    строками `test_form.form_findings` на том же тексте, несущими
    `RANDOM_INPUT`.

    Ловит мутацию: правилу передаётся база, равная голове (находок нет);
    судится только первая функция; закреплённое зерно
    `random.Random(20261203)` даёт находку; имя уровня модуля не
    прослеживается; формат строки расходится с узлом гейта формы.
    """
    assert hasattr(tests_writing, "new_file_random_input_errors"), NOT_YET
    found = tests_writing.new_file_random_input_errors(PROBE, SOURCE)
    assert len(found) == 2, found
    assert found[0].startswith(f"{PROBE}::test_bad: "), found
    assert found[1].startswith(f"{PROBE}::test_module_rng: "), found
    assert all(test_lint.RANDOM_INPUT in line for line in found), found
    form = [line for line in test_form.form_findings([(PROBE, None, SOURCE)])
            if test_lint.RANDOM_INPUT in line]
    assert found == form, f"{found}\n{form}"


# ---------------------------------------------------------------- AC-2

def test_ac2_unparsable_or_plain_text_gives_empty_list():
    """Неразбираемый текст «def test_x(:» и текст без `random` — пустой список, без исключения.

    Ловит мутацию: `SyntaxError` правила проходит наружу и обрывает гейт
    выхода вместо отказа сухого сбора; находка у файла без `random`.
    """
    assert hasattr(tests_writing, "new_file_random_input_errors"), NOT_YET
    assert tests_writing.new_file_random_input_errors(PROBE, "def test_x(:") == []
    assert tests_writing.new_file_random_input_errors(PROBE, PLAIN_SOURCE) == []


# ---------------------------------------------------------------- AC-3

def test_ac3_exit_refuses_random_input_in_both_new_file_kinds(box):
    """Ветка задачи артели с новым файлом модуля `tests/test_fresh.py` и новым файлом по шаблону — выход отказывает `LONG_LIVED_ACTION` со строками правила для обоих файлов.

    Сценарий: зона `tests/test_fresh.py` дописана в строку задачи; ветка
    добавляет его с текстом `SOURCE`, файл по шаблону с `test_ac1_old`
    (`random.randrange`) и файл по шаблону без строки группы. После
    `advance`: задача в `tests_writing`, `tests_locked_sha` не записан,
    деталь отказа долгоживущего гейта содержит каждую строку
    `new_file_random_input_errors` обоих файлов (среди них —
    `::test_bad`, `::test_module_rng` нового файла модуля и
    `::test_ac1_old` файла по шаблону) и не содержит «::test_seeded» и
    «::test_plain».

    Ловит мутацию: правило вызвано только для одного вида новых файлов
    (новый файл модуля пропущен ранним `continue` либо файл по шаблону не
    входит); вызов есть в функции, но гейт выхода его не зовёт (переход в
    `in_dev`); аргумент применения не передан из `fsm_advance`.
    """
    assert hasattr(tests_writing, "new_file_random_input_errors"), NOT_YET
    out, before = exit_branch(box)

    assert box.state() == "tests_writing", box.note(out)
    assert box.row()["tests_locked_sha"] is None, box.note(out)
    details = long_lived_refusals(box, before)
    assert details, box.note(f"нет отказа {LONG_LIVED}\n{out}")
    detail = details[0]
    expected = (tests_writing.new_file_random_input_errors(FRESH, SOURCE)
                + tests_writing.new_file_random_input_errors(box.own, OWN_OLD))
    for prefix in (f"{FRESH}::test_bad: ", f"{FRESH}::test_module_rng: ",
                   f"{box.own}::test_ac1_old: "):
        assert any(line.startswith(prefix) for line in expected), box.note(f"{expected}")
        assert prefix in detail, box.note(f"нет «{prefix}»: {detail}")
    for line in expected:
        assert line in detail, box.note(f"нет «{line}»: {detail}")
    assert "::test_seeded" not in detail and "::test_plain" not in detail, box.note(detail)


def test_ac3_canary_exit_has_no_random_rule(box):
    """Та же ветка у задачи-канарейки — ни в журнале, ни в выводе перехода нет строк правила случайного входа.

    Сценарий: строка задачи стенда с `is_canary=1`; ветка — как в
    основном сценарии AC-3 (файл по шаблону без строки группы даёт отказ
    пункта долгоживущих файлов).

    Ловит мутацию: правило применяется без условия гейта формы —
    канарейка получает находку `RANDOM_INPUT`.
    """
    assert hasattr(tests_writing, "new_file_random_input_errors"), NOT_YET
    box.set_row(is_canary=1)
    out, before = exit_branch(box)

    details = long_lived_refusals(box, before)
    assert details and extra_path(box) in details[0], box.note(f"{details}\n{out}")
    assert test_lint.RANDOM_INPUT not in out, box.note(out)
    assert test_lint.RANDOM_INPUT not in all_journal(box), box.note(all_journal(box))


def test_ac3_external_project_exit_has_no_random_rule(box):
    """Та же ветка у задачи внешнего проекта с профилем тестов артели — пункт долгоживущих файлов исполнился, строк правила случайного входа нет.

    Сценарий: задача переведена во вымышленный внешний проект с профилем
    тестов артели (`as_external`: запись проекта в `targets.yaml`, клон,
    рабочая копия заново); ветка — как в основном сценарии. Отказ
    `LONG_LIVED_ACTION` есть и называет файл по шаблону без строки
    группы (находка не из правила случайного входа); `RANDOM_INPUT` нет
    ни в журнале, ни в выводе перехода.

    Ловит мутацию: правило применяется к внешнему проекту (условие —
    только «не канарейка»).
    """
    assert hasattr(tests_writing, "new_file_random_input_errors"), NOT_YET
    box.as_external()
    out, before = exit_branch(box)

    assert box.state() == "tests_writing", box.note(out)
    details = long_lived_refusals(box, before)
    assert details and extra_path(box) in details[0], box.note(f"{details}\n{out}")
    assert test_lint.RANDOM_INPUT not in out, box.note(out)
    assert test_lint.RANDOM_INPUT not in all_journal(box), box.note(all_journal(box))


# ---------------------------------------------------------------- AC-4

def test_ac4_preflight_refuses_random_input_in_both_new_file_kinds(box):
    """Предпроверка рабочей копии с двумя незакоммиченными новыми файлами `SOURCE` (по шаблону и модуля) — пункт «долгоживущие файлы: отказ» со строками правила обоих файлов, код 1.

    Сценарий: зона `tests/test_fresh.py` дописана в строку задачи; в
    рабочей копии — файл по шаблону и `tests/test_fresh.py` с текстом
    `SOURCE` (базы у обоих нет) и файл по шаблону без строки группы.
    Пункт долгоживущих файлов вывода содержит каждую строку
    `new_file_random_input_errors` обоих файлов (среди них `::test_bad` и
    `::test_module_rng` каждого) и не содержит «::test_seeded»; код
    выхода 1.

    Ловит мутацию: предпроверка не зовёт правило для новых файлов;
    правило только для файлов по шаблону (новый файл модуля пропущен —
    вызов до `long_lived += new_modules`); правило только для новых
    файлов модуля.
    """
    assert hasattr(tests_writing, "new_file_random_input_errors"), NOT_YET
    shown = preflight_copy(box)

    section = section_lines(shown)
    assert section and section[0] == f"{SECTION}{preflight.REFUSED}", box.note(shown)
    body = "\n".join(section[1:])
    for rel in (box.own, FRESH):
        expected = tests_writing.new_file_random_input_errors(rel, SOURCE)
        for name in ("test_bad", "test_module_rng"):
            assert any(line.startswith(f"{rel}::{name}: ") for line in expected), \
                box.note(f"{expected}")
        for line in expected:
            assert line in section, box.note(f"нет «{line}» в пункте:\n{shown}")
    assert "::test_seeded" not in body, box.note(shown)
    assert "SystemExit: 1" in shown, box.note(shown)


def test_ac4_canary_preflight_has_no_random_rule(box):
    """Те же файлы у задачи-канарейки — в выводе предпроверки нет строк правила случайного входа.

    Сценарий: строка задачи стенда с `is_canary=1`; рабочая копия — как в
    основном сценарии AC-4 (файл по шаблону без строки группы даёт отказ
    пункта долгоживущих файлов).

    Ловит мутацию: предпроверка применяет правило без условия «не
    канарейка».
    """
    assert hasattr(tests_writing, "new_file_random_input_errors"), NOT_YET
    box.set_row(is_canary=1)
    shown = preflight_copy(box)

    section = section_lines(shown)
    assert section and any(extra_path(box) in line for line in section), box.note(shown)
    assert test_lint.RANDOM_INPUT not in shown, box.note(shown)


def test_ac4_external_project_preflight_has_no_random_rule(box):
    """Те же файлы у задачи внешнего проекта с профилем тестов артели — пункт долгоживущих файлов исполнился, строк правила случайного входа нет.

    Сценарий: задача переведена во вымышленный внешний проект с профилем
    тестов артели (`as_external`); рабочая копия — как в основном
    сценарии AC-4. Пункт «долгоживущие файлы» — отказ и называет файл по
    шаблону без строки группы; `RANDOM_INPUT` в выводе нет.

    Ловит мутацию: правило в предпроверке применяется к внешнему проекту
    (условие — только «не канарейка»).
    """
    assert hasattr(tests_writing, "new_file_random_input_errors"), NOT_YET
    box.as_external()
    shown = preflight_copy(box)

    section = section_lines(shown)
    assert section and section[0] == f"{SECTION}{preflight.REFUSED}", box.note(shown)
    assert any(extra_path(box) in line for line in section), box.note(shown)
    assert test_lint.RANDOM_INPUT not in shown, box.note(shown)
