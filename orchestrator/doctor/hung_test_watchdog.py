"""Пакет orchestrator/doctor -- сторож зависших прогонов тестов и ожидания зон.

Коллаборанты читаются лениво через фасад doctor (см. докстринг
orchestrator/doctor/__init__.py) -- не импортируются напрямую.
"""
from pathlib import Path
import os
import re
import socket
import sys

from orchestrator import doctor


# --- сторож зависших прогонов тестов --------------------------------------
# (SPEC 01M1PNBSHR2PMFECMP7C204MF1, требование 3, AC-8..AC-12/AC-15)

# `python -m unittest`/`pytest` в командной строке процесса (AC-8) — та
# же пара инструментов, что оставила шесть висящих прогонов инцидента
# 04.09 (SPEC «Контекст»).
_HUNG_TEST_CMD_RE = re.compile(r"\bpytest\b|-m\s+unittest\b")
# `ps -o etime=`: `[[дни-]часы:]минуты:секунды` (macOS/BSD и Linux —
# общий формат).
_ETIME_RE = re.compile(r"^(?:(\d+)-)?(?:(\d+):)?(\d+):(\d+)$")


def _etime_to_seconds(etime: str) -> float | None:
    match = doctor._ETIME_RE.match(etime.strip())
    if match is None:
        return None
    days, hours, minutes, seconds = match.groups()
    total = int(minutes) * 60 + int(seconds)
    if hours:
        total += int(hours) * 3600
    if days:
        total += int(days) * 86400
    return float(total)


def _running_processes() -> list[tuple[int, float, str]]:
    """(pid, возраст в секундах, командная строка) всех процессов машины;
    пустой список — `ps` не ответил (тихая деградация, тот же приём, что
    и у остальных OS-примитивов доктора). `-ww` — без обрезки длинной
    командной строки (BSD `ps`, macOS)."""
    try:
        res = doctor.subprocess.run(["ps", "-axww", "-o", "pid=,etime=,command="],
                             capture_output=True, text=True, timeout=10)
    except (OSError, doctor.subprocess.TimeoutExpired):
        return []
    if res.returncode != 0:
        return []
    rows = []
    for line in res.stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        pid_s, etime_s, command = parts
        try:
            pid = int(pid_s)
        except ValueError:
            continue
        age = doctor._etime_to_seconds(etime_s)
        if age is None:
            continue
        rows.append((pid, age, command))
    return rows


def process_cwd(pid: int, executable: str = "lsof") -> str | None:
    """cwd процесса `pid` (`ps` его не несёт вовсе): на Linux — ссылка
    `/proc/<pid>/cwd` (в образе может не быть `lsof`), иначе или при
    недоступной ссылке — `lsof`; `None`, если `lsof` не ответил или процесс
    уже исчез (SPEC 01M70RYVVZ5JPZ9NJ326MZ2KZH, требование 4)."""
    if sys.platform.startswith("linux"):
        try:
            return os.readlink(f"/proc/{pid}/cwd")
        except OSError:
            pass
    try:
        res = doctor.subprocess.run([executable, "-a", "-p", str(pid), "-d", "cwd", "-Fn"],
                             capture_output=True, text=True, timeout=10)
    except (OSError, doctor.subprocess.TimeoutExpired):
        return None
    if res.returncode != 0:
        return None
    for line in res.stdout.splitlines():
        if line.startswith("n"):
            return line[1:]
    return None


# Закрытое имя реэкспортирует фасад doctor, его же подменяют тесты.
_process_cwd = process_cwd


def _hung_test_run_task_id(cwd: str) -> str | None:
    """id задачи по cwd процесса — сегмент `<id>` в `.artel/projects/
    <имя>/worktrees/<id>/…` (ADR-0021 п.1, тот же критерий легитимности,
    что и `_is_legit_task_worktree`) либо, для прогона, начатого до этапа
    2, первый сегмент относительно `config.WORKTREES`; `.resolve()` на
    обеих сторонах — cwd, отданный `lsof`, разрешает симлинки ОС (`/var` ->
    `/private/var` на macOS), путь из песочницы теста иначе не совпал бы с
    ним побайтово."""
    try:
        resolved = Path(cwd).resolve()
    except OSError:
        return None
    try:
        rel = resolved.relative_to(doctor.config.PROJECTS.resolve())
    except ValueError:
        rel = None
    if rel is not None:
        parts = rel.parts
        return parts[2] if len(parts) >= 3 and parts[1] == "worktrees" else None
    try:
        rel = resolved.relative_to(doctor.config.WORKTREES.resolve())
    except ValueError:
        return None
    return rel.parts[0] if rel.parts else None


def _hung_test_run_task_lease_alive(conn, task_id: str) -> bool:
    """AC-9: «нет живого lease» — тот же критерий «мёртв», что и
    `check_leases`'s кандидаты (свой host и pid не адресуем); лизы нет
    вовсе, чужой host или pid жив — консервативно считается живым (не
    трогать чужое, если есть хоть малейшее сомнение)."""
    row = doctor.store.lease_row(conn, task_id)
    if row is None:
        return False
    if row["hostname"] != socket.gethostname():
        return True
    return doctor.liveness._pid_alive(row["pid"])


