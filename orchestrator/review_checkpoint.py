"""Правила пересмотра решения: чистые операции над подтверждёнными фактами."""

from copy import deepcopy
from decimal import Decimal, InvalidOperation
import re


def record(history, event):
    """Добавить только свежий принятый вердикт, сохранив старый пробел."""
    result = deepcopy(history)
    if (event.get("kind") != "review"
            or event.get("status") not in {"approved", "changes_requested", "escalate"}
            or not event.get("fresh") or not event.get("prechecked")):
        return result
    if any((e["task_id"], e["iteration"]) == (event["task_id"], event["iteration"])
           for e in result["events"]):
        return result
    result["events"].append(deepcopy(event))
    result["count"] = len(result["events"])
    result["last_iteration"] = max(result["last_iteration"], event["iteration"])
    if result["possible_count"] is not None:
        result["possible_count"] += 1
    return result


def restore(events, review_versions, legacy_task):
    """Сопоставить переходы с версиями документов; номер не является счётом."""
    fields = ("task_id", "iteration", "status", "code_sha", "docs_sha")
    result = dict(events=[], count=0, last_iteration=0,
                  incomplete=False, possible_count=0)
    unmatched = False
    for event in events:
        if event.get("task_id") != legacy_task["task_id"]:
            continue
        if any(all(version.get(k) == event.get(k) for k in fields)
               for version in review_versions):
            result = record(result, event)
        else:
            unmatched = True
    last = legacy_task["reviewed_iter"]
    if unmatched or last > result["last_iteration"]:
        result.update(incomplete=True, possible_count=max(last, result["count"]),
                      last_iteration=max(last, result["last_iteration"]))
    return result


def _threshold(history):
    return history["possible_count"] is None or history["possible_count"] >= 3


def _decision(required=False, reasons=()):
    reasons = list(reasons)
    if required:
        reasons.insert(0, "нужен пересмотр решения")
    return dict(allow=not reasons, review_required=required,
                reason="; ".join(reasons),
                next_action="подготовьте заключение и явное решение Оператора"
                if required else "устраните препятствия: " + "; ".join(reasons)
                if reasons else "продолжить")


def _return(event):
    return (event["kind"] in {"reject", "return"}
            or event["kind"] == "review" and event.get("fresh")
            and event.get("prechecked")
            and event["status"] in {"changes_requested", "escalate"})


def decide(facts, event):
    """Порог удерживает новый цикл, сохраняя положительное завершение."""
    from . import fsm

    if facts["state"] in fsm.TERMINAL_STATES:
        return _decision()
    if event["kind"] == "run":
        return launch_decision(facts, event["role"])
    history = record(facts["history"], event)
    required = bool(facts.get("checkpoint")) or (
        _return(event) and (_threshold(history) or bool(facts.get("attempt"))))
    reasons = list(facts.get("blockers", []))
    if required:
        cause = event.get("reason") or event.get("question") or facts.get("return_reason")
        if cause:
            reasons.append(cause)
    return _decision(required, reasons)


def launch_decision(facts, role):
    """Проверить роль, стадию, основание и независимые ограничения расходов."""
    reasons = list(facts.get("blockers", []))
    permit = facts.get("attempt")
    required = bool(facts.get("checkpoint"))
    if permit:
        if not facts.get("basis_current"):
            required = True
            reasons.append("основание попытки устарело")
        if permit["stage"] != role:
            reasons.append("эта стадия попытки недоступна")
        if permit.get("issuing"):
            reasons.append("выдача процесса не подтверждена: нужна диагностика Оператора")
        if permit.get("pending_result") == "question":
            reasons.append("вопрос роли ожидает обработки: выполните advance")
        elif permit.get("pending_result") == "unreadable":
            reasons.append("результат роли не прочитан: восстановите чтение и выполните advance")
        elif permit.get("pending_result") == "spawn_unknown":
            reasons.append("исход создания процесса неизвестен: нужна диагностика Оператора")
        if permit["spent_usd"] is None:
            reasons.append("расход попытки неизвестен")
        elif Decimal(str(permit["spent_usd"])) >= Decimal(str(permit["limit_usd"])):
            reasons.append("сумма попытки исчерпана")
    elif role in {"developer", "reviewer"} and _threshold(facts["history"]):
        required = True
    if facts.get("spent_usd") is None or facts.get("cost_unknown"):
        reasons.append("расход задачи неизвестен")
    elif (Decimal(str(facts["spent_usd"])) + Decimal(str(facts.get("spent_estimate_usd", 0)))
          >= Decimal(str(facts["budget_usd"]))):
        reasons.append("бюджет задачи исчерпан")
    if required and facts.get("checkpoint"):
        reasons.append(facts["checkpoint"]["reason"])
    return _decision(required, reasons)


