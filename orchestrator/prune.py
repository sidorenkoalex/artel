"""Команда `prune`: исполняет retention-политику docs/retention.md для
`.artel/logs/` и `alerts` (tasks/T073/SPEC.md, требование 3) и для
временных каталогов пульта в системном временном каталоге.

Не часть уборки `kill`/`done` (`orchestrator/cleanup.py`) и не реагирует
на переход FSM ни одной задачи — отдельная, явно вызываемая Оператором
операция над всем `.artel/logs/`/`alerts` сразу (инвариант 16,
docs/invariants.md, не ослабляется: уборка ОДНОЙ задачи логи по-прежнему
не трогает — уточнение см. tasks/T073/PLAN.md, «Подход», п.5).

dry-run по умолчанию (`execute=False`): план и факт считаются одним и
тем же расчётом кандидатов — различается только то, исполняется ли
действие (удаление файла / `store.archive_alert`), отчёт печатает
конкретные имена в обоих режимах (AC-7).
"""
import fnmatch
import json
import os
import re
import shutil
import stat
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import (acceptance, config, gitcmd, idgen, liveness, store, suite_lock,
               workspace)


_CLOSE_ACTIONS = ("state -> done", "state -> killed")


def _close_ts(conn, task_id: str) -> str | None:
    """Момент закрытия задачи из журнала (`store.now()`, `%Y-%m-%d
    %H:%M:%SZ` — ширина фиксирована, лексикографическое сравнение строк
    совпадает с хронологическим); `None` — задача ещё не закрыта."""
    for row in reversed(store.task_steps(conn, task_id)):
        if row["action"] in _CLOSE_ACTIONS:
            return row["ts"]
    return None


def _kept_task_ids(conn) -> set:
    """id последних `config.LOG_RETENTION_KEEP_TASKS` ЗАКРЫТЫХ задач по
    дате закрытия из журнала (SPEC T094, требование 5, AC-6) — не по
    числовому номеру: ULID id не несёт сравнимого по величине номера
    (требование 2), а `Tnnn`-задачи участвуют в этом же датовом отборе,
    не в отдельном отборе «последние N по номеру». Ещё не закрытая
    задача (нет записи `state -> done`/`state -> killed`) не участвует в
    датовом ранжировании вовсе — её логи retention не трогает независимо
    от возраста, тем же принципом, что и раньше для «последних N»."""
    closed: list[tuple[str, str]] = []
    open_ids: set = set()
    for row in store.all_tasks(conn):
        ts = _close_ts(conn, row["id"])
        if ts is None:
            open_ids.add(row["id"])
        else:
            closed.append((ts, row["id"]))
    closed.sort(reverse=True)
    kept_closed = {task_id for _, task_id in closed[:config.LOG_RETENTION_KEEP_TASKS]}
    return open_ids | kept_closed


_LOG_SUFFIXES = (".log", ".prompt.txt")

# Каталоги механизмов, которых в коде пульта больше нет, — пути от корня
# пульта (SPEC 01M5KBQGMZ051ENRVS8F42MA4V, требование 3).
ABOLISHED_DIRS = (".artel/notes-work",)


def _log_candidates(conn) -> list:
    """Файлы верхнего уровня `.artel/logs/` — логи `*.log` и промпты
    `*.prompt.txt` (SPEC 01M5KBQGMZ051ENRVS8F42MA4V, требование 1),
    ОДНОВРЕМЕННО старше `config.LOG_RETENTION_DAYS` И вне «последних N»
    (AC-5)."""
    if not config.LOGS.is_dir():
        return []
    kept = _kept_task_ids(conn)
    cutoff = time.time() - config.LOG_RETENTION_DAYS * 86400
    candidates = []
    for path in sorted(config.LOGS.iterdir()):
        if not path.name.endswith(_LOG_SUFFIXES) or not path.is_file():
            continue
        task_id = path.name.split("-", 1)[0]
        if task_id in kept:
            continue
        if path.stat().st_mtime >= cutoff:
            continue
        candidates.append(path)
    return candidates


