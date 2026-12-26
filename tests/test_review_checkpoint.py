"""Правила пересмотра на простых наблюдаемых фактах.

Группа: долгоживущий
Красен до реализации: в исходном коде ещё нет модуля review_checkpoint.
"""

import copy
import importlib.util

import pytest

# Фиктивные версии различны: обнаруживают перестановку оснований.
TASK = "01J00000000000000000000001"
CODE, SPEC, DOCS = "a" * 40, "b" * 40, "c" * 40
VOTES = [dict(kind="review", task_id=TASK, iteration=i, status="approved",
              fresh=True, prechecked=True, question=None,
              code_sha=CODE, docs_sha=f"{i:040x}") for i in (1, 2, 3)]
HISTORY = dict(events=VOTES, count=3, last_iteration=3,
               incomplete=False, possible_count=3)
BASE = dict(task_id=TASK, state="acceptance", history=HISTORY,
            review_iters=0, accept_rejects=0, code_sha=CODE, spec_sha=SPEC,
            docs_sha=DOCS, blockers=[], checkpoint=None, attempt=None,
            answer=None, escalated_from=None, return_reason=None,
            basis_current=True, spent_usd=15, budget_usd=50)
CHECKPOINT = dict(id="return-A", reason="нужна правка", code_sha=CODE,
                  spec_sha=SPEC, docs_sha=DOCS)
PERMIT = dict(checkpoint_id="return-A", stage="developer", started=False,
              limit_usd=5, spent_usd=0)

@pytest.mark.parametrize("count,possible,blocked,required", [(1, 1, False, False), (2, 2, False, False), (2, 2, True, False), (1, 2, False, False), (1, 3, False, True), (0, None, False, True)])
def test_ac1_before_threshold(count,possible,blocked,required):
    """Первый и второй возвраты различаются с возможным третьим при пробеле.

    Ловит мутацию: Неполная история приравнена нулю и разрешает доработку при возможном пороге.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "decide"), "функции ещё нет"
    facts = copy.deepcopy(BASE)
    facts["history"] = dict(events=VOTES[:count], count=count, last_iteration=count,
                            incomplete=possible != count, possible_count=possible)
    facts["blockers"] = ["review_limit"] if blocked else []
    result = rule.decide(facts, dict(kind="reject", reason="нужна правка"))
    assert result["review_required"] is required
    assert result["allow"] is (not required and not blocked)


@pytest.mark.parametrize("state", ["verifying", "acceptance", "merge_gate"])
def test_ac2_successful_completion(state):
    """Третий approved оставляет доступным положительное завершение.

    Ловит мутацию: Безусловная остановка по числу три запрещает приёмку или слияние.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "decide"), "функции ещё нет"
    facts = dict(copy.deepcopy(BASE), state=state)
    result = rule.decide(facts, dict(kind="approve"))
    assert result["allow"] is True
    assert result["review_required"] is False


@pytest.mark.parametrize("blockers", [[], ["acceptance_limit"]])
def test_ac3_approved_returns(blockers):
    """Три одобрения с нулём замечаний требуют пересмотра при возврате.

    Ловит мутацию: Порог проверяется по review_iters и пропускает третий возврат.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "decide"), "функции ещё нет"
    facts = dict(copy.deepcopy(BASE), blockers=blockers)
    result = rule.decide(facts, dict(kind="reject", reason="нужна правка"))
    assert result["allow"] is False
    assert result["review_required"] is True
    assert result["reason"] and result["next_action"]


@pytest.mark.parametrize("status,prior", [("changes_requested", 0), ("changes_requested", 2), ("escalate", 0), ("escalate", 2)])
def test_ac4_third_nonapproved(status,prior):
    """Третий вердикт с замечаниями или вопросом удерживает следующий цикл.

    Ловит мутацию: Учитываются только approved: третий changes_requested не открывает пересмотр.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "decide"), "функции ещё нет"
    facts = dict(copy.deepcopy(BASE), state="review", review_iters=prior,
                 history=dict(events=VOTES[:2], count=2, last_iteration=2,
                              incomplete=False, possible_count=2))
    event = dict(VOTES[2], status=status, question="Как исправлять?" if status == "escalate" else None)
    original = copy.deepcopy((facts, event))
    result = rule.decide(facts, event)
    assert result["review_required"] is True
    assert (facts, event) == original


