"""Предупреждение об остановке auto после исчерпания ожидания зоны."""

from orchestrator import doctor


_STOP_DETAIL = "in_dev: потолок ожидания зоны исчерпан"
_CANCEL_ACTIONS = {"auto старт", "agent run started", "цикл оборван"}


def _eligible(task: dict) -> bool:
    return (task["target"] in (None, "artel")
            and task["state"] == "in_dev" and not task["paused"])


def warnings(tasks: list[dict], steps: list[dict],
             live_lease_task_ids: list[str]) -> list[dict]:
    """Находки по переданным значениям; порядок событий задаётся только id."""
    live = set(live_lease_task_ids)
    histories = {task["id"]: [] for task in tasks
                 if _eligible(task) and task["id"] not in live}
    for step in steps:
        if step["task_id"] in histories:
            histories[step["task_id"]].append(step)

    found = []
    for task_id, history in histories.items():
        history.sort(key=lambda step: step["id"])
        stopped = False
        for step in history:
            action = step["action"] or ""
            if action == "auto остановлен":
                stopped = step["detail"] == _STOP_DETAIL
            elif action in _CANCEL_ACTIONS or action.startswith("state -> "):
                stopped = False
        # Итог auto не является терминалом шага роли, даже если он новее старта.
        if not stopped or doctor._orphaned_start_step(history) is not None:
            continue
        found.append({
            "task_id": task_id,
            "status": "warn",
            "detail": (
                f"{task_id} (in_dev): auto остановлен — потолок ожидания зоны "
                "исчерпан; по журналу и арендам на момент проверки продолжение "
                "не обнаружено. Проверьте занятость зоны и примите решение "
                "о возобновлении."
            ),
        })
    return found


def check_idle_after_zone(conn) -> list[doctor.Check]:
    """Только чтение задач, журнала и heartbeat; без рекона и проверки ОС."""
    tasks = [dict(row) for row in doctor.store.project_tasks(conn, "artel")
             if _eligible(row)]
    steps = []
    live = []
    for task in tasks:
        task_id = task["id"]
        steps.extend(dict(row) for row in doctor.store.task_steps(conn, task_id))
        if doctor.lease.is_live(conn, task_id):
            live.append(task_id)
    return [doctor.Check("idle-after-zone", item["status"], item["detail"])
            for item in warnings(tasks, steps, live)]
