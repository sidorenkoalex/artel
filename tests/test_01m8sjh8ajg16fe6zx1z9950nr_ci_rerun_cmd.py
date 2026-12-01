"""Команда `ci-rerun` на красном CI переживает временный ответ GitHub в ожидании повтора.

Группа: долгоживущий
Красен до реализации: `ci.trigger_rerun` зовёт `gh run watch` один раз — второго ожидания нет, итог «HTTP 502» команда читает как запущенный повтор, но статус после единственного `watch` в этом сценарии зелёный, поэтому тест краснеет на числе вызовов `watch` (1 вместо 2).

Связка, которую держит файл: «команда `ci-rerun` — настоящий
`ci.trigger_rerun` — журнал задачи в БД песочницы». Путь красного CI без
`run_id`: подменены публичные функции `ci`, которые команда зовёт до
повтора и после него (статус ветки, голова ветки, поиск прогона, имена
упавших заданий), сам `gh` — на уровне `ci.gh`, модуль `time` модуля `ci`
— целиком подделанными часами. Вершину главной ветки команда берёт у
`fsm` закрытой функцией, которую долгоживущий файл подменять не вправе:
поэтому песочница — настоящий git-репозиторий с синхронным bare-origin
(`real_git` + `add_synced_origin`), и вершину команда читает сама; имена
упавших заданий для неё подделка отдаёт по любому sha, кроме головы
ветки. id прогона и голова порождаются модулем `random`; зерно
печатается.

Провалидировано временным стабом реализации (цикл повтора в
`ci.trigger_rerun`, удалён, не закоммичен): тест зелёный.
"""
import random
import subprocess
from unittest import mock

import pytest

from orchestrator import ci, ci_rerun, config, fsm, store

pytestmark = pytest.mark.size("medium")

BRANCH = "task/t001-zadacha"
TASK = "T001"
REASON = "флейк: GitHub ответил HTTP 502 на чтении заданий"


class FakeTime:
    """Подделанные часы `ci.time`: `sleep` двигает `monotonic`."""

    def __init__(self):
        self.now = 5000
        self.sleeps: list = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def test_ac5_ci_rerun_command_survives_transient_watch_answer(real_git):
    """Красный CI, первый `watch` — HTTP 502, второй — код 0: команда дожидается.

    В журнале — запись о красном CI той же головы; статус ветки до
    повтора красный, после — зелёный. Ждётся: `gh run watch` вызван
    дважды, команда читает новый статус и не отказывает «исход
    неизвестен», в журнале ровно одна запись `повтор CI ветки (ci-rerun)`
    с исходом «CI ветки стал зелёным».

    Ловит мутацию: повтор ожидания идёт мимо пути `ci-rerun` (цикл есть
    только при заданном `run_id`) — `watch` вызван один раз.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    head = "".join(rng.choice("0123456789abcdef") for _ in range(40))
    run_id = str(rng.randrange(10 ** 9, 10 ** 11))
    where = f"зерно {seed}"

    real_git.add_synced_origin()
    conn = store.db()
    store.insert_task(conn, TASK, "Задача", "verifying", BRANCH,
                      config.DEFAULT_TARGET, 25.0)
    store.journal(conn, TASK, "orchestrator", fsm.VERIFYING_STATUS_ACTION,
                  f"CI коммита {head[:8]} не зелёный: python=failure")

    status_calls: list = []

    def verifying_status(branch, repo=None):
        status_calls.append(branch)
        if len(status_calls) == 1:
            return ci.VERIFYING_RED, f"CI коммита {head[:8]} не зелёный: python=failure"
        return ci.VERIFYING_GREEN, f"CI коммита {head[:8]} зелёный (2 проверок)"

    def failed_check_names(sha, **kw):
        return ({"python"}, "") if sha == head else ({"guard"}, "")

    watches: list = []

    def fake_gh(*args, timeout=None, repo=None):
        if args[:2] == ("run", "watch"):
            watches.append(args)
            if len(watches) == 1:
                return subprocess.CompletedProcess(
                    list(args), 1, "", "failed to get jobs: HTTP 502: Server Error")
        return subprocess.CompletedProcess(list(args), 0, "", "")

    clock = FakeTime()
    patches = [
        mock.patch.object(ci, "verifying_status", verifying_status),
        mock.patch.object(ci, "head_sha", lambda branch, **kw: (head, "")),
        mock.patch.object(ci, "find_run_id", lambda sha, **kw: (run_id, "")),
        mock.patch.object(ci, "failed_check_names", failed_check_names),
        mock.patch.object(ci, "gh", fake_gh),
        mock.patch.object(ci, "time", clock),
    ]
    for p in patches:
        p.start()
    try:
        try:
            out = real_git.capture(ci_rerun.cmd_ci_rerun, TASK, REASON)
        except SystemExit as exc:
            out = str(exc)
    finally:
        for p in reversed(patches):
            p.stop()

    assert len(watches) == 2, f"{where}: {out}"
    assert all(w[:3] == ("run", "watch", run_id) for w in watches), where
    assert len(status_calls) == 2, f"{where}: {out}"
    assert ci_rerun.CI_RERUN_OUTCOME_UNKNOWN not in out, f"{where}: {out}"
    records = [r for r in store.task_steps(store.db(), TASK)
               if r["action"] == ci_rerun.CI_RERUN_ACTION]
    assert len(records) == 1, where
    assert ci_rerun.CI_RERUN_OUTCOME_GREEN in records[0]["detail"], \
        f"{where}: {records[0]['detail']}"