def _tree_files(root: Path) -> list:
    """Файлы под `root` рекурсивно, без перехода по символическим ссылкам
    и без самих ссылок."""
    files = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            path = Path(dirpath) / name
            if not path.is_symlink():
                files.append(path)
    return files


def _newest_mtime(root: Path, files: list) -> float:
    """Самый свежий mtime среди `files`; каталог без файлов — mtime самого
    каталога (требование 2)."""
    if not files:
        return root.lstat().st_mtime
    return max(path.lstat().st_mtime for path in files)


def _run_pid_alive(run_dir: Path) -> bool:
    """В `<run_dir>/run.json` — pid живого прогона; чтение pid то же, что
    у `doctor.orphans._live_suite_run_in`."""
    try:
        pid = int(json.loads((run_dir / "run.json").read_text(encoding="utf-8"))["pid"])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return pid > 0 and liveness._pid_alive(pid)


def _suite_run_candidates(conn) -> list:
    """Подкаталоги `.artel/logs/suite-run/` с именем формы id задачи, чья
    задача вне `_kept_task_ids`, самый свежий файл старше
    `config.LOG_RETENTION_DAYS`, задача не держит замок и в `run.json` нет
    живого pid (SPEC 01M5KBQGMZ051ENRVS8F42MA4V, требование 2). `lock.json`
    и `pending-journal/` отсекает уже форма имени: в них нет id задачи."""
    root = suite_lock.directory()
    if not root.is_dir():
        return []
    kept = _kept_task_ids(conn)
    cutoff = time.time() - config.LOG_RETENTION_DAYS * 86400
    holder = suite_lock.holder() or {}
    candidates = []
    for path in sorted(root.iterdir()):
        if path.is_symlink() or not path.is_dir():
            continue
        if not idgen.is_task_id_form(path.name) or path.name in kept:
            continue
        if holder.get("task_id") == path.name:
            continue
        if _newest_mtime(path, _tree_files(path)) >= cutoff:
            continue
        if _run_pid_alive(path):
            continue
        candidates.append(path)
    return candidates


def _abolished_candidates() -> list:
    """Каталоги `ABOLISHED_DIRS`, которые есть на диске и не символические
    ссылки (требование 3): по ссылке не переходим, её цель не наша."""
    candidates = []
    for rel in ABOLISHED_DIRS:
        path = config.ROOT / rel
        if path.is_symlink() or not path.is_dir():
            continue
        candidates.append(path)
    return candidates


def _unsaved_work_reason(path: Path) -> str | None:
    """Причина оставить каталог упразднённого механизма; `None` — он корень
    собственного репозитория без несохранённой работы (требование 4).

    Сначала задаются все вопросы git, потом разбираются ответы: сбой
    любого вызова стоит в перечне причин раньше признаков работы, и
    пустой вывод упавшего вызова за чистоту не принимается. Вызовы только
    локальные — сверка с `origin` идёт по его ссылкам `refs/remotes/origin/*`
    без `fetch`."""
    if not (path / ".git").exists():
        return "не собственный репозиторий"
    questions = {
        "toplevel": ("rev-parse", "--show-toplevel"),
        "status": ("status", "--porcelain", "--ignored", "--untracked-files=all"),
        "unpushed": ("rev-list", "-n", "1", "--branches", "--not",
                     "--glob=refs/remotes/origin/*"),
        "stash": ("stash", "list"),
        "head": ("rev-parse", "--symbolic-full-name", "HEAD"),
    }
    answers = {}
    failure = None
    for key, args in questions.items():
        res = gitcmd.in_repo(path, *args)
        if res.returncode == 0:
            answers[key] = res.stdout
        elif failure is None:
            error = (res.stderr or res.stdout or "").strip()
            failure = f"git не ответил: {error or f'код {res.returncode}'}"
        if key == "toplevel" and key in answers:
            # Без своего репозитория `git -C` отвечает о репозитории выше
            # по дереву — остальные вопросы задавались бы уже ему.
            toplevel = answers[key].strip()
            if not toplevel or Path(toplevel).resolve() != path.resolve():
                return "не собственный репозиторий"
    if failure is not None:
        return failure
    entries = [line for line in answers["status"].splitlines() if line]
    if any(not line.startswith(("??", "!!")) for line in entries):
        return "незакоммиченные правки"
    if entries:
        return "неотслеживаемые или игнорируемые файлы"
    if answers["unpushed"].strip():
        return "коммиты вне origin"
    if answers["stash"].strip():
        return "непустой stash"
    if not answers["head"].strip().startswith("refs/heads/"):
        return "отделённый HEAD"
    return None


