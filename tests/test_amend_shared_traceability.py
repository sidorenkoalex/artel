"""Трассируемость `amend-tests` по функциям задачи общего файла в обеих формах команды.

Требование 5 SPEC 01M8RVD3ATST7NS041NSE3WMXF: трассируемость критериев
считается по тексту функций задачи общего файла — и в форме из рабочей
копии, и при `--from-branch` (замечание ревью R1-F1). Стенд — песочница
`AmendSharedSandbox` долгоживущего файла задачи на настоящем git
(временный дублёр, не настоящий репозиторий); случаи гоняются на обеих
формах лока и обеих формах команды.
"""
import pytest

from tests.fixtures import _sandbox
from tests.test_01m8rvd3atst7ns041nse3wmxf_amend_shared import (
    FORMS, SHARED, SHARED_SOURCE, TWO_CRITERIA, AmendSharedSandbox,
    add_function, assert_relocked, word)
from tests.test_long_lived_transitions import SPEC_TEXT

pytestmark = pytest.mark.size("medium")


@pytest.fixture
def box():
    yield from _sandbox(AmendSharedSandbox)


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("from_branch", [False, True])
def test_criterion_covered_only_by_shared_task_function_passes(box, form, from_branch):
    """Критерий, покрытый только добавленной функцией задачи общего файла, не даёт отказа трассируемости ни в одной форме команды.

    Сценарий: лок формы `form`; SPEC в ссылке документов несёт AC-1 и
    AC-2, планка покрывает только AC-1; в общий файл дописана тестовая
    функция `test_ac2_<слово>` — в рабочей копии либо коммитом кодовой
    ветки для `--from-branch`. Команда проходит: лок сдвигается, отказа
    «AC-2: нет теста» нет.

    Ловит мутацию: `--from-branch` не учитывает тексты функций задачи
    общего файла (`review.trace` не передан в `_branch_traceability_errors`)
    — отказ по трассируемости «AC-2: нет теста».
    """
    box.lock(form)
    box.artifact_commit({"SPEC.md": SPEC_TEXT.format(task=box.TASK, criteria=TWO_CRITERIA)},
                        "SPEC с двумя критериями")
    text = add_function(SHARED_SOURCE, f"test_ac2_{word(box.rng)}")
    if from_branch:
        box.wt_commit({SHARED: text})
    before, events = box.heads(), len(box.amend_details())
    if not from_branch:
        box.write_wt(SHARED, text)

    out = box.amend(from_branch=from_branch)

    assert "AC-2" not in out, box.note(out)
    assert_relocked(box, before, events, out)
