"""Публичные правила учёта ревью и запрета новой выдачи.

Группа: долгоживущий
Красен до реализации: модуль orchestrator.review_checkpoint ещё не реализован
Только чистые H/D/N: никаких схем хранения, процессов и фикстур FSM.
"""
import copy
import importlib.util
import itertools

import pytest

@pytest.mark.parametrize("last", [7, "007"])
def test_ac1_sparse_confirmed_history(last):
    """Два подтверждённых события с разрывом допускают прежний платный вход.

    Ловит мутацию: подмена числа событий последним номером останавливает выдачу на 7.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "history"), "H ещё нет"
    assert hasattr(review_checkpoint, "decision"), "D ещё нет"
    events = [
        {"task_id": "A", "iteration": 1, "status": "approved", "accepted": True},
        {"task_id": "A", "iteration": "7", "status": "escalate", "accepted": True},
    ]
    before = copy.deepcopy(events)
    result = review_checkpoint.history("A", events, last, True)
    assert result == {"count": 2, "last_iteration": 7, "uncertain": False}
    assert type(result["count"]) is int
    assert events == before
    assert {key: value for key, value in review_checkpoint.decision(result["count"], result["uncertain"], False,
                                      "paid", "in_dev", True).items() if key in ("allow", "open", "reason")} == {
        "allow": True, "open": False, "reason": ""}
    missing = review_checkpoint.history("A", [], last, False)
    assert missing == {"count": 0, "last_iteration": 7, "uncertain": True}
    assert {key: value for key, value in review_checkpoint.decision(0, True, False, "paid", "in_dev", True).items() if key in ("allow", "open", "reason")} == {
        "allow": False, "open": False, "reason": "history_uncertain"}

@pytest.mark.parametrize("count,uncertain,evidence_ok,expected", [
    (2, False, True, (True, False, "")),
    (3, False, True, (False, True, "review_checkpoint")),
    (4, False, True, (False, True, "review_checkpoint")),
    (3, True, False, (False, True, "review_checkpoint")),
    (2, True, False, (False, True, "history_uncertain")),
    (2, False, False, (False, False, "evidence_unavailable")),
])
def test_ac3_return_threshold(count, uncertain, evidence_ok, expected):
    """Отказ приёмки открывает пересмотр по числу всех вердиктов.

    Ловит мутацию: порог 4 либо ранний отказ по версиям теряет открытие при трёх фактах.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "decision"), "D ещё нет"
    result = review_checkpoint.decision(count, uncertain, False, "return", "acceptance", evidence_ok)
    assert {key: value for key, value in result.items() if key in ("allow", "open", "reason")} == dict(zip(("allow", "open", "reason"), expected))
    assert type(result["allow"]) is bool and type(result["open"]) is bool

@pytest.mark.parametrize("statuses", [
    ["approved", "changes_requested", "escalate"],
    ["approved", "approved", "changes_requested"],
    ["approved", "approved", "escalate"],
])
def test_ac4_all_accepted_verdicts(statuses):
    """Третье отрицательное принятое событие учитывается вместе с одобрениями.

    Ловит мутацию: учёт только approved занижает число смешанных вердиктов.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "history"), "H ещё нет"
    assert hasattr(review_checkpoint, "decision"), "D ещё нет"
    events = [dict(task_id="A", iteration=i, status=status, accepted=True)
              for i, status in enumerate(statuses, 1)]
    for ordering in itertools.permutations(events):
        supplied = list(ordering)
        before = copy.deepcopy(supplied)
        assert review_checkpoint.history("A", supplied, 3, True) == {
            "count": 3, "last_iteration": 3, "uncertain": False}
        assert supplied == before
    assert {key: value for key, value in review_checkpoint.decision(3, False, False, "return", "review", True).items() if key in ("allow", "open", "reason")} == {
        "allow": False, "open": True, "reason": "review_checkpoint"}

@pytest.mark.parametrize("state", ["spec_writing", "spec_audit", "spec_gate", "tests_writing", "in_dev", "verifying", "review", "acceptance", "merge_gate", "awaiting_human", "escalated", "done", "killed"])
@pytest.mark.parametrize("action", ["return", "paid", "resume", "approved", "safe"])
@pytest.mark.parametrize("count", [0, 2, 3, 4])
@pytest.mark.parametrize("uncertain", [False, True])
@pytest.mark.parametrize("opened", [False, True])
@pytest.mark.parametrize("evidence_ok", [False, True])
def test_ac5_decision_order(state, action, count, uncertain, opened, evidence_ok):
    """Конечная таблица действий сохраняет бесплатные пути и приоритет остановок.

    Ловит мутацию: проверка порога перед safe блокирует чтение либо approved без возврата.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "decision"), "D ещё нет"
    expected = {"allow": True, "open": False, "reason": ""}
    if action == "safe":
        pass
    elif state in ("done", "killed"):
        expected = {"allow": False, "open": False, "reason": "terminal"}
    elif opened:
        expected = {"allow": False, "open": False, "reason": "review_checkpoint"}
    elif action in ("return", "paid", "resume"):
        if count >= 3:
            expected = {"allow": False, "open": True, "reason": "review_checkpoint"}
        elif uncertain:
            expected = {"allow": False, "open": action == "return", "reason": "history_uncertain"}
        elif not evidence_ok:
            expected = {"allow": False, "open": False, "reason": "evidence_unavailable"}
    assert {key: value for key, value in review_checkpoint.decision(count, uncertain, opened, action, state, evidence_ok).items() if key in ("allow", "open", "reason")} == expected