def _component_commands() -> list[list[str]]:
    """`command` записей `targets.yaml` — компонентов и `test_profile` (SPEC
    01M590GJAF0EDV4NBC4C99MFVH, требование 16): ими сторож узнаёт прогоны
    не на pytest. Файл не прочитан — пусто, сторож остаётся при
    `pytest`/`unittest`."""
    try:
        entries = doctor.targets.load()
    except doctor.targets.TargetsError:
        return []
    commands = []
    for entry in entries.values():
        records = list((entry.get(doctor.targets.COMPONENTS_FIELD) or {}).values())
        if entry.get(doctor.targets.PROFILE_FIELD) is not None:
            records.append(entry[doctor.targets.PROFILE_FIELD])
        for fields in records:
            command = [str(part) for part in fields.get("command") or ()]
            if command:
                commands.append(command)
    return commands


def _runs_component_command(command: str, commands: list[list[str]]) -> bool:
    """Командная строка процесса несёт `command` записи подряд идущими
    словами — тот же argv, что пульт запускает (интерпретатор перед ним,
    флаги пульта после допустимы)."""
    words = command.split()
    for wanted in commands:
        size = len(wanted)
        if any(words[i:i + size] == wanted
               for i in range(len(words) - size + 1)):
            return True
    return False


def _find_hung_test_runs(conn) -> list[dict]:
    """Кандидаты сторожа (AC-8/AC-9): `python -m unittest`/`pytest` или
    команда компонента проекта (`_component_commands`) с cwd внутри
    `.artel/worktrees/<id>`, старше `config.HUNG_TEST_RUN_AGE_SEC`, чья
    задача не держит живой lease."""
    found = []
    commands = None
    for pid, age, command in doctor._running_processes():
        if age < doctor.config.HUNG_TEST_RUN_AGE_SEC:
            continue
        if not doctor._HUNG_TEST_CMD_RE.search(command):
            if commands is None:
                commands = _component_commands()
            if not _runs_component_command(command, commands):
                continue
        cwd = doctor._process_cwd(pid)
        if cwd is None:
            continue
        temporary = doctor._canary_temp_directory(cwd)
        if temporary is not None:
            has_canary = (temporary / doctor.liveness.CANARY_OWNER_MARKER).is_file()
            live = (doctor.liveness.owner_alive(temporary) if has_canary
                    else doctor._temp_owner_alive(temporary, cleanup=False))
            if not live:
                found.append({"pid": pid, "age": age, "cwd": cwd,
                              "task_id": temporary.name})
            continue
        task_id = doctor._hung_test_run_task_id(cwd)
        if task_id is None:
            continue
        if doctor._hung_test_run_task_lease_alive(conn, task_id):
            continue
        found.append({"pid": pid, "age": age, "cwd": cwd, "task_id": task_id})
    return found


_HUNG_TEST_ALERT_RE = re.compile(
    r"^зависший прогон тестов: pid (\d+), worktree .+, возраст \d+ сек$")


def _hung_test_run_alert_live(message: str) -> bool:
    match = doctor._HUNG_TEST_ALERT_RE.match(message)
    if match is None:
        return True
    return doctor.liveness._pid_alive(int(match.group(1)))


def check_hung_test_runs(conn) -> list[doctor.Check]:
    """AC-8..AC-10: только поиск и алерт — снятие живёт отдельно, под
    `doctor --fix` (`_fix_hung_test_runs`, AC-11/AC-12): тот же водораздел
    «наблюдение/действие», что `check_leases`/`_fix_dead_lease_groups`
    уже применяют к мёртвому lease (ANSWER-1, вариант B)."""
    candidates = doctor._find_hung_test_runs(conn)
    if not candidates:
        results = [doctor.Check("hung-test-runs", "ok",
                         "зависших прогонов тестов не найдено")]
    else:
        results = []
        for c in candidates:
            message = (f"зависший прогон тестов: pid {c['pid']}, worktree "
                      f"{c['cwd']}, возраст {int(c['age'])} сек")
            target = (None if c["task_id"].startswith(
                ("artel-canary-", "artel-suite-base-"))
                else doctor.store.task_target(conn, c["task_id"]))
            doctor.alerts.raise_alert(conn, target,
                               "incident", "doctor.hung_test_runs", message)
            results.append(doctor.Check("hung-test-runs", "fail", message))
    doctor._auto_ack_gone(conn, "doctor.hung_test_runs", doctor._hung_test_run_alert_live)
    return results


