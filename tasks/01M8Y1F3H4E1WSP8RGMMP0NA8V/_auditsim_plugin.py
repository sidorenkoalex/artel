"""Временный плагин аудита: модель проверки manual-критериев в approve
(худший случай — отметок нет). Удаляется после прогона."""
import os


def _nums(conn, task_id, t):
    from orchestrator import fsm_autogate as fa, artifact_source
    from scripts import guard
    rule = fa._plank_rule(task_id)
    if rule.refusal:
        return [], rule.refusal
    branch, _ = artifact_source.resolve(conn, task_id)
    by_rule = None if rule.is_default else rule
    sources, _, err = fa._plank_sources(task_id, branch, conn=conn, t=t,
                                        rule=by_rule)
    _, markers = guard.scan_ac_content(sources, rule=by_rule)
    return sorted(n for n, (k, _) in markers.items() if k == "manual"), err


def _wrap(orig):
    def w(conn, task_id, t, state, sid, **kw):
        from orchestrator import store
        ns, err = _nums(conn, task_id, t)
        if err or ns:
            reason = f"SIM manual={ns} err={err}"
            store.journal(conn, task_id, "operator", "approve отклонён", reason)
            print(f"[{task_id}] approve отклонён: {reason}")
            return None
        return orig(conn, task_id, t, state, sid, **kw)
    return w


def pytest_configure(config):
    if os.environ.get("AUDITSIM") != "1":
        return
    from orchestrator import fsm
    fsm._approve_acceptance = _wrap(fsm._approve_acceptance)
    fsm._approve_merge_gate = _wrap(fsm._approve_merge_gate)
