"""Отсутствие подтверждённого продолжения после потолка ожидания зоны.

Правило ограничено журналом и арендой; оно не определяет живость процесса
или возможность запуска. Коллаборанты обвязки доступны через фасад doctor.
"""
import re

from orchestrator import doctor


_ZONE_STOP = "in_dev: потолок ожидания зоны исчерпан"
_TERMINAL_ACTIONS = {
    "agent run finished", "agent run FAILED", "agent run TIMEOUT",
    "agent run SKIPPED",
}
_START_ADDRESS = re.compile(r"\bшаг id=(\d+)(?=\s|$)")


def _idle_episode(steps: list[dict]) -> bool:
    stopped = False
    pending = {}
    for step in sorted(steps, key=lambda item: int(item["id"])):
        step_id = int(step["id"])
        action = step["action"] or ""
        actor = step["actor"]
        if action == "auto остановлен":
            stopped = step["detail"] == _ZONE_STOP
        elif (action in {"auto старт", "цикл оборван"}
              or action.startswith("state -> ")):
            stopped = False
        elif action == "agent run started":
            stopped = False
            pending[step_id] = actor
        elif action in _TERMINAL_ACTIONS:
            # Без адреса завершаем последний старт роли, сохраняя остальные.
            start_id = next((start_id for start_id in reversed(pending)
                             if pending[start_id] == actor and start_id < step_id),
                            None)
            if start_id is not None:
                pending.pop(start_id)
        elif (actor == "doctor"
              and action.startswith("шаг оборван смертью сессии ")):
            address = _START_ADDRESS.search(step["detail"] or "")
            if address is not None:
                start_id = int(address.group(1))
                if start_id < step_id:
                    pending.pop(start_id, None)
    return stopped and not pending


def warnings(tasks: list[dict], steps: list[dict],
             live_lease_task_ids: list[str]) -> list[dict]:
    """По одной находке на подходящую задачу, без изменения входов.

    Порядок событий задаёт числовой id, даже при одинаковых ts.
    Завершения после остановки могут закрыть более ранний старт;
    новый старт после неё отменяет сам эпизод.
    """
    live = set(live_lease_task_ids)
    histories = {
        task["id"]: [] for task in tasks
        if task["target"] in (None, "artel") and task["state"] == "in_dev"
        and not task["paused"] and task["id"] not in live
    }
    for step in steps:
        if step["task_id"] in histories:
            histories[step["task_id"]].append(step)

    result = []
    for task_id, history in histories.items():
        if _idle_episode(history):
            result.append({
                "task_id": task_id,
                "status": "warn",
                "detail": (
                    f"{task_id} (in_dev): auto остановлен — потолок ожидания "
                    "зоны исчерпан. По журналу и арендам на момент проверки "
                    "продолжение не подтверждено. Проверьте занятость зоны "
                    "и примите решение о возобновлении."
                ),
            })
    return result


def check_idle_after_zone(conn) -> list[doctor.Check]:
    """Читает наблюдаемые данные без восстановления и решений о запуске."""
    if conn is None:
        return []
    candidates = [dict(row) for row in doctor.store.all_tasks(conn)
                  if row["target"] in (None, "artel")
                  and row["state"] == "in_dev" and not row["paused"]]
    if not candidates:
        return []
    tasks = [task for task in candidates
             if not doctor.lease.is_live(conn, task["id"])]
    steps = [dict(row) for task in tasks
             for row in doctor.store.task_steps(conn, task["id"])]
    return [doctor.Check("idle-after-zone", item["status"], item["detail"])
            for item in warnings(tasks, steps, [])]