def _fix_hung_test_runs(conn) -> None:
    """`doctor --fix` (AC-11): снимает найденные `check_hung_test_runs`
    прогоны ГРУППОЙ (лидер + реальные потомки — аналог pytest-xdist
    воркера) и пишет перечень снятых pid в алерт (не только в журнал
    задачи — «в журнал алертов», AC-11). Обычный прогон (без `--fix`,
    AC-12) сюда не заходит вовсе."""
    candidates = doctor._find_hung_test_runs(conn)
    if not candidates:
        return
    fixed = []
    for c in candidates:
        try:
            pgid = os.getpgid(c["pid"])
        except ProcessLookupError:
            continue
        count = doctor.liveness.terminate_process_group(pgid)
        fixed.append(f"{c['task_id']}: pid {c['pid']} "
                    f"({count} процесс(ов) группы)")
    if not fixed:
        return
    doctor.alerts.raise_alert(conn, None, "incident", "doctor.hung_test_runs.fix",
                       f"зависшие прогоны тестов сняты (doctor --fix): "
                       f"{'; '.join(fixed)}")
    print(f"  зависшие прогоны тестов сняты: {'; '.join(fixed)}")


def _fix_dead_lease_groups(conn) -> None:
    """`doctor --fix` (SPEC 01M1PNBSHR2PMFECMP7C204MF1, AC-6, ANSWER-1
    вариант B): остаточная группа процессов МЁРТВОГО lease — снимается
    ТОЛЬКО здесь, под флагом; `check_leases` остаётся наблюдательным
    (несёт только алерт, как и раньше, не предмет этой задачи)."""
    host = socket.gethostname()
    for row in doctor.store.all_leases(conn):
        if row["hostname"] != host or doctor.liveness._pid_alive(row["pid"]):
            continue
        if not row["pgid"]:
            continue
        count = doctor.liveness.terminate_process_group(row["pgid"])
        doctor.store.journal(conn, row["task_id"], "doctor",
                      "doctor --fix: группа процессов мёртвого lease снята",
                      doctor.liveness.group_kill_detail(row["pgid"], count))
        print(f"  [FIX] {row['task_id']}: "
              f"{doctor.liveness.group_kill_detail(row['pgid'], count)}")
def check_zone_waits(conn) -> list[doctor.Check]:
    """SPEC 01M1P9QAG65GVF69YJEV0V18D9, требование 4: задача, чей первый
    шаг developer заблокирован занятостью зоны, — видимая проверка
    doctor, по образцу `check_leases`/`check_orphans`, не только строка в
    журнале САМОЙ заблокированной задачи. Вычисление занятости берётся у
    `zone_lock.blocking_conflict` целиком — та же проверка, что не
    пускает `run`/`auto` дальше, не отдельная копия.

    Не incident-алерт (в отличие от `check_leases`): занятость зоны —
    штатное ожидание, не операционный сбой, снимается сама после мержа/
    kill занявшей задачи (AC-6) или явной командой Оператора (AC-7).

    Позиция в очереди (`zone_lock.queue_position`, R1-F3, REVIEW.md
    итерация 1) — в детали, только когда конкурентов по ЭТОЙ зоне больше
    одного.

    Ожидание и очередь — `zone_lock.queue_wait`, то же решение, что у
    `claim` и строки `status` (SPEC 01M4JC5B3TYFCVY51RKZ1AM1VF,
    требование 5), с пометкой «не держит очередь» после позиции.

    Взаимная блокировка (SPEC 01M5JPEHY8HY70R5T5AQ0EDSH1, требование 3):
    задача, названная конфликтом, сама зависит от ждущей по `merge_after`
    (прямо или транзитивно) — держатель не смержится раньше ждущей, а та
    не стартует, пока зона занята. Сама не снимается; деталь называет выходы
    Оператора. Мандат «Зависимости мержа» `answer` принимает не в любом
    состоянии держателя — в остальных выход печатается отложенным.
    """
    blocked = []
    for row in doctor.store.all_tasks(conn):
        if row["state"] != "in_dev":
            continue
        wait = doctor.zone_lock.queue_wait(conn, row["id"], row)
        if wait is None:
            continue
        parts = [wait.reason] if wait.reason else []
        if wait.total > 1:
            parts.append(f"очередь {wait.position}/{wait.total}")
            if not wait.holds:
                parts.append("не держит очередь")
        conflict = doctor.zone_lock.blocking_conflict(conn, row["id"], row)
        if conflict is not None:
            _path, holder, holder_state = conflict
            holder_row = doctor.store.get_task(conn, holder)
            if row["id"] in doctor.zone_lock._ancestors(conn, holder_row):
                answer = (f"answer {holder} <файл> со строкой "
                          f"«Зависимости мержа: …»")
                if holder_state not in ("escalated", "in_dev", "review",
                                        "merge_gate"):
                    answer = f"после перехода держателя в merge_gate: {answer}"
                parts.append(f"взаимная блокировка с {holder} по merge_after; "
                             f"выходы: {answer}; zone-release {row['id']} "
                             f'--reason "<основание>"')
        blocked.append(doctor.Check(
            "zone-waits", "warn",
            f"{row['id']} ждёт зоны {wait.path} — {', '.join(parts)}"))
    if not blocked:
        return [doctor.Check("zone-waits", "ok", "нет задач, ожидающих зоны")]
    return blocked