def _sections(text):
    parts = re.split(r"(?m)^#{2,6}\s+([^\n]+)\n", text)
    result = {}
    for index in range(1, len(parts), 2):
        title = parts[index].strip()
        if title in result:
            return {}
        result[title] = parts[index + 1].strip()
    return result


def _fields(text):
    pairs = re.findall(r"\b([a-z_]+)=([^\s]+)", text)
    if len({key for key, _ in pairs}) != len(pairs):
        return {}
    return dict(pairs)


def _answer_lineage(facts, source):
    """Сверить непрерывность уже удостоверенных пультом переходов ANSWER.

    Предыстория содержит только переходы перед последним ответом. Сам
    последний ответ остаётся источником решения; прежний полный ответ
    не заменяет неполный текущий. Проверка Git и канала команды относится
    к сборщику фактов, как и для исходной формы одного ответа.
    """
    checkpoint = facts["checkpoint"]
    cursor = checkpoint["docs_sha"]
    seen = {cursor}
    paths = set()
    lineage = source.get("history", [])
    if not isinstance(lineage, list):
        return False
    for entry in lineage:
        if not isinstance(entry, dict):
            return False
        after = entry.get("after_sha")
        path = entry.get("path")
        if (entry.get("task_id") != facts["task_id"]
                or entry.get("checkpoint_id") != checkpoint["id"]
                or entry.get("actor") != "operator"
                or entry.get("before_sha") != cursor
                or not isinstance(after, str)
                or not re.fullmatch(r"[0-9a-f]{40}", after)
                or after in seen
                or not isinstance(path, str)
                or not re.fullmatch(
                    rf"tasks/{re.escape(facts['task_id'])}/ANSWER-[1-9][0-9]*\.md", path)
                or path in paths):
            return False
        cursor = after
        seen.add(after)
        paths.add(path)
    return (source.get("before_sha") == cursor
            and source.get("after_sha") not in seen)


def authorize(facts, answer_text, request):
    """Проверить структуру и привязки решения, не оценивать диагноз Оператора."""
    denied = _decision(True, ["нет полного актуального операторского решения"])
    cp, source = facts.get("checkpoint"), facts.get("answer")
    if not cp or not source or facts["state"] != "escalated" or facts.get("attempt"):
        return denied
    if not facts.get("basis_current") or source.get("actor") != "operator":
        return denied
    if (request.get("actor") != "operator"
            or request.get("task_id") != facts["task_id"]
            or request.get("review_once") != cp["id"]
            or request.get("docs_sha") != facts["docs_sha"]
            or not re.fullmatch(r"[0-9a-f]{40}", request.get("docs_sha") or "")
            or not _answer_lineage(facts, source)
            or source.get("after_sha") != facts["docs_sha"]
            or facts["code_sha"] != cp["code_sha"]
            or facts["spec_sha"] != cp["spec_sha"]):
        return denied
    sections = _sections(answer_text)
    required = ("Основание", "Динамика", "Диагноз", "Варианты",
                "Матрица неослабления", "Рекомендация", "Решение Оператора")
    if any(not sections.get(name) for name in required):
        return denied
    basis = _fields(sections["Основание"])
    expected = dict(task_id=facts["task_id"], checkpoint_id=cp["id"],
                    count=str(facts["history"]["count"]),
                    last_iteration=str(facts["history"]["last_iteration"]),
                    incomplete=str(facts["history"]["incomplete"]).lower(),
                    **{k: cp[k] for k in ("code_sha", "spec_sha", "docs_sha")})
    if any(basis.get(k) != v for k, v in expected.items()):
        return denied
    rows = [line.strip() for line in sections["Матрица неослабления"].splitlines()
            if line.strip().startswith("|")]
    if any(not line.endswith("|") for line in rows):
        return denied
    matrix = [[cell.strip() for cell in re.split(r"(?<!\\)\|", line)[1:-1]]
              for line in rows]
    if (len(matrix) < 3 or any(len(row) != 5 or not all(row) for row in matrix)
            or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in matrix[1])
            or any(re.fullmatch(r":?-{3,}:?", cell)
                   for row in (matrix[:1] + matrix[2:]) for cell in row)):
        return denied
    decision = _fields(sections["Решение Оператора"])
    if decision.get("action") != "review_once" or decision.get("checkpoint_id") != cp["id"]:
        return denied
    try:
        limit = Decimal(decision.get("limit_usd", ""))
        if not limit.is_finite() or limit <= 0:
            return denied
    except InvalidOperation:
        return denied
    result = _decision(False, facts.get("blockers", []))
    result["limit_usd"] = float(limit)
    return result