@pytest.mark.parametrize("status", ["approved", "changes_requested", "escalate"])
def test_ac6_normalized_deduplication(status):
    """Повторы нормализованного номера считаются один раз независимо от порядка.

    Ловит мутацию: строковый ключ создаёт лишний факт либо чужая задача увеличивает счёт.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "history"), "H ещё нет"
    events = [dict(task_id="A", iteration=i, status=status, accepted=True)
              for i in [1, "1", "01"]]
    events.extend([
        dict(task_id="B", iteration=9, status="approved", accepted=True),
        dict(task_id="A", iteration=7, status="approved", accepted=False),
    ])
    for supplied in [events, list(reversed(events)), events + events]:
        before = copy.deepcopy(supplied)
        assert review_checkpoint.history("A", supplied, "01", True) == {
            "count": 1, "last_iteration": 1, "uncertain": False}
        assert supplied == before

@pytest.mark.parametrize("record", [
    {"task_id": "A", "iteration": True, "status": "approved", "accepted": True},
    {"task_id": "A", "iteration": 0, "status": "approved", "accepted": True},
    {"task_id": "A", "iteration": -1, "status": "approved", "accepted": True},
    {"task_id": "A", "iteration": "bad", "status": "approved", "accepted": True},
    {"task_id": "A", "iteration": 2.5, "status": "approved", "accepted": True},
    {"task_id": "A", "iteration": 2, "status": "ready", "accepted": True},
    {"task_id": "A", "status": "approved", "accepted": True},
])
def test_ac6_corrupt_accepted_event(record):
    """Повреждённое принятое событие сохраняет риск и не добавляет подтверждение.

    Ловит мутацию: bool принимается за номер либо невалидный статус засчитывается как вердикт.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "history"), "H ещё нет"
    events = [dict(task_id="A", iteration=1, status="approved", accepted=True), record]
    before = copy.deepcopy(events)
    assert review_checkpoint.history("A", events, 1, True) == {
        "count": 1, "last_iteration": 1, "uncertain": True}
    assert events == before

@pytest.mark.parametrize("status", ["changes_requested", "escalate"])
def test_ac6_conflicting_statuses(status):
    """Конфликт статусов сохраняет один доказанный номер и неполноту.

    Ловит мутацию: последняя запись молча побеждает и скрывает конфликт.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "history"), "H ещё нет"
    events = [dict(task_id="A", iteration=1, status="approved", accepted=True),
              dict(task_id="A", iteration="01", status=status, accepted=True)]
    for supplied in [events, list(reversed(events)), events * 2]:
        assert review_checkpoint.history("A", supplied, 1, True) == {
            "count": 1, "last_iteration": 1, "uncertain": True}

@pytest.mark.parametrize("state", ["spec_writing", "spec_audit", "spec_gate", "tests_writing", "in_dev", "verifying", "review", "acceptance", "merge_gate", "awaiting_human", "escalated", "done", "killed"])
def test_ac7_paid_opened_in_any_state(state):
    """Восстановленное состояние не снимает сохранённый запрет новой роли.

    Ловит мутацию: защита только in_dev допускает оплачиваемое review.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "decision"), "D ещё нет"
    reason = "terminal" if state in ("done", "killed") else "review_checkpoint"
    assert {key: value for key, value in review_checkpoint.decision(2, False, True, "paid", state, True).items() if key in ("allow", "open", "reason")} == {
        "allow": False, "open": False, "reason": reason}

@pytest.mark.parametrize("count", [0, 2, 3, 7])
@pytest.mark.parametrize("evidence_ok", [False, True])
def test_ac8_resume_cannot_clear_opened(count, evidence_ok):
    """Полнота доказательств и уменьшенный после сверки счёт не разрешают продолжение.

    Ловит мутацию: approve считает совпадение версий разрешением несмотря на opened.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "decision"), "D ещё нет"
    assert {key: value for key, value in review_checkpoint.decision(count, False, True, "resume", "escalated", evidence_ok).items() if key in ("allow", "open", "reason")} == {
        "allow": False, "open": False, "reason": "review_checkpoint"}

@pytest.mark.parametrize("numbers,expected_count", [([3, 4], 2), ([1, 2, 4], 3), ([4, 8, 11, 15], 4)])
def test_ac10_old_high_iterations_are_facts(numbers, expected_count):
    """Четвёртый номер не равен четырём вердиктам и не отменяет прежнюю остановку.

    Ловит мутацию: миграция использует максимум iteration вместо количества событий.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "history"), "H ещё нет"
    assert hasattr(review_checkpoint, "decision"), "D ещё нет"
    events = [dict(task_id="A", iteration=n, status="approved", accepted=True) for n in numbers]
    result = review_checkpoint.history("A", events, numbers[-1], True)
    assert result == {"count": expected_count, "last_iteration": numbers[-1], "uncertain": False}
    assert {key: value for key, value in review_checkpoint.decision(result["count"], False, True, "paid", "in_dev", True).items() if key in ("allow", "open", "reason")} == {
        "allow": False, "open": False, "reason": "review_checkpoint"}