def _worktree_dir_candidates(conn) -> list:
    """Каталоги `config.WORKTREES` (не символические ссылки), чьё имя — не
    id незакрытой задачи пульта (SPEC 01M5M675F6K2TE7TTJN3AET4PP,
    требование 2); имя закрытой задачи защиты не даёт (ANSWER-2 п.5)."""
    from . import fsm
    root = config.WORKTREES
    if not root.is_dir():
        return []
    open_ids = {row["id"] for row in store.all_tasks(conn)
                if row["state"] not in fsm.TERMINAL_STATES}
    return [path for path in sorted(root.iterdir())
            if not path.is_symlink() and path.is_dir()
            and path.name not in open_ids]


def _worktree_list(repo: Path) -> set | None:
    """Разрешённые пути рабочих копий `repo` по `git worktree list`, разбор
    тот же, что у `workspace.registered_paths`; `None` — перечень не
    получен (там сбой неотличим от пустого перечня, ANSWER-2 п.6)."""
    res = gitcmd.in_repo(repo, "worktree", "list", "--porcelain")
    if res is None or res.returncode != 0:
        return None
    return {Path(line.split(" ", 1)[1]).resolve()
            for line in res.stdout.splitlines() if line.startswith("worktree ")}


def _orphan_worktrees(conn) -> tuple[list, list, bool]:
    """(удаляемые пары (каталог, число файлов), оставленные пары (каталог,
    причина), пропущен ли вид). Перечни рабочих копий главной копии и клона
    артели запрашиваются, только когда есть кандидат по имени и типу; не
    получен любой из них — вид пропущен целиком. Незарегистрированный
    каталог с `.git` оставляется (ANSWER-2 п.4): без `.git` несохранённой
    работы в нём нет."""
    candidates = _worktree_dir_candidates(conn)
    if not candidates:
        return [], [], False
    registered = set()
    for repo in (config.ROOT, workspace.repo(config.DEFAULT_TARGET)):
        paths = _worktree_list(repo)
        if paths is None:
            return [], [], True
        registered |= paths
    remove, left = [], []
    for path in candidates:
        if path.resolve() in registered:
            continue
        if os.path.lexists(path / ".git"):
            left.append((path, "есть .git"))
        else:
            remove.append((path, len(_tree_files(path))))
    return remove, left, False


def _worktree_label(path: Path) -> str:
    return f"каталог .artel/worktrees/{path.name}"


def _canary_diag_candidates() -> list:
    """Файлы `.artel/canary/**` старше `config.LOG_RETENTION_DAYS` (SPEC
    01M1TKP269W9JN3NBJCR5Q6C3B, требование 4/AC-9) — тот же порог
    давности, что и `.artel/logs/` выше, БЕЗ учёта «последних N закрытых
    задач»: канареечный `task_id` в имени пути — id задачи ЭФЕМЕРНОГО
    клона (`canary._ephemeral_clone`), уже уничтоженного к моменту
    `prune` и никогда не попадающего в `store.all_tasks` пульта, поэтому
    датовый отбор `_kept_task_ids` для него бессмыслен."""
    root = config.ROOT / ".artel" / "canary"
    if not root.is_dir():
        return []
    cutoff = time.time() - config.LOG_RETENTION_DAYS * 86400
    return [path for path in sorted(root.rglob("*"))
           if path.is_file() and path.stat().st_mtime < cutoff]


