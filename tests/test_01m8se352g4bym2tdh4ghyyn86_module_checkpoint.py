"""Чекпоинт шага автора тестов и обязательный артефакт шага для функций, дописанных в файл модуля из зон задачи (ADR-0033 пп.7–8; AC-6, AC-7).

Группа: долгоживущий
Красен до реализации: чекпоинт автора тестов коммитит только новые файлы `tests/test_<id>_<имя>.py` и откатывает правку файла модуля целиком — законно дописанная функция не попадает в кодовую ветку ни на успехе, ни на таймауте; функции `runner.own_long_lived_test` нет (AttributeError).

Стенд — `ModuleSandbox` соседнего файла выхода этой задачи (`…_module_exit.py`;
песочница переходов задачи Т5 на настоящем git: база ветки несёт файлы
модуля `tests/test_shared.py` и `tests/test_classy.py`, оба в зонах
задачи, задача в `tests_writing`). Держит связку «рабочая копия роли —
чекпоинт пульта (`checkpoint.commit_success_checkpoint`,
`checkpoint.commit_timeout_checkpoint`) — коммит кодовой ветки — журнал».
Исход чекпоинта сверяется с выводом `guard.appended_test_functions` на
байтах базы ветки и рабочей копии — функция зовётся в теле теста.

Зелён и до реализации случай удаления файла модуля — прежнее поведение,
которое реализация обязана сохранить; случаи отката красны до реализации
лишь на вызове `guard.appended_test_functions`, ложные ответы артефакта
шага — на отсутствии `runner.own_long_lived_test`. Имена функций,
слова правок и значения — от зерна `random` (зерно печатается и входит в
текст провала).
Провалидировано временным стабом реализации (подмена функций guard,
отбора путей чекпоинта и артефакта шага в процессе прогона; снят, не
закоммичен): все тесты файла зелёные.
"""
import pytest

from tests.fixtures import _sandbox
from tests.test_01m8se352g4bym2tdh4ghyyn86_module_exit import (
    CLASSY, SHARED, ModuleSandbox, function_text, method_text, word)
from orchestrator import checkpoint, project_profile, runner, store  # noqa: E402 — после песочницы: прямой импорт checkpoint первым ловит цикл импорта пакета
from scripts import guard

pytestmark = pytest.mark.size("medium")

ROLE = "test_author"
CHECKPOINTS = {"успех": checkpoint.commit_success_checkpoint,
               "таймаут": checkpoint.commit_timeout_checkpoint}


@pytest.fixture
def box():
    """Стенд ModuleSandbox после setUp."""
    yield from _sandbox(ModuleSandbox)


def shared_head(box, case: str) -> str:
    """Текст `tests/test_shared.py` в рабочей копии роли для случая."""
    base = box.base_texts[SHARED]
    if case == "дописанная функция":
        return box.append(SHARED, function_text(f"test_ac1_{word(box.rng)}"))
    if case == "правка помощника":
        return base.replace(f"    return {box.value}\n", f"    return {box.value + 1}\n")
    if case == "правка только комментария":
        return base.replace("# комментарий файла модуля вне функций",
                            f"# комментарий файла модуля {word(box.rng)}")
    if case == "правка функции другой задачи":
        return base.replace("assert helper() + value > 0", "assert helper() + value >= 0")
    raise ValueError(case)


def journal_after(box, before: int) -> str:
    return "\n".join(f"{row['action']} {row['detail'] or ''}"
                     for row in store.task_steps(store.db(), box.TASK)
                     if row["id"] > before)


def head_text(box, rel: str) -> str:
    return box.wt_git("show", f"HEAD:{rel}")


@pytest.mark.parametrize("kind", list(CHECKPOINTS))
@pytest.mark.parametrize("case, committed", [
    ("дописанная функция", True),
    ("правка помощника", False),
    ("правка только комментария", False),
    ("правка функции другой задачи", False),
])
def test_ac6_checkpoint_outcome_equals_rule(box, case, committed, kind):
    """Исход чекпоинта по файлу модуля задачи равен выводу `guard.appended_test_functions` на байтах базы ветки и рабочей копии — на успешном шаге и на таймауте.

    Сценарий: роль оставила `tests/test_shared.py` незакоммиченным:
    дописанная функция (ошибок нет, функция добавлена — закоммичено:
    голова кодовой ветки сдвинута, блоб файла на ней равен рабочей
    копии); правка помощника, правка только комментария вне функций,
    правка функции другой задачи (ошибки есть либо добавленных нет —
    откачено: голова прежняя, файл равен базе, запись журнала называет
    файл). Ожидаемый исход — литерал случая и вывод правила, вызванного
    здесь же.

    Ловит мутацию: правило файла модуля подключено только к успешному
    чекпоинту — на таймауте законное добавление откатывается; файл модуля
    откатывается целиком при законном добавлении; правка помощника
    коммитится; правка файла модуля без добавленных функций коммитится.
    """
    head = shared_head(box, case)
    (box.wt / SHARED).write_text(head, encoding="utf-8")
    added, errors = guard.appended_test_functions(
        SHARED, box.base_texts[SHARED].encode("utf-8"), head.encode("utf-8"))
    assert (not errors and bool(added)) is committed, box.note(f"{case}: {added} {errors}")
    head_before = box.wt_git("rev-parse", "HEAD").strip()
    before = box.last_step_id()

    CHECKPOINTS[kind](store.db(), box.TASK, ROLE)

    head_after = box.wt_git("rev-parse", "HEAD").strip()
    journal = journal_after(box, before)
    if committed:
        assert head_after != head_before, box.note(f"{kind}/{case}: не закоммичено\n{journal}")
        assert head_text(box, SHARED) == head, box.note(f"{kind}/{case}")
    else:
        assert head_after == head_before, box.note(f"{kind}/{case}: закоммичено\n{journal}")
        assert (box.wt / SHARED).read_text(encoding="utf-8") == box.base_texts[SHARED], \
            box.note(f"{kind}/{case}: файл не откачен")
        assert SHARED in journal, box.note(f"{kind}/{case}: журнал не называет файл\n{journal}")


