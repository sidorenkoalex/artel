"""Одинаковые входы сравнительного опыта на базе и коде задачи."""
import contextlib
import io
import json
import os
from pathlib import Path

from orchestrator import budget, config, fsm, pause, store
from orchestrator.advance_gates import spec_audit
from tests.test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow import QUESTIONS_TEXT
from _a2 import prepare, stand


def matrix():
    results = {}
    for schema in (1, 2, 4):
        with stand() as s:
            task, text = prepare(s, "analyst_submit")
            text = text.replace("schema_version: 5", f"schema_version: {schema}")
            if schema == 1:
                text = text.replace("zones: app/core.py\n", "")
            s.commit_docs(task, {"SPEC.md": text}, "старая схема")
            s.advance(task)
            results[f"schema_{schema}"] = s.state(task)
    with stand() as s:
        task, text = prepare(s, "operator_submit")
        s.advance(task)
        results["no_tz"] = s.state(task)
    with stand() as s:
        task, text = prepare(s, "analyst_submit")
        store.update_task(store.db(), task, is_canary=1)
        s.advance(task)
        results["canary"] = s.state(task)
    with stand() as s:
        task, text = prepare(s, "analyst_submit")
        # Внешний проект использует локальный дублёр репозитория, без сети.
        external = config.PROJECTS / "demo"
        external.mkdir()
        os.symlink(s.clone, external / "repo", target_is_directory=True)
        with config.TARGETS.open("a", encoding="utf-8") as stream:
            stream.write(f"\n  demo:\n    forge: github\n    url: {s.origin}\n"
                         f"    base: {config.MAIN_BRANCH}\n    token_slot: demo-token\n"
                         "    no_paths: [private/]\n    project_skills: []\n"
                         "    merge_gate: operator\n")
        store.update_task(store.db(), task, target="demo")
        store.record_fixation(store.db(), task)
        s.advance(task)
        results["external"] = s.state(task)
    with stand() as s:
        task, text = prepare(s, "analyst_submit")
        s.commit_docs(task, {"QUESTIONS.md": QUESTIONS_TEXT.format(task=task, marker="выбор")},
                      "батч вопросов")
        s.advance(task)
        results["questions_unanswered"] = s.state(task)
        s.add_answer(task, 1, "Выбран первый вариант.")
        s.run_cmd(fsm.cmd_approve, task)
        store.journal(store.db(), task, "analyst", "agent run finished", "rc=0")
        s.advance(task)
        results["questions_answered"] = s.state(task)
    with stand() as s:
        task, text = prepare(s, "spec_approve")
        text += ("\n## Оценка объёма и деление\nДве независимые части.\n"
                 "\n## Деление\n\n### Первая часть\n\nЗоны: app/core.py\n"
                 "Порядок: первая, без зависимостей\nРамка: $10\n\n"
                 "Добавить первый вывод.\n\n### Вторая часть\n\nЗоны: app/core.py\n"
                 "Порядок: после части 1\nРамка: $10\n\nДобавить второй вывод.\n")
        s.commit_docs(task, {"SPEC.md": text}, "корректное деление")
        s.run_cmd(fsm.cmd_approve, task)
        children = [r for r in store.all_tasks(store.db()) if r["parent_task_id"] == task]
        results["division"] = [s.state(task), len(children), sorted(r["state"] for r in children)]
    for continuation in ("resume", "budget"):
        with stand() as s:
            task, text = prepare(s, "analyst_submit")
            s.advance(task)
            before = len([r for r in s.steps(task) if r["action"] == spec_audit.ENTRY_ACTION])
            entry = spec_audit.entry(store.db(), task)
            if continuation == "resume":
                s.run_cmd(pause.cmd_pause, task)
                s.run_cmd(pause.cmd_resume, task)
            else:
                old = s.row(task)["budget_usd"]
                store.update_task(store.db(), task, state="escalated", escalated_from="spec_audit", spent_usd=old)
                s.run_cmd(budget.cmd_budget, task, str(old + 10))
            after = len([r for r in s.steps(task) if r["action"] == spec_audit.ENTRY_ACTION])
            results[continuation] = [s.state(task), after - before,
                                     spec_audit.entry(store.db(), task) == entry]
            s.commit_docs(task, {"SPEC.md": text + "\nИзменение после паузы.\n"}, "текст изменился за визит")
            refusal = spec_audit.freshness_refusal(store.db(), task, s.ref(task))
            results[continuation + "_freshness"] = refusal is not None
    return results


if __name__ == "__main__":
    with contextlib.redirect_stdout(io.StringIO()):
        result = matrix()
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
