"""Правило постоянной остановки платных шагов после пересмотра ревью."""
import re

THRESHOLD = 3
VERDICTS = frozenset(("approved", "changes_requested", "escalate"))
SAFE_HINT = ("Пересмотр открыт: допустимы анализ, ANSWER, сверка, пауза и безопасное "
             "закрытие; платные шаги этой задачи запрещены.")


def _iteration(value):
    if type(value) is int and value > 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        try:
            number = int(value)
        except ValueError:
            return None
        return number if number > 0 else None
    return None


def history(task_id: str, events: list[dict], last_iteration: int | str | None,
            complete: bool) -> dict:
    """Подтверждённые номера считаются отдельно от последнего номера снимка."""
    if (not isinstance(task_id, str) or not task_id or not isinstance(events, list)
            or not all(isinstance(event, dict) for event in events)
            or type(complete) is not bool
            or (last_iteration is not None and not isinstance(last_iteration, (int, str)))):
        raise ValueError("invalid history arguments")
    known = {}
    uncertain = not complete
    for event in events:
        if event.get("task_id") != task_id or event.get("accepted") is False:
            continue
        number = _iteration(event.get("iteration"))
        status = event.get("status")
        if (event.get("accepted") is not True or number is None
                or not isinstance(status, str) or status not in VERDICTS):
            uncertain = True
            continue
        if number in known and known[number] != status:
            uncertain = True
        known[number] = status
    last = max(known, default=None)
    if last_iteration is not None and not (type(last_iteration) is int and last_iteration == 0):
        saved = _iteration(last_iteration)
        if saved is None or saved != last:
            uncertain = True
        if saved is not None:
            last = max(saved, last or saved)
    return {"count": len(known), "last_iteration": last, "uncertain": uncertain}


def decision(count: int, uncertain: bool, opened: bool, action: str,
             state: str, evidence_ok: bool) -> dict:
    from . import fsm
    if (type(count) is not int or count < 0
            or any(type(v) is not bool for v in (uncertain, opened, evidence_ok))
            or not isinstance(action, str) or action not in ("safe", "paid", "resume", "return", "approved")
            or not isinstance(state, str) or state not in fsm.STATES):
        raise ValueError("invalid decision arguments")
    reason, opening = "", False
    if action == "safe":
        pass
    elif state in fsm.TERMINAL_STATES:
        reason = "terminal"
    elif opened:
        reason = "review_checkpoint"
    elif action in ("return", "paid", "resume") and count >= THRESHOLD:
        reason, opening = "review_checkpoint", True
    elif action in ("return", "paid", "resume") and uncertain:
        reason, opening = "history_uncertain", action == "return"
    elif action in ("return", "paid", "resume") and not evidence_ok:
        reason = "evidence_unavailable"
    return {"allow": not bool(reason), "open": opening, "reason": reason}


def answer_notice(task_id: str, state: str, opened: bool, action: str) -> dict:
    from . import fsm
    if (not isinstance(task_id, str) or not task_id or not isinstance(state, str)
            or state not in fsm.STATES or type(opened) is not bool or not isinstance(action, str)):
        raise ValueError("invalid notice arguments")
    if opened:
        return {"action": action + ", пересмотр: платные шаги запрещены", "hint": SAFE_HINT}
    if state == "escalated":
        return {"action": action + ", ждёт approve",
                "hint": f"дальше: artel.py approve {task_id} (снятие эскалации)"}
    return {"action": action, "hint": None}


# Адаптеры границ пульта используют чистые контракты выше; SQL живёт в store.
def evidence(conn, task_id):
    from . import artifact_branch, gitcmd, workspace
    code = gitcmd.head_sha(workspace.path(task_id))
    docs = artifact_branch.ref_head(task_id)
    spec = None
    if docs:
        repo = workspace.task_repo(task_id)
        rel = f"tasks/{task_id}/SPEC.md"
        text, error = gitcmd.show(docs, rel, repo=repo)
        if text is not None and not error:
            result = gitcmd.in_repo(repo, "rev-parse", "--verify", f"{docs}:{rel}")
            blob = result.stdout.strip() if result.returncode == 0 else ""
            # Успешное чтение из полного commit SHA уже даёт адресуемую
            # версию SPEC, даже если отдельный blob-id не удалось прочесть.
            spec = blob if re.fullmatch(r"[0-9a-f]{40}", blob) else docs
    return {"code_sha": code or None, "docs_sha": docs or None, "spec_sha": spec}