@pytest.mark.parametrize("state", ["review", "verifying", "acceptance", "merge_gate", "escalated", "in_dev"])
def test_ac5_return_routes(state):
    """Содержательный возврат после порога удерживается во всех состояниях правила.

    Ловит мутацию: Проверяется только acceptance и пропускается возврат из verifying.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "decide"), "функции ещё нет"
    result = rule.decide(dict(copy.deepcopy(BASE), state=state),
                         dict(kind="return", reason="правка после проверки"))
    assert result["allow"] is False
    assert result["review_required"] is True


@pytest.mark.parametrize("status", ["approved", "changes_requested", "escalate"])
def test_ac6_accepted_history(status):
    """Номер семь добавляет второе событие лишь после предварительного допуска.

    Ловит мутацию: Счёт растёт до предварительного отказа либо берётся из максимального номера.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "record"), "функции ещё нет"
    history = dict(events=[VOTES[0]], count=1, last_iteration=1, incomplete=False, possible_count=1)
    event = dict(VOTES[1], iteration=7, status=status, question="Вопрос" if status == "escalate" else None)
    for rejected in (dict(event, fresh=False), dict(event, prechecked=False),
                     dict(kind="role_failed", role="reviewer")):
        result = rule.record(copy.deepcopy(history), rejected)
        for key in history:
            assert result[key] == history[key]
    result = rule.record(copy.deepcopy(history), event)
    assert result["count"] == 2
    assert result["last_iteration"] == 7
    expected = [VOTES[0], event]
    events = result["events"]
    assert isinstance(events, list) and len(events) == len(expected)
    for received, required in zip(events, expected):
        assert isinstance(received, dict)
        for key, value in required.items():
            assert key in received
            assert type(received[key]) is type(value) and received[key] == value
    assert result["incomplete"] is False
    assert result["possible_count"] == 2
    repeated = rule.record(copy.deepcopy(result), event)
    for key in result:
        assert repeated[key] == result[key]


@pytest.mark.parametrize("state,role", [("in_dev", "developer"), ("review", "reviewer"), ("escalated", "developer"), ("escalated", "reviewer")])
def test_ac7_held_launch(state,role):
    """Открытый пересмотр удерживает обе оплачиваемые роли.

    Ловит мутацию: Проверка только developer разрешает новый запуск reviewer.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "launch_decision"), "функции ещё нет"
    facts = dict(copy.deepcopy(BASE), state=state, checkpoint=CHECKPOINT,
                 return_reason=CHECKPOINT["reason"])
    result = rule.launch_decision(facts, role)
    assert result["allow"] is False
    assert result["review_required"] is True
    assert result["reason"] and result["next_action"]


ANSWER = f"""### Основание
task_id={TASK} checkpoint_id=return-A count=3 last_iteration=3 incomplete=false
code_sha={CODE} spec_sha={SPEC} docs_sha={DOCS}
Причина — нужна правка.
### Динамика
Ревью 1, 2, 3 approved. По $2 за ревью, три проверки по $0, прочие шаги $9.
Возврат на третьей приёмке. Итого $15, остаток $35. Повторов и закрытых замечаний нет.
### Диагноз
При возврате потеряна причина. Гипотеза — пропущена запись на переходе.
Пример — отказ приёмки без текста в журнале. Другие ветви не проверены.
Признаков сбоя среды или нового пожелания нет.
### Варианты
Правка — $5, риск пропуска ветви, Оператор, причина сохранена.
Пересмотр решения — $8, риск задержки, Оператор, согласован новый подход.
Разделение — неприменимо, одна запись в одном переходе.
Пауза — $0, риск задержки, Оператор, нет запусков.
### Матрица неослабления
| Что меняется | Прежнее свойство | Сохранение | Проверка | Решение |
|---|---|---|---|---|
| Запись причины | Лимит отказов | Да | Повтор отказа | Сохранить |
### Рекомендация
Одна правка до $5. Локальная причина. Остановиться при следующем возврате.
### Решение Оператора
action=review_once limit_usd=5 checkpoint_id=return-A
Разрешаю одну доработку и её ревью для восстановления причины возврата."""


@pytest.mark.parametrize("invalid", ["none", "matrix", "decision", "task", "checkpoint", "code", "spec", "docs", "role", "ordinary", "basis", "pause", "split", "redesign"])
def test_ac8_answer_authority(invalid):
    """Только актуальное полное решение с явным операторским запросом выдаёт право.

    Ловит мутацию: Наличие рекомендации принимается за решение либо не сверяется версия основания.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "authorize"), "функции ещё нет"
    facts = dict(copy.deepcopy(BASE), state="escalated", checkpoint=CHECKPOINT,
                 docs_sha="d" * 40, answer=dict(actor="operator", before_sha=DOCS, after_sha="d" * 40))
    request = dict(task_id=TASK, review_once="return-A", docs_sha="d" * 40, actor="operator")
    answer = ANSWER
    if invalid == "matrix":
        answer = answer[:answer.index("### Матрица")] + answer[answer.index("### Рекомендация"):]
    elif invalid == "decision":
        answer = answer[:answer.index("### Решение Оператора")]
    elif invalid in ("task", "checkpoint", "code", "spec"):
        old = {"task": TASK, "checkpoint": "return-A", "code": CODE, "spec": SPEC}[invalid]
        answer = answer.replace(old, "foreign")
    elif invalid == "docs":
        request["docs_sha"] = DOCS
    elif invalid == "role":
        request["actor"] = "role"
        facts["answer"]["actor"] = "role"
    elif invalid == "ordinary":
        request["review_once"] = None
    elif invalid == "basis":
        facts["basis_current"] = False
    elif invalid in ("pause", "split", "redesign"):
        answer = answer.replace("action=review_once", "action=" + invalid)
    result = rule.authorize(facts, answer, request)
    assert result["allow"] is (invalid == "none")


