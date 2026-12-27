"""Правило постоянной остановки платных шагов после пересмотра ревью."""
import re

THRESHOLD = 3
STATES = frozenset(("spec_writing", "spec_audit", "spec_gate", "tests_writing",
                    "in_dev", "verifying", "review", "acceptance", "merge_gate",
                    "awaiting_human", "escalated", "done", "killed"))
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
    if (type(count) is not int or count < 0
            or any(type(v) is not bool for v in (uncertain, opened, evidence_ok))
            or not isinstance(action, str) or action not in ("safe", "paid", "resume", "return", "approved")
            or not isinstance(state, str) or state not in STATES):
        raise ValueError("invalid decision arguments")
    reason, opening = "", False
    if action == "safe":
        pass
    elif state in ("done", "killed"):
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
    if (not isinstance(task_id, str) or not task_id or not isinstance(state, str)
            or state not in STATES or type(opened) is not bool or not isinstance(action, str)):
        raise ValueError("invalid notice arguments")
    if opened:
        return {"action": action + ", пересмотр: платные шаги запрещены", "hint": SAFE_HINT}
    if state == "escalated":
        return {"action": action + ", ждёт approve",
                "hint": f"дальше: artel.py approve {task_id} (снятие эскалации)"}
    return {"action": action, "hint": None}


# Адаптеры границ пульта используют чистые контракты выше; SQL живёт в store.
def evidence(conn, task_id):
    import hashlib
    from . import artifact_source, artifact_branch, gitcmd, store, workspace
    t = store.get_task(conn, task_id)
    source, _ = artifact_source.resolve(conn, task_id)
    code = gitcmd.head_sha(workspace.path(task_id))
    docs = artifact_branch.ref_head(task_id)
    spec, error = gitcmd.show(source, f"tasks/{task_id}/SPEC.md",
                             repo=workspace.task_repo(task_id))
    return {"code_sha": code or None, "docs_sha": docs or None,
            "spec_sha": hashlib.sha256(spec.encode()).hexdigest() if spec is not None else None}


def snapshot(conn, task_id):
    import json
    from . import store
    t, events, stop, steps = store.review_snapshot_data(conn, task_id)
    # Старый журнал без нового принятого события не доказывает ни номер,
    # ни статус. Его наличие требует сверки, а не догадки по счётчику.
    old_review = [r for r in steps if r["action"] == "state -> review"]
    complete = bool(events) or not old_review or not t["reviewed_iter"]
    h = history(task_id, events, t["reviewed_iter"], complete)
    latest = events[-1] if events else {}
    anchor = stop or latest
    current = evidence(conn, task_id)
    reasons = json.loads(stop["reasons"]) if stop else []
    versions = {k: anchor.get(k) or current[k] for k in current}
    if events or stop:
        for key, value in current.items():
            if value is None:
                h["uncertain"] |= bool(anchor.get(key)) or bool(stop) or h["count"] >= THRESHOLD
                reasons.append(f"{key}: версия недоступна; нужна сверка")
            elif stop and anchor.get(key) and value != anchor[key]:
                reasons.append(f"{key}: версия изменилась {anchor[key]} -> {value}")
    answered = [r for r in steps if r["action"].startswith("ANSWER создан")]
    # SHA берётся только из подтверждённого события публикации, не из файла.
    answer_sha = None
    if answered:
        match = re.search(r"(?:^|\s)answer_sha=([0-9a-f]{40})(?:\s|$)", answered[-1]["detail"] or "")
        if match:
            answer_sha = match[1]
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
    from . import store
    view = snapshot(conn, task_id)
    result = decision(view["count"], view["uncertain"], view["opened"], action, view["state"], True)
    if result["allow"]:
        return None
    if result["open"] or (view["opened"] and action == "return"):
        with store.review_transaction(conn) as tx:
            # Писатели сериализованы: повтор не теряет чужую причину.
            fresh = snapshot(tx, task_id)
            reasons = [result["reason"]] + (reason if isinstance(reason, list) else [reason] if reason else [])
            reasons += fresh["reasons"]
            stop_id = store.save_review_stop(tx, task_id, route or fresh["state"], reasons,
                                            {k: fresh[k] for k in ("code_sha", "docs_sha", "spec_sha")})
            if fields and not fresh["opened"]:
                store.update_task(tx, task_id, **fields)
            if fresh["state"] not in ("escalated", "done", "killed"):
                store.update_task(tx, task_id, escalated_from=route or fresh["state"])
                store.set_state(tx, task_id, "escalated", "fsm", expected_state=fresh["state"],
                                detail=f"пересмотр {stop_id}: {', '.join(reasons)}")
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
    if store.review_facts(conn, task_id)[1] is not None:
        refuse(conn, task_id, action)