def _complete_history(events, steps, transitions):
    """Новый факт не закрывает пробел в старом журнале принятия."""
    accepted = {event["step_id"]: event for event in events}
    by_id = {event["id"]: event for event in events}
    linked = {row["step_id"]: by_id.get(row["event_id"]) for row in transitions}
    covered = set()
    pending = False
    state = None
    for row in steps:
        if row["action"] == "review accepted":
            event = accepted.get(row["id"])
            if event is None:
                return False
            import json
            try:
                detail = json.loads(row["detail"])
            except (ValueError, TypeError):
                return False
            if (not isinstance(detail, dict)
                    or _iteration(detail.get("iteration")) != _iteration(event["iteration"])
                    or detail.get("status") != event["status"]):
                return False
            covered.add(row["id"])
            pending = True
        elif row["action"].startswith("state -> "):
            target = row["action"][9:]
            detail = row["detail"] or ""
            verdict_transition = state == "review" and (
                target == "acceptance" and detail.startswith("ревью пройдено") or
                target == "in_dev" and detail.startswith("замечания ревью, итерация ") or
                target == "escalated" and detail.startswith(("эскалация от ревьювера", "лимит ревью ")))

            event = linked.get(row["id"])
            replay = event is not None and event["step_id"] in covered and (
                event["status"] == "approved" and target == "acceptance" or
                event["status"] in ("changes_requested", "escalate") and target in ("in_dev", "escalated"))
            if verdict_transition and not (pending or replay):
                return False
            state = target
            pending = False
    return len(covered) == len(events)


def snapshot(conn, task_id, *, unanchored_versions=True):
    import json
    from . import store
    t, events, stop, steps, publications, transitions = store.review_snapshot_data(conn, task_id)
    complete = _complete_history(events, steps, transitions)
    h = history(task_id, events, t["reviewed_iter"], complete)
    latest = events[-1] if events else {}
    anchor = stop or latest
    # Для запрета без вердикта/остановки достаточно истории журнала.
    # Проекция для Оператора дополнительно показывает текущие версии.
    current = (evidence(conn, task_id) if unanchored_versions or events or stop else
               dict.fromkeys(("code_sha", "docs_sha", "spec_sha")))
    reasons = json.loads(stop["reasons"]) if stop else []
    versions = {k: anchor.get(k) or current[k] for k in current}
    # Только подтверждённые собственные публикации образуют допустимую
    # цепочку от исходной опоры; внешний коммит между ними не скрывается.
    published_docs = anchor.get("docs_sha")
    answer_sha = None
    for publication in publications:
        if stop and publication["checkpoint_id"] == stop["checkpoint_id"]:
            answer_sha = publication["commit_sha"]
            if publication["parent_sha"] == published_docs:
                published_docs = publication["commit_sha"]
    if events or stop:
        for key, value in current.items():
            if value is None:
                h["uncertain"] |= bool(anchor.get(key)) or bool(stop) or h["count"] >= THRESHOLD
                reasons.append(f"{key}: версия недоступна; нужна сверка")
            elif (stop and anchor.get(key) and value != anchor[key]
                  and not (key == "docs_sha" and value == published_docs)):
                reasons.append(f"{key}: версия изменилась {anchor[key]} -> {value}")
    uncertain_cost = bool(t["spent_estimate_usd"])
    pending = False
    for row in steps:
        action = row["action"]
        if action == "agent run started":
            uncertain_cost |= pending
            pending = True
        if action.startswith("agent cost"):
            pending = False
            if any(word in action for word in ("LOST", "PARTIAL", "ESTIMATED", "UNKNOWN", "UNCHARGED")):
                uncertain_cost = True
        if action == "agent run SKIPPED" or (
                action.startswith("agent run") and "стоимость $" in (row["detail"] or "")):
            pending = False
    uncertain_cost |= pending
    return {"task_id": task_id, "state": t["state"], **h,
            "opened": stop is not None, "checkpoint_id": stop["checkpoint_id"] if stop else None,
            "route": stop["route"] if stop else None, "reasons": sorted(set(reasons)),
            "verdict": {"iteration": latest["iteration"], "status": latest["status"]} if latest else None,
            **versions, "answer_sha": answer_sha, "spent_usd": t["spent_usd"],
            "cost_uncertain": bool(uncertain_cost),
            "next": SAFE_HINT if stop else ("История неполна: нужна сверка." if h["uncertain"] else "Штатные гейты задачи.")}