@pytest.mark.parametrize("cost", [1, 2])
def test_ac9_attempt_stages(cost):
    """Доработка передаёт одно право reviewer, технический повтор учитывает расход.

    Ловит мутацию: Завершение developer уничтожает право на ревью той же попытки.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "attempt"), "функции ещё нет"
    assert hasattr(rule, "launch_decision"), "функции ещё нет"
    facts = dict(copy.deepcopy(BASE), state="in_dev", attempt=copy.deepcopy(PERMIT))
    refused = rule.attempt(facts, dict(kind="refused_before_start", role="developer", cost_usd=0))
    for key in PERMIT:
        assert refused["attempt"][key] == PERMIT[key]
    started = rule.attempt(facts, dict(kind="start", role="developer", cost_usd=0))
    assert started["attempt"]["started"] is True
    facts["attempt"] = started["attempt"]
    retried = rule.attempt(facts, dict(kind="retry", role="developer", cost_usd=cost))
    assert retried["attempt"]["checkpoint_id"] == PERMIT["checkpoint_id"]
    assert retried["attempt"]["spent_usd"] == cost
    facts["attempt"] = retried["attempt"]
    completed = rule.attempt(facts, dict(kind="complete", role="developer", cost_usd=1))
    assert completed["attempt"]["stage"] == "reviewer"
    assert completed["attempt"]["started"] is False
    assert completed["attempt"]["spent_usd"] == cost + 1
    facts.update(state="review", attempt=completed["attempt"], code_sha="e" * 40)
    assert rule.launch_decision(facts, "reviewer")["allow"] is True
    assert rule.launch_decision(facts, "developer")["allow"] is False


@pytest.mark.parametrize("kind,status,required", [("review", "changes_requested", True), ("reject", "approved", True), ("approve", "approved", False)])
def test_ac10_new_return(kind,status,required):
    """Четвёртый вердикт не делает прежнее право бессрочным.

    Ловит мутацию: Завершённая попытка повторно разрешает правку после нового возврата.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "attempt"), "функции ещё нет"
    facts = dict(copy.deepcopy(BASE), attempt=dict(PERMIT, stage="finished", spent_usd=4))
    event = dict(kind=kind, reason="новая правка")
    if kind == "review":
        facts["state"] = "review"
        event = dict(VOTES[2], iteration=4, status=status)
    else:
        fourth = dict(VOTES[2], iteration=4)
        facts["history"] = dict(events=VOTES + [fourth], count=4, last_iteration=4,
                                incomplete=False, possible_count=4)
    result = rule.attempt(facts, event)
    assert result["decision"]["review_required"] is required
    assert result["decision"]["allow"] is (not required)
    if required:
        assert result["attempt"] is None