def attempt(facts, event):
    """Одна доработка передаёт право одному ревью; повтор сохраняет стадию."""
    permit = deepcopy(facts.get("attempt"))
    if event["kind"] not in {"start", "retry", "complete", "refused_before_start", "resume"}:
        decision = decide(facts, event)
        return dict(attempt=None if _return(event) and decision["review_required"]
                    else permit, decision=decision)
    decision = launch_decision(facts, event["role"])
    if not permit:
        return dict(attempt=permit, decision=decision)
    if event["kind"] == "refused_before_start":
        return dict(attempt=deepcopy(event.get("previous_attempt", permit)),
                    decision=decision)
    if event["kind"] == "resume":
        if (facts["state"] != "escalated" or facts.get("checkpoint")
                or event["role"] != "developer" or permit["stage"] != "developer"
                or not permit.get("pending_result")):
            return dict(attempt=permit, decision=_decision(
                False, ["нет ожидающего ответа результата доработки"]))
        permit["started"] = False
        return dict(attempt=permit, decision=_decision())
    if event["kind"] == "start":
        if decision["allow"]:
            permit["started"] = True
    elif permit["stage"] == event["role"] and permit["started"]:
        # Завершённый платный шаг учитывается даже при перерасходе внутри него.
        cost = event.get("cost_usd", 0)
        permit["spent_usd"] = (None if cost is None or permit["spent_usd"] is None
                               else float(Decimal(str(permit["spent_usd"])) + Decimal(str(cost))))
        if event["kind"] == "complete":
            permit.update(stage="reviewer" if event["role"] == "developer" else "finished",
                          started=False)
        decision = _decision()
    return dict(attempt=permit, decision=decision)


def presentation(facts, events, seen_events):
    """Показать сохранённые основания и новые события без изменения курсора."""
    history = facts["history"]
    spent = facts.get("spent_usd")
    estimate = facts.get("spent_estimate_usd", 0)
    money = ("расход и остаток неизвестны" if spent is None else
             f"расход ${spent:.2f}, "
             + (f"верхняя оценка ${estimate:.2f}, " if estimate else "")
             + ("полный расход и остаток неизвестны" if facts.get("cost_unknown") else
                f"остаток ${facts['budget_usd'] - spent - estimate:.2f}"))
    prefix = (f"{facts['task_id']}: учтено {history['count']} ревью, "
              f"последняя iteration {history['last_iteration']}, "
              f"замечаний {facts['review_iters']}; {money}.")
    if history["incomplete"]:
        prefix += " История неполна."
    cp = facts.get("checkpoint")
    permit = facts.get("attempt") or (cp or {}).get("previous_attempt")
    if permit:
        price, limit = permit["spent_usd"], permit["limit_usd"]
        prefix += (f" Расход попытки неизвестен, лимит ${limit:.2f}." if price is None else
                   f" Расход попытки ${price:.2f} из ${limit:.2f}.")
        if price is not None and price > limit:
            prefix += f" Перерасход попытки ${price - limit:.2f}."

    def message(basis):
        return (f"{prefix} Пересмотр {basis.get('checkpoint_id', basis.get('id'))}: "
                f"{basis['reason']}. Код {basis['code_sha']}, SPEC {basis['spec_sha']}, "
                f"документы {basis['docs_sha']}. "
                + (f"Решение Оператора: {basis['action']}." if basis.get("kind") == "resolved"
                   else "Подготовьте заключение и ответ Оператора."))

    return dict(messages=[message(cp) if cp else prefix],
                notifications=[dict(event, message=message(event)) for event in events
                               if event["id"] not in seen_events])