def display(conn, task_id):
    import json
    return "review_checkpoint=" + json.dumps(snapshot(conn, task_id), ensure_ascii=False, sort_keys=True)


def hold(conn, task_id, action, reason="", *, route=None, fields=None):
    """Отказ до выдачи; открытие и сопутствующие поля фиксируются совместно."""
    from . import fsm, store
    view = snapshot(conn, task_id, unanchored_versions=False)
    result = decision(view["count"], view["uncertain"], view["opened"], action, view["state"], True)
    if result["allow"]:
        return None
    if result["open"] or (view["opened"] and action == "return"):
        with store.review_transaction(conn) as tx:
            # Писатели сериализованы: повтор не теряет чужую причину.
            fresh = snapshot(tx, task_id, unanchored_versions=False)
            reasons = [result["reason"]] + (reason if isinstance(reason, list) else [reason] if reason else [])
            reasons += fresh["reasons"]
            if fresh["opened"]:
                stop_id = store.save_review_stop(tx, task_id, fresh["route"], reasons, fresh)
                if fresh["state"] != "escalated" and fresh["state"] not in fsm.TERMINAL_STATES:
                    store.set_state(tx, task_id, "escalated", "fsm", expected_state=fresh["state"],
                                    detail=f"пересмотр {stop_id}: {', '.join(reasons)}")
            else:
                import uuid
                stop_id = uuid.uuid4().hex
                initial = evidence(tx, task_id)
                if fields:
                    store.update_task(tx, task_id, **fields)
                if fresh["state"] != "escalated" and fresh["state"] not in fsm.TERMINAL_STATES:
                    store.update_task(tx, task_id, escalated_from=route or fresh["state"])
                    store.set_state(tx, task_id, "escalated", "fsm", expected_state=fresh["state"],
                                    detail=f"пересмотр {stop_id}: {', '.join(reasons)}")
                # Переход публикует паспорт. Опора открытия включает этот
                # собственный коммит, а опора принятого вердикта неизменна.
                current = evidence(tx, task_id)
                versions = {key: current[key] or initial[key] or fresh[key] for key in current}
                reasons += [f"{key}: версия недоступна; нужна сверка"
                            for key in current if current[key] is None]
                store.save_review_stop(tx, task_id, route or fresh["state"], reasons,
                                       versions, checkpoint_id=stop_id)
        view = snapshot(conn, task_id)
    label = view["checkpoint_id"] or "история неполна, нужна сверка"
    return (f"[{task_id}] {result['reason']}: пересмотр {label}; платные шаги этой задачи запрещены. "
            + "; ".join(view["reasons"]))


def refuse(conn, task_id, action="paid", *, record_evidence=False):
    from . import store
    reason = hold(conn, task_id, action)
    if reason:
        if record_evidence:
            view = snapshot(conn, task_id)
            if view["opened"]:
                with store.review_transaction(conn) as tx:
                    store.save_review_stop(tx, task_id, view["route"], view["reasons"], view)
                store.journal(conn, task_id, "fsm", "review checkpoint launch refused", reason)
        raise SystemExit(reason)


def return_to_work(conn, task_id, state, actor, *, expected_state, detail="", **kwargs):
    """Содержательные возвраты используют тот же запрет, что граница процесса."""
    from . import store
    reason = hold(conn, task_id, "return", detail, route=expected_state)
    if reason:
        print(reason)
        return
    store.set_state(conn, task_id, state, actor, expected_state=expected_state, detail=detail, **kwargs)


def refuse_opened(task_id, action="paid"):
    from . import store
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    if store.review_checkpoint_opened(conn, task_id):
        refuse(conn, task_id, action)


def repeated_return(task_id, reasons):
    """Уже сохранённый возврат — чтение; новые причины требуют lease команды."""
    import json
    from . import store
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    if not store.review_checkpoint_opened(conn, task_id):
        return False
    view = snapshot(conn, task_id)
    _, stop = store.review_facts(conn, task_id)
    if (view["state"] != "escalated" or stop is None
            or not (set(reasons) | set(view["reasons"])) <= set(json.loads(stop["reasons"]))):
        return False
    print(f"[{task_id}] review_checkpoint: пересмотр {view['checkpoint_id']}; "
          "платные шаги этой задачи запрещены. " + "; ".join(view["reasons"]))
    return True