def aged_files(root: Path, cutoff: float, pattern: str = "*") -> list[Path]:
    """Обычные файлы (не символические ссылки) верхнего уровня `root` под
    шаблон `pattern` с mtime строго меньше `cutoff`, по имени; каталога
    `root` нет — пусто (SPEC 01M8WG325FWBP9V8XV1RG0BG15, требование 2).
    Скрытые файлы шаблон `*` не отсекает: `fnmatch`, не `glob`."""
    if not root.is_dir():
        return []
    found = []
    for path in root.iterdir():
        if not fnmatch.fnmatchcase(path.name, pattern):
            continue
        try:
            info = path.lstat()
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode) and info.st_mtime < cutoff:
            found.append(path)
    return sorted(found, key=lambda path: path.name)


def _retention_cutoff() -> float:
    return time.time() - config.LOG_RETENTION_DAYS * 86400


def _canary_log_candidates() -> list:
    """Файлы подкаталога `canary` каталога логов (логи и итоги канарейки)
    старше `config.LOG_RETENTION_DAYS`, без «последних N» — по той же
    причине, что у `_canary_diag_candidates`."""
    return aged_files(config.LOGS / "canary", _retention_cutoff())


def _suite_result_candidates() -> list:
    """Сохранённые итоги полного прогона, включая временные `.*.tmp`."""
    return aged_files(acceptance.suite_results_dir(), _retention_cutoff())


# Имя копии файла записи проектов, как его создаёт `projects.backup_copy`:
# метка `_backup_stamp()` и необязательный суффикс `-<n>` с 1.
_TARGETS_COPY = re.compile(r"targets-(\d{8}T\d{6}Z)(?:-([1-9]\d*))?\.yaml")


def _targets_copies() -> list:
    """Пары (копия, ключ свежести) обычных файлов верхнего уровня
    `config.LOGS` с именем формы `_TARGETS_COPY`; ключ — (метка, число
    суффикса), суффикс сравнивается числом: `…Z-10` свежее `…Z-2`."""
    if not config.LOGS.is_dir():
        return []
    copies = []
    for path in config.LOGS.iterdir():
        match = _TARGETS_COPY.fullmatch(path.name)
        if match is None:
            continue
        try:
            regular = stat.S_ISREG(path.lstat().st_mode)
        except OSError:
            continue
        if regular:
            copies.append((path, (match[1], int(match[2] or 0))))
    return copies


def _targets_candidates() -> tuple[list, list]:
    """(удаляемые копии, пары (копия, права) к сужению до 0600). Самая
    свежая копия хранится всегда, даже старше `config.LOG_RETENTION_DAYS`;
    ссылки и имена другой формы не участвуют ни в чём."""
    copies = _targets_copies()
    if not copies:
        return [], []
    newest = max(copies, key=lambda pair: pair[1])[0]
    forms = {path for path, _key in copies}
    remove = [path for path in aged_files(config.LOGS, _retention_cutoff(),
                                          "targets-*.yaml")
              if path in forms and path != newest]
    narrow = []
    for path, _key in sorted(copies, key=lambda pair: pair[0].name):
        if path in remove:
            continue
        try:
            mode = stat.S_IMODE(path.lstat().st_mode)
        except OSError:
            continue
        if mode & ~0o600:
            narrow.append((path, mode))
    return remove, narrow


# Префиксы временных каталогов пульта, которые остаются сиротами после
# снятия процесса сигналом до `finally` (SPEC 01M8WG325FWBP9V8XV1RG0BG15,
# требование 4); прочие префиксы `prune` не трогает.
TEMP_PREFIXES = ("artel-pycache-", "artel-merge-carpentry-")


