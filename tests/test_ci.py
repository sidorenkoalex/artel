"""Распознавание проверок частей полного набора в `orchestrator/ci.py`: имя проверки части (`ci.full_suite_part`) и окно «части готовы, итога нет» (`ci.full_suite_pending`).

Группа: долгоживущий
Красен до реализации: функций `ci.full_suite_part` и `ci.full_suite_pending` нет — первая проверка каждого теста `hasattr(ci, ...)` падает утверждением.

Малые тесты чистых функций на фиксированных словарях проверок: без git,
без `gh` и без песочницы.
"""
import pytest

from orchestrator import ci

pytestmark = pytest.mark.size("small")


def check(name: str, status: str = "completed",
          conclusion: str | None = "success") -> dict:
    return {"name": name, "status": status, "conclusion": conclusion}


PARTS = [check(f"Часть полного набора {k}/4") for k in range(1, 5)]


@pytest.mark.parametrize("name, expected", [
    ("Часть полного набора 2/4", (2, 4)),
    ("Часть полного набора 5/4", None),
    ("Часть полного набора 2", None),
    (None, None),
])
def test_ac7_full_suite_part_parses_exact_form(name, expected):
    """Имя проверки части — префикс и «<часть>/<число частей>»; прочее — `None`.

    Сценарий: «Часть полного набора 2/4» — `(2, 4)`; часть больше числа
    частей («5/4»), имя без числа частей («2») и имя итогового задания
    `ci.FULL_SUITE_JOB` (вариант `None` в списке) — `None`.

    Ловит мутацию: граница `часть ≤ число` не проверяется — «5/4» даёт
    `(5, 4)`; имя без «/<число>» принимается; распознавание по одному
    префиксу без числа частей.
    """
    assert hasattr(ci, "full_suite_part"), "функции ещё нет"
    assert ci.full_suite_part(name if name is not None
                              else ci.FULL_SUITE_JOB) == expected


def test_ac8_full_suite_pending_window_parts_ready_final_absent():
    """Части 1–4 завершены, проверки итогового задания нет — полный набор не исполнен.

    Сценарий: первым случаем — проверки частей 1–4 зелёные, проверки
    «Синтаксис и тесты оркестратора» нет: `[ci.FULL_SUITE_JOB]`; затем
    проверка итогового задания есть — идёт (`in_progress`) или
    завершена — `[]`; частей нет и итогового нет — `[]`.

    Ловит мутацию: окно «части готовы, итога ещё нет» читается зелёным
    (`[]` при одних частях); итоговое задание ждётся и тогда, когда оно
    уже есть среди проверок.
    """
    assert hasattr(ci, "full_suite_pending"), "функции ещё нет"
    guard = check("guard")
    assert ci.full_suite_pending([guard, *PARTS]) == [ci.FULL_SUITE_JOB]
    running = check(ci.FULL_SUITE_JOB, status="in_progress", conclusion=None)
    assert ci.full_suite_pending([guard, *PARTS, running]) == []
    assert ci.full_suite_pending([guard, *PARTS,
                                  check(ci.FULL_SUITE_JOB)]) == []
    assert ci.full_suite_pending([guard]) == []