@pytest.mark.parametrize("last,complete,expected_last,uncertain", [
    (None, True, 7, False), (0, True, 7, False),
    (None, False, 7, True), (0, False, 7, True),
    (7, True, 7, False), ("007", True, 7, False),
    (1, True, 7, True), (9, True, 9, True),
    ("broken", True, 7, True), (True, True, 7, True),
])
def test_ac12_snapshot_completeness(last, complete, expected_last, uncertain):
    """Старый снимок и недостающий журнал требуют сверки в обе стороны.

    Ловит мутацию: снимок ниже максимума считается полным и допускает новый процесс.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "history"), "H ещё нет"
    events = [dict(task_id="A", iteration=n, status="approved", accepted=True) for n in [1, 7]]
    before = copy.deepcopy(events)
    assert review_checkpoint.history("A", events, last, complete) == {
        "count": 2, "last_iteration": expected_last, "uncertain": uncertain}
    assert events == before

@pytest.mark.parametrize("last", [None, 0])
def test_ac12_empty_confirmed_history(last):
    """Пустая полная история не выдумывает вердикт с номером ноль.

    Ловит мутацию: нулевой снимок становится одним принятым событием.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "history"), "H ещё нет"
    assert review_checkpoint.history("A", [], last, True) == {
        "count": 0, "last_iteration": None, "uncertain": False}

@pytest.mark.parametrize("state", ["spec_writing", "spec_audit", "spec_gate", "tests_writing", "in_dev", "verifying", "review", "acceptance", "merge_gate", "awaiting_human", "escalated", "done", "killed"])
@pytest.mark.parametrize("opened", [False, True])
@pytest.mark.parametrize("action", ["ANSWER создан", "ANSWER опубликован"])
def test_ac13_answer_notice(state, opened, action):
    """Подсказка ответа различает обычную эскалацию и необратимый пересмотр.

    Ловит мутацию: общий суффикс ждёт approve предлагается открытому пересмотру.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "answer_notice"), "N ещё нет"
    if opened:
        expected = {"action": action + ", пересмотр: платные шаги запрещены",
                    "hint": "Пересмотр открыт: допустимы анализ, ANSWER, сверка, пауза и безопасное закрытие; платные шаги этой задачи запрещены."}
    elif state == "escalated":
        expected = {"action": action + ", ждёт approve",
                    "hint": "дальше: artel.py approve A (снятие эскалации)"}
    else:
        expected = {"action": action, "hint": None}
    assert {key: value for key, value in review_checkpoint.answer_notice("A", state, opened, action).items() if key in ("action", "hint")} == expected

@pytest.mark.parametrize("index,bad", [(0, ''), (0, None), (1, {}), (1, [1]), (2, []), (3, 1)])
def test_ac6_history_invalid_contract(index, bad):
    """Неверный тип или контейнер даёт ValueError без разрешающего результата.

    Ловит мутацию: неверный тип bool либо неизвестное действие трактуется как обычный допуск.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "history"), "функции ещё нет"
    args = ['A', [], None, True]
    args[index] = bad
    before = copy.deepcopy(args)
    with pytest.raises(ValueError):
        review_checkpoint.history(*args)
    assert args == before

@pytest.mark.parametrize("index,bad", [(0, -1), (0, True), (0, '2'), (1, 0), (2, 1), (3, 'other'), (3, None), (4, 'unknown'), (5, 1)])
def test_ac5_decision_invalid_contract(index, bad):
    """Неверный тип или контейнер даёт ValueError без разрешающего результата.

    Ловит мутацию: неверный тип bool либо неизвестное действие трактуется как обычный допуск.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "decision"), "функции ещё нет"
    args = [2, False, False, 'paid', 'in_dev', True]
    args[index] = bad
    before = copy.deepcopy(args)
    with pytest.raises(ValueError):
        review_checkpoint.decision(*args)
    assert args == before

@pytest.mark.parametrize("index,bad", [(0, ''), (0, 1), (1, 'unknown'), (2, 1), (3, None)])
def test_ac13_answer_notice_invalid_contract(index, bad):
    """Неверный тип или контейнер даёт ValueError без разрешающего результата.

    Ловит мутацию: неверный тип bool либо неизвестное действие трактуется как обычный допуск.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "answer_notice"), "функции ещё нет"
    args = ['A', 'escalated', True, 'ANSWER создан']
    args[index] = bad
    before = copy.deepcopy(args)
    with pytest.raises(ValueError):
        review_checkpoint.answer_notice(*args)
    assert args == before