def temp_root() -> Path:
    """Системный временный каталог — через ссылку модуля на `tempfile`:
    её подменяет песочница тестов (`tests/sandbox.isolate_prune_temp`)."""
    return Path(tempfile.gettempdir())


def temp_orphans(root: Path, cutoff: float) -> tuple[list, list]:
    """(удаляемые пары (каталог, число файлов), оставленные пары (каталог,
    причина)): каталоги верхнего уровня `root` с префиксом из
    `TEMP_PREFIXES`, не символические ссылки, самый свежий mtime которых
    меньше `cutoff`. Каталог с `.git` (рабочая копия `git worktree add`)
    не удаляется — оставленная пара «есть .git». Каталог, файлы которого
    исчезают во время обхода, пропускается: он ещё жив."""
    if not root.is_dir():
        return [], []
    remove, left = [], []
    for path in sorted(root.iterdir()):
        if not path.name.startswith(TEMP_PREFIXES):
            continue
        if path.is_symlink() or not path.is_dir():
            continue
        try:
            files = _tree_files(path)
            newest = _newest_mtime(path, files)
        except OSError:
            continue
        if newest >= cutoff:
            continue
        if os.path.lexists(path / ".git"):
            left.append((path, "есть .git"))
        else:
            remove.append((path, len(files)))
    return remove, left


def _temp_label(path: Path) -> str:
    return f"временный каталог {path.name}"


def _runner_lines() -> list:
    """Строки объёма подкаталогов `.artel/runners/` — каталог вне политики
    пульта, `prune` его не убирает никогда (требование 5); символическая
    ссылка не обходится и строки не даёт."""
    root = config.ROOT / ".artel" / "runners"
    if root.is_symlink() or not root.is_dir():
        return []
    lines = []
    for path in sorted(root.iterdir()):
        if path.is_symlink() or not path.is_dir():
            continue
        try:
            files = _tree_files(path)
            size = sum(file.lstat().st_size for file in files)
            newest = _newest_mtime(path, files)
        except OSError as exc:
            lines.append(f"каталог .artel/runners/{path.name}: объём не "
                         f"посчитан: {exc}")
            continue
        date = datetime.fromtimestamp(newest, timezone.utc).strftime("%Y-%m-%d")
        lines.append(f"каталог .artel/runners/{path.name}: "
                     f"{size / 2**20:.1f} МиБ, самый свежий файл {date} — вне "
                     "политики пульта, не убирается (срок — решение Оператора)")
    return lines


def _alert_cutoff_ts() -> str:
    when = datetime.now(timezone.utc) - timedelta(days=config.ALERT_ARCHIVE_DAYS)
    return when.strftime("%Y-%m-%d %H:%M:%SZ")


def _alert_candidates(conn) -> list:
    """Alerts старше `config.ALERT_ARCHIVE_DAYS` — кандидаты архивации,
    любой `kind`, вне зависимости от `ack` (AC-6)."""
    return store.alerts_older_than(conn, _alert_cutoff_ts())


def _abolished_rel(path: Path) -> str:
    return path.relative_to(config.ROOT).as_posix()


