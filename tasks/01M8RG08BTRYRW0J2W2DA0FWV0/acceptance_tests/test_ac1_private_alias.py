"""Закрытое имя `ci._commit_not_found_in_origin` отвечает так же, как публичное `ci.commit_not_found_in_origin`.

Группа: разовый

Красен до реализации: публичного `ci.commit_not_found_in_origin` ещё нет — сверка с ним падает на атрибуте, а закрытое имя сверяет подстроку «422» и на входах лжи (лимит 403, sha, `HTTP 4220`, левая граница) отвечает истиной.

Закрытое имя — переходная совместимость этой задачи (на нём стоит
существующий `tests/test_ci_status.py::CommitNotFoundInOriginTest`);
долгоживущий файл задачи не вправе обращаться к закрытым именам
`orchestrator`, поэтому сверка закрытого имени живёт здесь.
"""
import pytest

from orchestrator import ci


@pytest.mark.parametrize("why, expected", [
    ("gh не ответил: HTTP 422: No commit found for SHA: abc", True),
    ("gh не ответил: No commit found for SHA: abc (HTTP 422)", True),
    ("API rate limit exceeded for user ID 1422567.", False),
    ("No commit found for SHA: 4224a6f0", False),
    ("gh не ответил: HTTP 4220", False),
    ("gh не ответил: HTTP 1422", False),
    ("gh не ответил: XHTTP 422", False),
    ("gh не ответил: _HTTP 422", False),
    ("gh не ответил: 1HTTP 422", False),
    ("gh не ответил: gh молчал дольше 10 с", False),
])
def test_ac1_private_name_matches_public(why, expected):
    """Закрытое и публичное имя признака на входах критерия дают один и тот же ожидаемый ответ.

    Ловит мутацию: публичная функция заведена с новым правилом, а закрытое
    имя оставлено прежней подстрокой «422» (а не ссылкой на публичную) —
    на лимите 403 с `1422567` и на sha `4224a6f0` закрытое даёт истину.
    """
    assert ci.commit_not_found_in_origin(why) is expected, why
    assert ci._commit_not_found_in_origin(why) is expected, why