def test_ac6_timeout_commits_addition_and_reverts_foreign_edit(box):
    """Таймаут шага: законное добавление функции в файл модуля закоммичено, правка чужой функции в другом файле модуля откачена.

    Сценарий: рабочая копия несёт дописанную функцию в
    `tests/test_shared.py` и правку метода другой задачи в
    `tests/test_classy.py`; `checkpoint.commit_timeout_checkpoint`.

    Ловит мутацию: решение по файлу модуля принимается одно на шаг — при
    одном нарушении откатывается и законное добавление; правка чужой
    функции коммитится вместе с законной.
    """
    head = shared_head(box, "дописанная функция")
    (box.wt / SHARED).write_text(head, encoding="utf-8")
    classy = box.base_texts[CLASSY].replace("assert self.helper() + value > 0",
                                            "assert self.helper() + value >= 0")
    (box.wt / CLASSY).write_text(classy, encoding="utf-8")
    before = box.last_step_id()

    checkpoint.commit_timeout_checkpoint(store.db(), box.TASK, ROLE)

    journal = journal_after(box, before)
    assert head_text(box, SHARED) == head, box.note(journal)
    assert head_text(box, CLASSY) == box.base_texts[CLASSY], box.note(journal)
    assert (box.wt / CLASSY).read_text(encoding="utf-8") == box.base_texts[CLASSY], \
        box.note(journal)


def test_ac6_deleted_module_file_restored(box):
    """Шаг удалил файл модуля — чекпоинт восстанавливает его к базе, коммита нет.

    Ловит мутацию: удаление файла модуля засчитано правкой файла модуля и
    закоммичено (файла нет на голове).
    """
    (box.wt / SHARED).unlink()
    head_before = box.wt_git("rev-parse", "HEAD").strip()

    checkpoint.commit_success_checkpoint(store.db(), box.TASK, ROLE)

    assert box.wt_git("rev-parse", "HEAD").strip() == head_before
    assert (box.wt / SHARED).read_text(encoding="utf-8") == box.base_texts[SHARED], \
        box.note("файл модуля не восстановлен")


def test_ac6_second_step_edits_own_committed_function(box):
    """Второй шаг автора тестов правит свою функцию, дописанную и закоммиченную первым шагом, — правка закоммичена.

    Сценарий: первый шаг дописывает функцию — успешный чекпоинт её
    коммитит; второй шаг меняет тело той же функции — успешный чекпоинт
    коммитит и правку: база сравнения — база ветки задачи, где функции
    нет, а не голова кодовой ветки.

    Ловит мутацию: база чекпоинта — голова кодовой ветки, правка своей
    ранее закоммиченной функции признана правкой функции базы и
    откатывается.
    """
    name = f"test_ac1_{word(box.rng)}"
    first = box.append(SHARED, function_text(name, body=("assert 1 > 0",)))
    (box.wt / SHARED).write_text(first, encoding="utf-8")
    checkpoint.commit_success_checkpoint(store.db(), box.TASK, ROLE)
    assert head_text(box, SHARED) == first, box.note("первый шаг не закоммичен")
    second = box.append(SHARED, function_text(name, body=(f"assert {box.value} > 1",)))
    (box.wt / SHARED).write_text(second, encoding="utf-8")
    before = box.last_step_id()

    checkpoint.commit_success_checkpoint(store.db(), box.TASK, ROLE)

    assert head_text(box, SHARED) == second, box.note(journal_after(box, before))


# ---------------------------------------------------------------- AC-7

@pytest.mark.parametrize("case, expected", [
    ("дописанная функция", True),
    ("дописанная функция закоммичена ролью", True),
    ("правка только комментария", False),
    ("дописанный метод в файле вне зон", False),
])
def test_ac7_own_long_lived_test_counts_appended_function(box, case, expected):
    """`runner.own_long_lived_test` истинна только при дописанной функции в файле модуля из зон.

    Сценарий: зоны — `[tests/test_shared.py]`. Дописанная функция в
    файле модуля (в рабочей копии и закоммиченная ролью) — истина; правка
    одного комментария в файле модуля — ложь; дописанный метод в
    `tests/test_classy.py`, не названном в зонах, — ложь.

    Ловит мутацию: артефакт засчитан по любому изменённому файлу `tests/`
    (комментарий или файл вне зон дают истину); дописанная функция в файле
    модуля не засчитана.
    """
    zones = [SHARED]
    if case.startswith("дописанная функция"):
        (box.wt / SHARED).write_text(shared_head(box, "дописанная функция"), encoding="utf-8")
        if case.endswith("ролью"):
            box.wt_git("add", "--", SHARED)
            box.wt_git("commit", "-q", "-m", "роль: дописанная функция")
    elif case == "правка только комментария":
        (box.wt / SHARED).write_text(shared_head(box, case), encoding="utf-8")
    else:
        (box.wt / CLASSY).write_text(
            box.append(CLASSY, method_text(f"test_ac1_{word(box.rng)}")), encoding="utf-8")
    profile = project_profile.for_task(store.db(), box.TASK).profile

    answer = runner.own_long_lived_test(box.wt, box.TASK, profile, zones)

    assert answer is expected, box.note(case)