def _print_report(mode: str, logs: list, alert_rows: list,
                  diag_files: list = (), suite_dirs: list = (),
                  abolished: list = (), abolished_left: list = (),
                  worktrees: list = (), worktrees_left: list = (),
                  worktrees_skipped: bool = False, *,
                  canary_logs: list = (), suite_results: list = (),
                  targets_copies: list = (), targets_narrowed: list = (),
                  temp_dirs: list = (), temp_left: list = (),
                  runner_lines: list = ()) -> None:
    """`suite_dirs`/`abolished`/`worktrees`/`temp_dirs` — пары (каталог,
    число файлов), `abolished_left`/`worktrees_left`/`temp_left` — пары
    (каталог, причина «оставлено»), `worktrees_skipped` — перечень рабочих
    копий не получен, `targets_narrowed` — пары (копия, прежние права).
    Строки `temp_left` и `runner_lines` признак «нечего убирать» не
    отменяют и печатаются после него (SPEC 01M8WG325FWBP9V8XV1RG0BG15,
    требования 5, 6)."""
    log_verb = "удалён" if mode == "исполнено" else "будет удалён"
    diag_verb = "убрана" if mode == "исполнено" else "будет убрана"
    alert_verb = "заархивирован" if mode == "исполнено" else "будет заархивирован"
    narrow_verb = "сужены" if mode == "исполнено" else "будут сужены"
    print(f"prune ({mode}):")
    if not (logs or alert_rows or diag_files or suite_dirs or abolished
            or abolished_left or worktrees or worktrees_left
            or worktrees_skipped or canary_logs or suite_results
            or targets_copies or targets_narrowed or temp_dirs):
        print("  нечего убирать")
    for path in logs:
        print(f"  лог {path.name} {log_verb}")
    for path, count in suite_dirs:
        print(f"  каталог suite-run {path.name} ({count} файлов) {log_verb}")
    for path, count in abolished:
        print(f"  каталог упразднённого механизма {_abolished_rel(path)} "
              f"({count} файлов) {log_verb}")
    for path, reason in abolished_left:
        print(f"  каталог упразднённого механизма {_abolished_rel(path)} "
              f"оставлено: {reason}")
    if worktrees_skipped:
        print("  каталоги .artel/worktrees: пропущено — git worktree list "
              "не ответил")
    for path, count in worktrees:
        print(f"  {_worktree_label(path)} ({count} файлов) {log_verb}")
    for path, reason in worktrees_left:
        print(f"  {_worktree_label(path)}: оставлен — {reason}")
    for path in diag_files:
        rel = path.relative_to(config.ROOT / ".artel" / "canary")
        print(f"  диагностика канарейки {rel} {diag_verb}")
    for path in canary_logs:
        print(f"  лог канарейки {path.name} {log_verb}")
    for path in suite_results:
        print(f"  итог полного прогона {path.name} {log_verb}")
    for path in targets_copies:
        print(f"  файл копии targets {path.name} {log_verb}")
    for path, was in targets_narrowed:
        print(f"  права копии targets {path.name}: {was:04o} → 0600 {narrow_verb}")
    for path, count in temp_dirs:
        print(f"  {_temp_label(path)} ({count} файлов) {log_verb}")
    for row in alert_rows:
        print(f"  alert «{row['message']}» {alert_verb}")
    # Ни удалять, ни менять здесь нечего — строки идут и после «нечего убирать».
    for path, reason in temp_left:
        print(f"  {_temp_label(path)}: оставлен — {reason}")
    for line in runner_lines:
        print(f"  {line}")


def _remove_dirs(dirs: list, label) -> list:
    """Удаляет каталоги целиком (`shutil.rmtree` по ссылкам не ходит);
    сбой одного печатается строкой «не удалён» и не останавливает
    остальные. Возвращает удалённые пары (каталог, число файлов)."""
    removed = []
    for path, count in dirs:
        try:
            shutil.rmtree(path)
        except OSError as exc:
            print(f"  {label(path)} не удалён: {exc}")
            continue
        removed.append((path, count))
    return removed


def _remove_files(files: list, label: str) -> list:
    """Удаляет файлы; сбой одного печатается строкой «не удалён» и не
    останавливает остальные. Возвращает удалённые."""
    removed = []
    for path in files:
        try:
            path.unlink()
        except OSError as exc:
            print(f"  {label} {path.name} не удалён: {exc}")
            continue
        removed.append(path)
    return removed