@pytest.mark.parametrize("blocker,spent,total", [(None, 4, 15), (None, 5, 15), (None, 6, 15), (None, 0, 50), ("other_escalation", 0, 15), ("missing_mandate", 0, 15), ("acceptance_limit", 0, 15), ("review_limit", 0, 15)])
def test_ac11_independent_limits(blocker,spent,total):
    """Выданное право не отменяет независимые запреты и две суммы.

    Ловит мутацию: Снятие пересмотра разрешает запуск при исчерпанной сумме попытки.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "launch_decision"), "функции ещё нет"
    facts = dict(copy.deepcopy(BASE), state="review", spent_usd=total,
                 blockers=[blocker] if blocker else [],
                 attempt=dict(PERMIT, stage="reviewer", spent_usd=spent))
    result = rule.launch_decision(facts, "reviewer")
    assert result["allow"] is (blocker is None and spent < 5 and total < 50)
    if not result["allow"]:
        assert result["reason"] and result["next_action"]


@pytest.mark.parametrize("legacy", [1, 2, 7])
def test_ac12_restore_gap(legacy):
    """Новый вердикт сохраняет прежний пробел, а подтверждения отличают счёт от номера.

    Ловит мутацию: После нового номера восемь пробел исчезает и становится доступна доработка.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "restore"), "функции ещё нет"
    assert hasattr(rule, "record"), "функции ещё нет"
    assert hasattr(rule, "decide"), "функции ещё нет"
    old = dict(task_id=TASK, state="review", reviewed_iter=legacy)
    gap = rule.restore([], [], old)
    assert gap["count"] == 0
    assert gap["last_iteration"] == legacy
    assert gap["incomplete"] is True
    assert gap["possible_count"] == legacy
    new = dict(VOTES[0], iteration=legacy + 1)
    updated = rule.record(gap, new)
    expected = [new]
    events = updated["events"]
    assert isinstance(events, list) and len(events) == len(expected)
    for received, required in zip(events, expected):
        assert isinstance(received, dict)
        for key, value in required.items():
            assert key in received
            assert type(received[key]) is type(value) and received[key] == value
    assert updated["count"] == 1
    assert updated["last_iteration"] == legacy + 1
    assert updated["incomplete"] is True
    assert updated["possible_count"] == legacy + 1
    result = rule.decide(dict(copy.deepcopy(BASE), history=updated), dict(kind="reject", reason="правка"))
    assert result["review_required"] is (legacy >= 2)
    confirmed = [VOTES[0], dict(VOTES[1], iteration=7)]
    versions = [{k: e[k] for k in ("task_id", "iteration", "status", "code_sha", "docs_sha")} for e in confirmed]
    restored = rule.restore(confirmed, versions, dict(old, reviewed_iter=7))
    assert restored["count"] == 2
    assert restored["last_iteration"] == 7
    assert restored["incomplete"] is False
    assert restored["possible_count"] == 2


@pytest.mark.parametrize("seen", [[], ["opened-A"], ["opened-A", "resolved-A"]])
def test_ac13_notification_identity(seen):
    """Повтор чтения не повторяет уведомления, новый пересмотр имеет своё событие.

    Ловит мутацию: Дедупликация по задаче скрывает новое открытие либо повторяет старое.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "presentation"), "функции ещё нет"
    facts = dict(copy.deepcopy(BASE), state="escalated", checkpoint=CHECKPOINT)
    opened = dict(id="opened-A", checkpoint_id="return-A", kind="opened", reason="нужна правка",
                  action="prepare_answer", code_sha=CODE, spec_sha=SPEC, docs_sha=DOCS)
    resolved = dict(opened, id="resolved-A", kind="resolved", action="review_once")
    next_opened = dict(opened, id="opened-B", checkpoint_id="return-B")
    events = [opened, resolved, next_opened]
    result = rule.presentation(facts, events, seen)
    assert [e["id"] for e in result["notifications"]] == [e["id"] for e in events if e["id"] not in seen]
    for notification in result["notifications"]:
        source = next(e for e in events if e["id"] == notification["id"])
        for key in ("checkpoint_id", "kind"):
            assert notification[key] == source[key]
        assert TASK in notification["message"]
    assert result["messages"]
    assert TASK in " ".join(result["messages"])
    again = rule.presentation(facts, events, [e["id"] for e in events])
    assert again["notifications"] == []



def test_ac13_unknown_cost_differs_from_zero():
    """Неизвестная стоимость отличается от известного нулевого расхода.

    Ловит мутацию: None заменён нулём, сообщения становятся одинаковыми.
    """
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint as rule
    assert hasattr(rule, "presentation"), "функции ещё нет"
    unknown = dict(copy.deepcopy(BASE), spent_usd=None, checkpoint=CHECKPOINT)
    zero = dict(copy.deepcopy(BASE), spent_usd=0, checkpoint=CHECKPOINT)
    assert rule.presentation(unknown, [], [])["messages"] != rule.presentation(zero, [], [])["messages"]