def cmd_prune(execute: bool = False) -> None:
    """dry-run по умолчанию (AC-4): без `execute=True` ничего не удаляет
    и не архивирует, только печатает план. С `execute=True` (AC-5, AC-6)
    исполняет retention-политику `docs/retention.md` и печатает отчёт
    о фактически убранном (AC-7); AC-9 (01M1TKP269W9JN3NBJCR5Q6C3B) —
    та же политика давности для диагностики канарейки `.artel/canary/`;
    SPEC 01M5KBQGMZ051ENRVS8F42MA4V — промпты, каталоги `suite-run` и
    каталоги упразднённых механизмов; SPEC 01M5M675F6K2TE7TTJN3AET4PP —
    бесхозные каталоги `.artel/worktrees`; SPEC 01M8WG325FWBP9V8XV1RG0BG15 —
    логи канарейки, итоги полного прогона, копии `targets-*.yaml`,
    временные каталоги-сироты и строки объёма `.artel/runners`."""
    conn = store.db()
    logs = _log_candidates(conn)
    suite_dirs = [(path, len(_tree_files(path)))
                  for path in _suite_run_candidates(conn)]
    abolished, abolished_left = [], []
    for path in _abolished_candidates():
        reason = _unsaved_work_reason(path)
        if reason is None:
            # Считается после вопросов git: они вправе обновить файлы `.git`.
            abolished.append((path, len(_tree_files(path))))
        else:
            abolished_left.append((path, reason))
    worktrees, worktrees_left, worktrees_skipped = _orphan_worktrees(conn)
    diag_files = _canary_diag_candidates()
    alert_rows = _alert_candidates(conn)
    canary_logs = _canary_log_candidates()
    suite_results = _suite_result_candidates()
    targets_copies, targets_narrowed = _targets_candidates()
    temp_dirs, temp_left = temp_orphans(
        temp_root(), time.time() - config.PRUNE_TEMP_MIN_AGE_SEC)
    runner_lines = _runner_lines()

    if not execute:
        _print_report("план", logs, alert_rows, diag_files, suite_dirs,
                      abolished, abolished_left, worktrees, worktrees_left,
                      worktrees_skipped, canary_logs=canary_logs,
                      suite_results=suite_results,
                      targets_copies=targets_copies,
                      targets_narrowed=targets_narrowed, temp_dirs=temp_dirs,
                      temp_left=temp_left, runner_lines=runner_lines)
        return

    removed: list[Path] = []
    for path in logs:
        try:
            path.unlink()
        except OSError as exc:
            print(f"  лог {path.name} не удалён: {exc}")
            continue
        removed.append(path)

    removed_suite = _remove_dirs(
        suite_dirs, lambda path: f"каталог suite-run {path.name}")
    removed_abolished = _remove_dirs(
        abolished,
        lambda path: f"каталог упразднённого механизма {_abolished_rel(path)}")
    removed_worktrees = _remove_dirs(worktrees, _worktree_label)

    removed_diag: list[Path] = []
    for path in diag_files:
        try:
            path.unlink()
        except OSError as exc:
            print(f"  диагностика канарейки {path} не убрана: {exc}")
            continue
        removed_diag.append(path)

    removed_canary = _remove_files(canary_logs, "лог канарейки")
    removed_results = _remove_files(suite_results, "итог полного прогона")
    removed_targets = _remove_files(targets_copies, "файл копии targets")
    narrowed = []
    for path, was in targets_narrowed:
        try:
            path.chmod(0o600)
        except OSError as exc:
            print(f"  права копии targets {path.name} не сужены: {exc}")
            continue
        narrowed.append((path, was))
    removed_temp = _remove_dirs(temp_dirs, _temp_label)

    archived = []
    for row in alert_rows:
        store.archive_alert(conn, row["id"])
        archived.append(row)

    _print_report("исполнено", removed, archived, removed_diag, removed_suite,
                  removed_abolished, abolished_left, removed_worktrees,
                  worktrees_left, worktrees_skipped,
                  canary_logs=removed_canary, suite_results=removed_results,
                  targets_copies=removed_targets, targets_narrowed=narrowed,
                  temp_dirs=removed_temp, temp_left=temp_left,
                  runner_lines=runner_lines)
