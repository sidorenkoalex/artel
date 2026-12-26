"""Запуск агента шага: промпт роли, окружение, попытки, исход, стоимость.

Классификация ошибок попытки — `orchestrator/failure_classification.py`;
WIP-чекпоинты рабочего дерева — `orchestrator/checkpoint.py`; сборка
миссии/брифа/ревью-пакета роли — `orchestrator/role_prompt.py` (T091,
декомпозиция диспетчеров fsm/runner). Здесь остаются запуск процесса
агента, окружение/cwd/argv шага и сам цикл попыток `cmd_run`.
"""
import contextlib
import hashlib
import json
import os
import resource
import shutil
import signal
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from . import (agent_log, alerts, brief, budget, checkpoint, config,
              failure_classification, fixation, gitcmd, keychain, lease,
              liveness, merge_after, models, parallel_limit, pause,
              project_profile,
              providers, repo_context, review, role_git, role_prompt, roles, spend,
              stack, store,
              targets, workspace, zone_lock)
from scripts import guard

# Идентичность коммитера, которую роль обязана унести с собой в свой HOME.
# git читает эти переменные ПОВЕРХ конфига, поэтому перенос ровно двух пар
# возвращает шагу авторство, не втаскивая в него остальной user-слой
# Оператора: ни его алиасов, ни его хуков, ни его includeIf.
GIT_IDENTITY = (
    ("user.name", ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME")),
    ("user.email", ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL")),
)


# Стоп-кран волны, часть 2 (01M1THKRK8HPXA7Y2SRB0RFTN2, требования 1, 5):
# текст action записи журнала, которым `auto._run_wave_breaker_refusal`
# узнаёт, что ИМЕННО этот вызов `_cmd_run` отказал по открытому алерту
# стоп-крана — не по одновременному отказу бюджета/лимита/паузы/занятости
# зоны (тот же приём отсечки, что уже несёт `pause.REFUSAL_ACTION`).
WAVE_BREAKER_REFUSAL_ACTION = "run отклонён: стоп-кран волны"

# Отказы первого шага роли (SPEC 01M5TBCY7WTN121S136XP2C6SR, требования 7,
# 15-16) — тем же приёмом: по действию журнала ИМЕННО этого вызова `auto`
# узнаёт причину и даёт свою подсказку (требование 18).
ENVELOPE_REFUSAL_ACTION = "run отклонён: исчерпан конверт эпика"
START_AFTER_REFUSAL_ACTION = "run отклонён: ждёт start_after"

# Действие журнала предупреждения предполёта — литерал СЕГОДНЯШНЕГО журнала
# (текст эта задача не меняет, SPEC 01M3HP7WAXKFK3GYZ3T6HX08M0 требование
# 7): имя нужно, потому что с дедупликацией действие записи стало ещё и
# ключом сверки (`budget.journal_warning_once`).
PREFLIGHT_WARNING_ACTION = "pre-flight WARNING"


def wave_breaker_alerts_open(conn) -> list:
    """Открытые алерты `kind=incident` стоп-крана волны — по источнику
    `alerts.WAVE_BREAKER_SOURCE`, не по проекту алерта (SPEC
    01M484RNV3QBDY3B0M16J916ZP, строка 9) —
    заводит часть 1 (`alerts.check_wave_breaker_failure`/
    `check_wave_breaker_timeout`), читает часть 2 (это SPEC): отказ
    старта шага здесь (требование 1), первая строка вывода `doctor`
    (требование 3) и пометка `status` (требование 4) — один и тот же
    критерий «алерт открыт» в трёх разных командах, поэтому общая
    функция вместо трёх копий фильтра."""
    return [row for row in alerts.open_alerts(conn, "incident")
           if row["source"] == alerts.WAVE_BREAKER_SOURCE]


def _attempts_word(n: int) -> str:
    """Русское числительное «попытка» в форме, согласованной с {n} (ревью
    T082 итерации 1, замечание minor): класс 2 (session limit) обрывает
    цикл на attempt=1 (требование 4), и «за 1 попытки» — не по-русски."""
    if 11 <= n % 100 <= 14:
        return "попыток"
    last = n % 10
    if last == 1:
        return "попытку"
    if 2 <= last <= 4:
        return "попытки"
    return "попыток"


def spawn_agent(cmd: list[str], *, nproc_limit: int | None = None,
                **kwargs) -> subprocess.Popen:
    """cli-вызов агента шага — тонкая обёртка над `subprocess.Popen`.

    По образцу `gitcmd.git`/`keychain.token`: отдельная точка мокинга в
    тестах вместо прямой подмены `subprocess.Popen` (модуль общий на
    процесс — подмена ловила бы и системные вызовы вне запуска агента,
    SPEC T037, требование 2).

    Новая сессия (SPEC 01M1PNBSHR2PMFECMP7C204MF1, AC-1): агентный
    процесс становится лидером собственной группы (`pgid == pid`), а не
    наследует pgid пульта — таймаут шага/`kill`/`pause --now`/`release`
    (требование 2) бьют её целиком (`os.killpg`), включая
    `pytest`/`unittest`, запущенные ролью и переходящие под launchd при
    обычном `subprocess.Popen` без своей группы (инцидент 04.09, SPEC
    «Контекст»). `setdefault` — явный `start_new_session` вызывающего
    кода (если он вообще появится) сильнее дефолта этой обёртки.

    `nproc_limit` (SPEC 01M6KB0FS809DG55K9A20CYKJE, требование 1) —
    готовый `RLIMIT_NPROC` процесса агента: ставится в ребёнке до `exec`,
    мягкий и жёсткий равными, его наследуют все потомки роли. В ребёнке
    между fork и exec — только `setrlimit` с уже посчитанным числом: ни
    sysctl, ни `ps`, ни импортов. Без аргумента запуск прежний.
    """
    kwargs.setdefault("start_new_session", True)
    if nproc_limit is not None:
        limits = (nproc_limit, nproc_limit)
        setrlimit = resource.setrlimit
        which = resource.RLIMIT_NPROC

        def _limit_nproc() -> None:
            setrlimit(which, limits)

        kwargs["preexec_fn"] = _limit_nproc
    from .canary_interruption import ACTIVE
    owner = ACTIVE.get()
    if owner is not None:
        return owner.spawn(cmd, kwargs)
    return subprocess.Popen(cmd, **kwargs)


# Действия журнала предела процессов шага и снятия оставшейся группы (SPEC
# 01M6KB0FS809DG55K9A20CYKJE, требования 2-3, 5).
NPROC_WARNING_ACTION = "предел процессов шага: предупреждение"
NPROC_REFUSAL_ACTION = "run отклонён: запас процессов пользователя исчерпан"
GROUP_LEFTOVER_ACTION = "agent process group terminated"
SYSCTL = "/usr/sbin/sysctl"


def _read_maxprocperuid() -> tuple[int | None, str]:
    """`kern.maxprocperuid` машины: `(значение, "ok")`; `(None, "absent")`
    — параметра нет на платформе (не macOS); `(None, "failed")` — сбой
    чтения на macOS, в том числе пустой вывод или вывод без числа (SPEC
    01M6KB0FS809DG55K9A20CYKJE, требование 2). `sysctl` — по абсолютному
    пути: PATH роли собран из манифеста и `/usr/sbin` может не нести."""
    if sys.platform != "darwin":
        return None, "absent"
    try:
        res = subprocess.run([SYSCTL, "-n", "kern.maxprocperuid"],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None, "failed"
    if res.returncode != 0:
        return None, "failed"
    try:
        value = int((res.stdout or "").strip())
    except ValueError:
        return None, "failed"
    if value <= 0:
        return None, "failed"
    return value, "ok"


def role_nproc_limit() -> int:
    """`RLIMIT_NPROC` шага роли: min(kern.maxprocperuid − запас, мягкий и
    жёсткий предел пульта); бесконечный предел пульта в min не участвует,
    непрочитанный kern.maxprocperuid заменяет
    `config.ROLE_NPROC_FALLBACK_MAXPROC` (SPEC 01M6KB0FS809DG55K9A20CYKJE,
    требования 1-2). Одна формула на шаг и строку `doctor`."""
    maxproc, _ = _read_maxprocperuid()
    if maxproc is None:
        maxproc = config.ROLE_NPROC_FALLBACK_MAXPROC
    terms = [maxproc - config.ROLE_NPROC_RESERVE]
    terms.extend(value for value in resource.getrlimit(resource.RLIMIT_NPROC)
                 if value != resource.RLIM_INFINITY)
    return min(terms)


def _user_process_count() -> int:
    """Число процессов пользователя пульта (`ps -U <uid>`; SPEC
    01M6KB0FS809DG55K9A20CYKJE, требование 3). Сбой — исключение: `ps` не
    запустился, не ответил в срок, вернул ненулевой код, пустой вывод или
    строку не-pid; ноль процессов за сбой не выдаётся."""
    res = subprocess.run(
        [liveness._ps_executable(), "-U", str(os.getuid()), "-o", "pid="],
        capture_output=True, text=True, timeout=10)
    if res.returncode != 0:
        raise RuntimeError(f"ps вернул код {res.returncode}: "
                           f"{(res.stderr or '').strip()}")
    lines = [line.strip() for line in (res.stdout or "").splitlines()
             if line.strip()]
    if not lines:
        raise RuntimeError("ps: пустой вывод")
    if not all(line.isdigit() for line in lines):
        raise RuntimeError("ps: вывод без числа")
    return len(lines)


def _step_nproc_limit(conn, task_id: str, role: str) -> tuple[int, str | None]:
    """Предел процессов шага и проверка запаса — один раз на шаг, до цикла
    попыток (SPEC 01M6KB0FS809DG55K9A20CYKJE, требования 2-3). Возвращает
    `(предел, текст отказа)`; текст не `None` — запас исчерпан, шаг не
    начинается (запись журнала сделана)."""
    _, outcome = _read_maxprocperuid()
    limit = role_nproc_limit()
    if outcome == "failed":
        detail = (f"kern.maxprocperuid не прочитан — предел процессов шага "
                  f"{limit} посчитан от значения по умолчанию "
                  f"{config.ROLE_NPROC_FALLBACK_MAXPROC}")
        store.journal(conn, task_id, role, NPROC_WARNING_ACTION, detail)
        print(f"[{task_id}] ВНИМАНИЕ: {detail}")
    try:
        count = _user_process_count()
    except Exception as exc:
        detail = (f"счёт процессов пользователя недоступен: "
                  f"{exc or type(exc).__name__} — шаг идёт с пределом {limit} "
                  f"без сверки запаса")
        store.journal(conn, task_id, role, NPROC_WARNING_ACTION, detail)
        print(f"[{task_id}] ВНИМАНИЕ: {detail}")
        return limit, None
    if count >= limit:
        detail = f"запас процессов пользователя исчерпан: {count} из {limit}"
        store.journal(conn, task_id, role, NPROC_REFUSAL_ACTION, detail)
        return limit, f"[{task_id}] run отклонён: {detail}"
    return limit, None


def step_role(t) -> str | None:
    """Роль текущего шага задачи; None — состояние не агентское.

    `spec_writing` сознательно не входит в `config.STATE_ROLE` статически
    (SPEC T025, требование 1 — обратная совместимость): задача без
    `tasks/<id>/TZ.md` обязана жить прежним флоу («SPEC пишет Оператор»),
    и `run`/`auto` не имеют права ни разу попытаться запустить агента
    просто потому, что кто-то добавил запись в общий словарь состояний.
    Роль `analyst` подключается только когда `TZ.md` реально лежит
    в задаче; при отсутствии файла функция ведёт себя так же, как и до
    этой задачи (роли нет). Единственная точка резолвинга, которую зовут
    и `cmd_run`, и `auto.cmd_auto` (`STATE_ROLE`/`AUTO_STOP` как словари
    при этом не трогаются — их читают `test_invariants.FsmStatesCoverTheCodeTest`
    и `test_auto_cycle.*` буквально по ключам).

    Наличие `TZ.md` определяется ветко-корректно (SPEC T048, требование 7
    — тот же класс, что уже закрыт для статусов SPEC/REVIEW/QUESTIONS,
    T031/T047): `cmd_new` с этой задачи коммитит TZ.md сразу в ветку, не
    на диск main (требование 4), так что на чужой ветке (`gitcmd.
    on_foreign_branch`) файл ищется В НЕЙ (`gitcmd.show`), а не в
    `config.TASKS` — иначе только что заведённая ролью задача выглядела
    бы так, будто ТЗ не было вовсе. Иначе (своя ветка уже выписана; ветка
    ещё не создана; git не ответил) — прежнее поведение, диск: тот же
    вырожденный случай, на котором стоит весь стенд заглушек `gitcmd.git`.

    ДОБАВЛЕНО (SPEC 01M1KT0792125J9ZNJNZJ86E9Q, требование 1): проверка
    выше не видит TZ.md, лежащий в АРТЕФАКТНОЙ ветке пульта
    (`artifact_source.resolve`) — у задачи, заведённой `cmd_new --tz`
    после A7, кодовой ветки `t["branch"]` в git ещё нет вовсе (первый шаг
    роли её ещё не создал), и старая проверка молчит «ТЗ не заведён»,
    хотя `cmd_new` реально закоммитил TZ.md в артефактную ветку. Читается
    ПЕРВОЙ, поверх старой проверки (не вместо неё) — задача прежнего
    флоу, чей TZ.md лежит только в кодовой ветке (AC-2), обязана
    по-прежнему находиться старым путём ниже.
    """
    role = config.STATE_ROLE.get(t["state"])
    if role is not None:
        return role
    if t["state"] != "spec_writing":
        return None
    from . import artifact_branch, artifact_source
    artifact_branch_name, foreign = artifact_source.resolve(store.db(), t["id"])
    if foreign:
        tz_text, _ = artifact_branch.show(t["id"], artifact_branch_name,
                                          f"tasks/{t['id']}/TZ.md")
        if tz_text is not None:
            return "analyst"
    branch = t["branch"]
    repo = workspace.task_repo(t["id"])
    if gitcmd.on_foreign_branch(branch, repo):
        tz_text, _ = gitcmd.show(branch, f"tasks/{t['id']}/TZ.md", repo=repo)
        has_tz = tz_text is not None
    else:
        has_tz = (config.TASKS / t["id"] / "TZ.md").exists()
    return "analyst" if has_tz else None


def cmd_run(task_id: str, session_id: str | None = None) -> bool | None:
    """Запуск агента текущего шага (claude CLI, headless). `True` — шаг
    роли завершён успешно (запись `agent run finished` этого вызова).

    Берёт lease задачи перед работой (SPEC T044, требование 2) — обёртка
    вокруг `_cmd_run`, см. `orchestrator/lease.py`.

    Префикс -> полный id (SPEC T094, требование 3, AC-3) резолвится в
    `lease.run_task_command`, до lease (REVIEW T094 итерация 1, замечание 1).
    """
    return lease.run_task_command(task_id, session_id, _cmd_run)


UNSUPPORTED_PROJECT_ACTION = "отказ: проект не поддержан"


def refuse_unsupported_project(conn, task_id: str, command: str) -> None:
    """Отказ команды `command` (`run`, `auto`, `approve`) задаче проекта с
    неподдержанным хостингом или гейтом мержа (SPEC
    01M5W27CY7K7NR9347NKD8F0NX, требования 4-5): запись журнала задачи и
    выход с причиной `targets.unsupported_reason` — до lease, подтяжки,
    агента и git. Поддержанный проект — возврат без следов."""
    task_id = store.resolve_task_id(conn, task_id)
    target = store.task_target(conn, task_id)
    reason = targets.unsupported_reason(target)
    if reason is None:
        return
    store.journal(conn, task_id, "operator", UNSUPPORTED_PROJECT_ACTION,
                  f"{command}: проект {target}: {reason}")
    sys.exit(f"[{task_id}] {command} отклонён: проект {target}: {reason}")


def cmd_run_and_advance(task_id: str) -> None:
    """Команда `artel.py run <id>`: шаг роли и, если он успешен, один
    `advance` (SPEC 01M446WEVJXARR5CDED8RE9CCR, требование 6) — тот же
    следующий шаг, который `run` раньше велел сделать руками.

    Успех шага — `True` от `cmd_run` (rc=0, обязательный артефакт на
    месте); отказ стартовать выходит из `cmd_run` через `SystemExit` и
    сюда не доходит. Задача, ушедшая из агентского состояния внутри шага
    (эскалация), не продвигается. Отказ этого `advance` нового шага роли
    не запускает.

    Шаг роли внутри `auto` и канарейки зовёт `cmd_run` напрямую —
    продвижение там остаётся за циклом.
    """
    if cmd_run(task_id) is not True:
        return
    from . import fsm
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    t = store.get_task(conn, task_id)
    if step_role(t) is None:
        return
    before = t["state"]
    journaled_before = len(store.task_steps(conn, task_id))
    print(f"[{task_id}] run: advance после шага")
    fsm.cmd_advance(task_id)
    after = store.get_task(conn, task_id)["state"]
    refusals = [row["action"] for row in store.task_steps(conn, task_id)[journaled_before:]
                if row["actor"] == "fsm"
                and row["action"].startswith(store.REFUSAL_ACTION_PREFIX)]
    if after != before:
        print(f"[{task_id}] run: advance продвинул задачу {before} -> {after}")
    elif refusals:
        print(f"[{task_id}] run: advance отклонил переход ({refusals[0]}) — "
              f"задача в {before}, новый шаг роли не запускается")
    else:
        print(f"[{task_id}] run: advance — нечего продвигать, задача в {before}")


def _cmd_run(conn, task_id: str) -> bool | None:
    # Неподдержанный проект (SPEC 01M5W27CY7K7NR9347NKD8F0NX, требование
    # 4) — первым действием под обвязкой: до подтяжки, агента и git.
    refuse_unsupported_project(conn, task_id, "run")
    refresh_review_attempt_result(conn, task_id)
    store.refuse_review_checkpoint(
        conn, task_id, "run", step_role(store.get_task(conn, task_id)))
    t = store.get_task(conn, task_id)
    # Бюджет проверяем до всего остального: потраченные деньги не зависят от
    # состояния задачи, а из escalated Оператор её вернуть уже мог.
    blocked = budget.budget_block(t)
    if blocked is not None:
        sys.exit(blocked)

    # Лимитер параллельных задач (SPEC T060, требования 2-4): общесистемный
    # потолок слотов, не зависящий от состояния/роли этой задачи — той же
    # природы, что и бюджет выше, поэтому проверяется тем же местом, до
    # резолвинга роли. В отличие от budget_block (журналируется только
    # изнутри auto.auto_stop), отказ журналируется здесь явно: требование
    # 3 обязывает журнал и для одиночного `run`, не только для `auto`.
    limit_refusal = parallel_limit.refusal(conn, task_id)
    if limit_refusal is not None:
        store.journal(conn, task_id, "fsm",
                      "run отклонён: лимит параллельных задач", limit_refusal)
        sys.exit(limit_refusal)

    role = step_role(t)
    if role is None:
        if t["state"] == "spec_writing":
            sys.exit(f"[{task_id}] SPEC пишет Оператор — TZ.md не заведён "
                     f"(`new \"...\" --tz <файл>` заведёт роль analyst)")
        sys.exit(f"[{task_id}] в состоянии {t['state']} агент не запускается")

    # Занятость зоны на старте кода (SPEC 01M1P9QAG65GVF69YJEV0V18D9,
    # требование 1): `STATE_ROLE` отображает `in_dev` исключительно на
    # `developer` (`config.py`), поэтому `role == "developer"` здесь
    # эквивалентно `t["state"] == "in_dev"` — единственная фаза, где
    # действует этот отказ. Тот же `sys.exit`, что и бюджет/лимит
    # параллельных задач выше: `auto` ловит `SystemExit` немедленно.
    #
    # Проверка и захват — одной транзакцией (SPEC 01M28NWPS3PJHJAT4APXRY7MF7,
    # требование 1, AC-1): `zone_lock.claim` журналирует `zone claimed` ДО
    # того, как эта функция дойдёт до сборки промпта/окружения и запуска
    # агента — закрывает гонку двух параллельных `cmd_run`, раньше
    # проверявших конфликт секундами раньше фактической записи занятости
    # (SPEC «Контекст»). `claim_pending` — записан ли захват ИМЕННО этим
    # вызовом (не унаследован от уже идущей занятости этой же задачи в
    # текущем пребывании) — используется ниже, чтобы решить, снимать ли
    # его (требование 2, AC-2/AC-3).
    claim_pending = False
    if role == "developer":
        zone_refusal, claim_pending = zone_lock.claim(conn, task_id, t)
        if zone_refusal is not None:
            store.journal(conn, task_id, role, zone_lock.REFUSAL_ACTION,
                          zone_refusal)
            sys.exit(zone_refusal)

    try:
        return _run_developer_step(conn, task_id, t, role)
    finally:
        # Захват снимается, только если он записан ЭТИМ вызовом и шаг не
        # довёл дело до фактического старта агента (требование 2, AC-2/
        # AC-3) — покрывает ЛЮБОЙ путь возврата ниже (sys.exit паузы/
        # стоп-крана, return workspace/pre-flight/фиксации, sys.exit
        # несобранных скилов, «skipped»-исход run_agent_once до записи
        # «agent run started»), не требуя чинить каждый путь отдельно.
        # Задача, уже занимавшая зону раньше в этом пребывании
        # (`claim_pending is False`), не трогается — её occupancy не от
        # этого захвата, снимать нечего.
        if claim_pending and zone_lock.claimed_but_not_started(conn, task_id):
            zone_lock.release_claim(conn, task_id)


def _run_developer_step(conn, task_id: str, t, role: str) -> bool | None:
    """Тело шага ПОСЛЕ прохождения занятости зоны — пауза, стоп-кран
    волны, workspace, pre-flight, фиксация, сборка промпта, попытки
    агента. Вынесено из `_cmd_run` отдельной функцией (SPEC
    01M28NWPS3PJHJAT4APXRY7MF7, требование 2), чтобы та могла обернуть
    вызов `try/finally` и снять атомарный захват зоны (`zone_lock.
    release_claim`), если шаг вернётся отсюда, не запустив агента —
    независимо от конкретного места возврата ниже.

    Разбито на фазы `_refuse_before_start`/`_build_prompt`/`_run_attempts`/
    `_escalate_after_attempts` (SPEC 01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-4):
    `sys.exit`/`return` отказов до старта остаются текстом здесь же
    (AC-5) — `_refuse_before_start` только вычисляет, какой из них нужен.
    """
    action, payload = _refuse_before_start(conn, task_id, t, role)
    if action == "exit":
        sys.exit(payload)
    if action == "return":
        return
    target, skills, model_id = payload

    # Предел процессов шага и запас (SPEC 01M6KB0FS809DG55K9A20CYKJE,
    # требования 1-3): один раз на шаг, до цикла попыток и внутри
    # `try/finally` снятия захвата зоны в `_cmd_run`; отказ — `sys.exit`,
    # как прочие отказы стартовать, — `auto` останавливается с тревогой.
    nproc_limit, nproc_refusal = _step_nproc_limit(conn, task_id, role)
    if nproc_refusal is not None:
        sys.exit(nproc_refusal)

    if role == "developer":
        action, payload = _pull_before_developer_step(conn, task_id, t)
        if action == "exit":
            sys.exit(payload)
        if action == "return":
            return

    prompt = _build_prompt(conn, task_id, t, role, target, skills)

    journaled_before = len(store.task_steps(conn, task_id))
    attempt, reason, failure_class = _run_attempts(conn, task_id, t, role,
                                                    prompt, target,
                                                    nproc_limit=nproc_limit)
    if attempt is None:
        # Успех шага для `cmd_run_and_advance` — завершение роли этим
        # вызовом, не таймаут и не остановка потолком бюджета (оба тоже
        # дают `attempt is None`).
        return any(row["actor"] == role and row["action"] == "agent run finished"
                   for row in store.task_steps(conn, task_id)[journaled_before:])

    if failure_class == failure_classification.MODEL_UNSUPPORTED_CLASS:
        # Тот же именованный отказ, что у предполётной сверки (SPEC
        # 01M2XJKV84SQ9VEVR0VNVKDNGJ, требование 4): задача остаётся в
        # своём состоянии, `auto` останавливается текстом с подсказкой.
        sys.exit(_model_unsupported_after_attempt(conn, task_id, role,
                                                  model_id, reason))

    _escalate_after_attempts(conn, task_id, t, role, target, attempt,
                             reason, failure_class)


def _first_step_refusal(conn, task_id: str, t, role: str) -> str | None:
    """Текст отказа первого шага роли по конверту эпика либо по
    `start_after` (запись журнала сделана); `None` — шаг не держат."""
    epic = store.get_epic(conn, t["epic_id"]) if t["epic_id"] else None
    envelope = epic["envelope_usd"] if epic is not None else None
    deps = merge_after.stored(t["start_after"])
    if envelope is None and not deps:
        return None
    if merge_after.role_step_started(conn, task_id):
        return None
    if envelope is not None:
        spent = budget.epic_spent(conn, epic["id"])
        if spent >= envelope:
            detail = (f"исчерпан конверт эпика {epic['id']}: потрачено "
                      f"${spent:.2f} из ${envelope:.2f} — первый шаг роли "
                      f"не начинается; подними конверт: artel.py epic "
                      f"envelope {epic['id']} N")
            store.journal(conn, task_id, role, ENVELOPE_REFUSAL_ACTION, detail)
            return f"[{task_id}] run отклонён: {detail}"
    waiting, dead = merge_after.start_after_pending(conn, t)
    if dead:
        listing = ", ".join(f"{dep} ({state})" for dep, state in dead)
        detail = (f"зависимость запуска start_after не завершится: {listing} "
                  f"— сними её: artel.py epic start-after {task_id} "
                  f"<остальные id> (или «{merge_after.NONE_WORD}»)")
        store.journal(conn, task_id, role, START_AFTER_REFUSAL_ACTION, detail)
        return f"[{task_id}] run отклонён: {detail}"
    if waiting:
        listing = ", ".join(f"{dep} ({state})" for dep, state in waiting)
        detail = (f"ждёт start_after: {listing} — первый шаг роли начнётся, "
                  f"когда они будут в done")
        store.journal(conn, task_id, role, START_AFTER_REFUSAL_ACTION, detail)
        return f"[{task_id}] run отклонён: {detail}"
    return None


def _refuse_before_start(conn, task_id: str, t, role: str):
    """Отказы шага до старта агента: пауза, стоп-кран волны, чужая ветка
    worktree, pre-flight, инцидент целостности, скилы и модель роли (SPEC
    01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-5; SPEC 01M2DTT96FS25SHXP0HDTWARQH,
    требования 1-2, 4). Журнал/консоль/`set_state` — те же побочные
    эффекты, что раньше стояли прямо в `_run_developer_step`; сам
    `sys.exit`/`return` остаётся за вызывающим кодом — эта функция
    возвращает признак: `("exit", message)`, `("return", None)` или
    `("continue", (target, skills, model_id))`."""
    # Штатная пауза (SPEC T070, требование 2): пометка стоит — шаг не
    # начинается, но уже идущий шаг (эта же функция, стартовавшая раньше)
    # эта проверка не трогает — она стоит строго до всего, что реально
    # запускает агента (workspace, pre-flight, spawn), поэтому не может
    # оборвать процесс, стартовавший до постановки паузы (AC-3). Отказ —
    # `sys.exit`, тем же приёмом, что и бюджет/лимит параллельных задач
    # выше: `auto` ловит `SystemExit` и останавливает цикл немедленно,
    # вместо того чтобы прокручивать шаги до `AUTO_MAX_STEPS`, принимая
    # отказ паузы за «шаг ещё не готов, продолжай».
    if pause.is_paused(t):
        detail = (f"задача на паузе — следующий агентный шаг не "
                  f"начинается; `artel.py resume {task_id}` снимет пометку")
        store.journal(conn, task_id, role, pause.REFUSAL_ACTION, detail)
        return "exit", f"[{task_id}] run отклонён: {detail}"

    # Стоп-кран волны, часть 2 (01M1THKRK8HPXA7Y2SRB0RFTN2, требования 1,
    # 5): тем же приёмом, что и штатная пауза выше — стоит строго до
    # workspace/pre-flight/spawn, уже идущий шаг не трогает (AC-1).
    # Блокирует задачу любого проекта: стоп-кран — механика пульта, сбой
    # его окружения бьёт по шагам всех проектов (SPEC
    # 01M484RNV3QBDY3B0M16J916ZP, строка 10).
    wave_breaker_alerts = wave_breaker_alerts_open(conn)
    if wave_breaker_alerts:
        names = "; ".join(f"#{a['id']} {a['message']}"
                          for a in wave_breaker_alerts)
        detail = (f"открыт алерт(ы) стоп-крана волны ({names}) — новый "
                  f"агентный шаг не начинается; "
                  f"`artel.py alert-ack <id> \"...\"` снимет блокировку")
        store.journal(conn, task_id, role,
                      WAVE_BREAKER_REFUSAL_ACTION, detail)
        return "exit", f"[{task_id}] run отклонён: {detail}"

    # Конверт эпика и зависимость запуска (SPEC 01M5TBCY7WTN121S136XP2C6SR,
    # требования 6-7, 15-16, 20) — тем же приёмом, что пауза и стоп-кран
    # выше, и только перед ПЕРВЫМ шагом роли: задача, чей агент уже
    # стартовал, идёт под своим потолком (требование 8), а `start_after`
    # после первого шага не перепроверяется. Задача без эпика с конвертом
    # и без `start_after` проходит мимо без записей.
    refusal = _first_step_refusal(conn, task_id, t, role)
    if refusal is not None:
        return "exit", refusal

    # Проект задачи — явно, с отказом (SPEC 01M545EB0A9F191WTDSPCH36GA,
    # требование 9): откат на артель дал бы шагу внешнего проекта белый
    # список и окружение артели и не доставил бы его проектные скилы.
    try:
        target, project_entry = _step_project(t)
    except StepProjectError as exc:
        store.journal(conn, task_id, role, STEP_PROJECT_REFUSAL_ACTION,
                      str(exc))
        return "exit", (f"[{task_id}] run отклонён: проект задачи не "
                        f"определён — {exc}")

    # Провайдер исполнителя роли (SPEC 01M2ZNTHSNFYSTF904P6SZTPYF,
    # требование 4): имя из `roles.yaml`, которого нет в реестре, —
    # именованный отказ ДО старта агента и до предполёта, а не тихий
    # откат на провайдера по умолчанию. Стоит раньше предполёта
    # намеренно: сборку argv и окружения шага делает именно провайдер,
    # и без него дальше идти не с чем. `sys.exit` — тем же приёмом, что
    # пауза/стоп-кран выше: `auto` ловит `SystemExit` и останавливает
    # цикл, а не крутит шаги до `AUTO_MAX_STEPS`.
    try:
        provider = _step_provider(t, role)
    except providers.UnknownProviderError as exc:
        store.journal(conn, task_id, role, PROVIDER_REFUSAL_ACTION, str(exc))
        return "exit", f"[{task_id}] run отклонён: {exc}"

    # Рабочая поверхность агентного шага (SPEC T045, требование 3, AC-8,
    # сценарий 1): worktree задачи уже есть, но стоит не на её ветке —
    # кто-то переключил его руками. Отказ до старта агента вместо попытки
    # самому починить рабочую поверхность или молча стартовать на чужой
    # ветке. Worktree ещё не заведён (`None`) — сверять не с чем: его
    # заведёт `role_cwd` через `workspace.ensure` на правильной ветке.
    if target:
        on_branch = workspace.on_task_branch(task_id, t["branch"], target)
        if on_branch is False:
            wt = workspace.path(task_id, target)
            detail = (f"{wt} стоит не на ветке задачи {t['branch']} — шаг "
                      f"не начат; перейди в worktree на свою ветку либо "
                      f"разберись, кто её переключил, и повтори run")
            store.journal(conn, task_id, role,
                          "run отклонён: чужая ветка worktree", detail)
            print(f"[{task_id}] run отклонён: {detail}")
            return "return", None

    # Pre-flight перед стартом шага (SPEC T022, требование 2): быстрые
    # проверки окружения (CLI найден, токен роли добыт, диск, layout
    # внешнего target'а) — до git-сверки и до попыток агента, отдельным
    # модулем (ADR-0003 3ж — «одна проверка, одно место»; отложенный
    # импорт по тому же приёму, что store.record_fixation берёт fixation:
    # doctor читает runner по имени, runner не должен знать о doctor
    # на уровне модуля). Провал — шаг не начат, без ретрая, с именованной
    # причиной. Версия CLI ≠ пин — предупреждение, не блок (требование 5).
    #
    # Шаг роли на модели набора задачи проверяет CLI и вход провайдера
    # ШАГА, а не боевого провайдера роли (SPEC 01M3YXYAX5PW9BM67MB4GK85D1,
    # требования 1-3); имя набора уходит в причину отказа. Задача без
    # набора зовёт предполёт прежним вызовом — поведение байт-в-байт
    # прежнее.
    from . import doctor
    step_set = _step_set_name(t, role)
    step_kwargs = ({"provider": provider, "task_set": step_set}
                   if step_set is not None else {})
    preflight = doctor.preflight_checks(role, target, **step_kwargs)
    for check in preflight:
        if check.status == "warn":
            detail = f"{check.name}: {check.detail}"
            # Одна запись на пребывание задачи в состоянии (SPEC
            # 01M3HP7WAXKFK3GYZ3T6HX08M0, требования 1-4): та же версия CLI
            # давала 162 записи об одном и том же за две недели. Ключ —
            # текст предупреждения: другая версия/другая проверка
            # журналируется отдельно. Печать НЕ подавляется (требование 6)
            # — она ниже подавления, на каждое срабатывание.
            budget.journal_warning_once(conn, task_id, role,
                                        PREFLIGHT_WARNING_ACTION, detail,
                                        key=detail)
            print(f"[{task_id}] ВНИМАНИЕ: {detail}")
    failed = [c for c in preflight if c.status == "fail"]
    if failed:
        reason = "; ".join(f"{c.name}: {c.detail}" for c in failed)
        store.journal(conn, task_id, role, "pre-flight FAILED", reason)
        print(f"[{task_id}] pre-flight провален — шаг не начат: {reason}")
        return "return", None

    # Сверка при старте каждого шага (ADR-0003 п.17, SPEC T021 требование
    # 5): вход шага сравнивается с sha, зафиксированным на последнем
    # переходе FSM. Расхождение или грязная копия артефактов — инцидент
    # целостности, задача останавливается эскалацией, агент не стартует
    # (закрытие TOCTOU между approve и стартом шага).
    incident = fixation.check_integrity(conn, task_id)
    if incident is not None:
        store.update_task(conn, task_id, escalated_from=t["state"])
        store.set_state(conn, task_id, "escalated", "fsm",
                        expected_state=t["state"],
                        detail=f"инцидент целостности: {incident}")
        print(f"[{task_id}] СТОП: инцидент целостности — {incident}")
        # Живой sha головы (SPEC «approve: полный sha в подсказках»,
        # требование 1) — готовое к копированию значение вместо
        # литерального плейсхолдера `<sha>`. Переход в эскалацию выше его
        # не перефиксирует (SPEC 01M41AB597B330P2RCXCMVRZPE): узаконить
        # голову может только `approve` с этим явным sha.
        sha_hint = fixation.approve_sha_hint(task_id, target)
        print(f"  разберись и: artel.py approve {task_id}{sha_hint}")
        return "return", None

    # Состав скилов роли — из roles.yaml, а не из константы рядом с кодом:
    # правка карты исполнителей меняет промпт без правки кода (T017,
    # требование 1). Отказы обеих чтений называются причиной: шаг не
    # начинается, но Оператор видит, что именно чинить.
    #
    # Текст самих скилов — с ГОЛОВЫ ветки `main`, не с диска рабочей копии
    # `config.ROOT` (tasks/01M1K7KP0D8ZKRM9KTE75DCCYR, AC-1/AC-6): скилы —
    # правило системы, роль обязана видеть версию, действующую в `main`
    # СЕЙЧАС, а не ту, что была на момент отведения ветки задачи (ADR-0012,
    # замечание R1-F3) — `brief.skills_text`, тот же приём, что инвариант
    # 28 применяет к артефактам задачи, с обратным адресом.
    try:
        skill_names = roles.skills(role)
    except roles.RolesError as exc:
        return "exit", (f"[{task_id}] состав скилов роли {role} не "
                        f"прочитан: {exc}")
    skills, reason = brief.skills_text(conn, task_id, role, skill_names)
    if skills is None:
        return "exit", f"[{task_id}] скил роли {role} не прочитан: {reason}"

    # Проектные скилы — после скилов роли, в порядке поля, из той же головы
    # main (SPEC 01M545EB0A9F191WTDSPCH36GA, требования 1-3). У артели
    # записи нет: её бриф не меняется.
    if project_entry is not None:
        project_skills, refusal = brief.project_skills_text(
            conn, task_id, role, target, project_entry)
        if project_skills is None:
            store.journal(conn, task_id, role, PROJECT_SKILLS_REFUSAL_ACTION,
                          refusal)
            return "exit", f"[{task_id}] run отклонён: {refusal}"
        if project_skills:
            skills = f"{skills}\n\n{project_skills}"

    # Модель шага — разрешением цепочки «роль -> ярус -> модель ->
    # провайдер» (SPEC 01M3009Y9AGGY6ZCFA7H1HJ1TD, требования 8-9): ярус
    # роли в `roles.yaml`, модель яруса и тариф — в локальном слое и
    # каталоге. Любое неразрешённое звено (ярус не задан или вне перечня,
    # ярус без модели, модель вне каталога, `experimental` без явного
    # разрешения) — именованный отказ ДО старта агента, а не дефолт CLI:
    # шаг без явной модели больше не запускается вовсе (требование 5).
    #
    # Модель — с учётом задачи (SPEC 01M3YCHS4F08VTV6XX10VF92H3,
    # требования 2, 4, 7): роль из набора задачи идёт на модели набора
    # теми же звеньями fail-closed, пара набора, снятая с допуска к старту
    # шага, — на боевой модели с записью в журнал, не молча.
    try:
        step_model = models.resolve_task_role(role, t)
    except models.ModelsError as exc:
        store.journal(conn, task_id, role, MODEL_UNRESOLVED_REFUSAL_ACTION,
                      str(exc))
        return "exit", (f"[{task_id}] run отклонён: модель роли {role} не "
                        f"разрешена: {exc}")
    if step_model.withdrawn is not None:
        store.journal(conn, task_id, role, SET_PAIR_WITHDRAWN_ACTION,
                      step_model.withdrawn)
        print(f"[{task_id}] ВНИМАНИЕ: {step_model.withdrawn}")
    model_id = step_model.resolution.model

    # Предполётная сверка модели с версией CLI (SPEC
    # 01M2XJKV84SQ9VEVR0VNVKDNGJ, требование 3, AC-6..AC-8) — ДО сборки
    # промпта и первой попытки: отказ детерминирован, повторы и эскалация
    # его не лечат (инцидент 19.09 — три попытки по 120 с за 0 токенов).
    # `sys.exit` — тем же приёмом, что пауза/стоп-кран выше: `auto` ловит
    # `SystemExit`, печатает текст (с подсказкой из самого отказа) и
    # останавливает цикл, не прокручивая шаги до `AUTO_MAX_STEPS`.
    # Вердикт — у провайдера (SPEC 01M2ZNTHSNFYSTF904P6SZTPYF, требование
    # 5, AC-7): решение «спрашивать ли версию CLI ради этой модели»
    # принимает тот, кто эту модель запускает, а не runner литералом.
    verdict = provider.model_verdict(model_id)
    if verdict.status == "fail":
        return "exit", _model_refusal_exit(conn, task_id, role,
                                           verdict.detail)
    if verdict.status == "warn":
        # Только журнал, без консоли: неопределившаяся версия CLI —
        # состояние окружения, а не предмет шага; строка на каждый шаг в
        # stdout была бы шумом раньше пути лога шага.
        store.journal(conn, task_id, role, "model WARNING",
                      f"{model_id}: {verdict.detail}")

    return "continue", (target, skills, model_id)


PRE_STEP_PULL_ACTION = "подтяжка main перед шагом разработчика"
PRE_STEP_PULL_SKIPPED_ACTION = ("подтяжка main перед шагом пропущена: "
                                "конфликт подтяжки ждёт шага роли")


def _pull_conflict_awaits_role_step(conn, task_id: str) -> bool:
    """Метка «конфликт подтяжки: нужен шаг роли» записана после старта
    последнего шага разработчика — конфликт ещё не отдан роли."""
    from . import pull
    awaiting = False
    for row in store.task_steps(conn, task_id):
        if row["actor"] == "developer" and row["action"] == "agent run started":
            awaiting = False
        elif row["action"] == pull.PULL_CONFLICT_ROLE_STEP_MARKER:
            awaiting = True
    return awaiting


def _pull_before_developer_step(conn, task_id: str, t):
    """Подтяжка `main` в ветку задачи перед шагом разработчика (SPEC
    01M443BPQEA9ZMJ3R50THNB1MF, требования 6-7) — после захвата замка зоны
    и отказов до старта, до сборки промпта: роль начинает с актуального
    main, а не узнаёт о расхождении эскалацией на выходе из `in_dev`.

    Тот же узел `fsm._pull_main_or_escalate`, что на остальных точках
    подтяжки: сверка отставания (ветка не отстаёт — ни слияния, ни
    записи), WIP-чекпоинт перед слиянием, авторазрешение карты,
    эскалация неразрешимого конфликта с меткой «нужен шаг роли». Без
    прогона планки — её зеленит как раз этот шаг.

    Метка уже стоит и шага роли после неё не было — подтяжка
    пропускается: конфликт разрешает сама роль, а повторная подтяжка
    эскалировала бы тот же конфликт снова, не дав роли ни одного шага.

    Возврат — как у `_refuse_before_start`: `("continue", None)`,
    `("return", None)` (задача эскалирована) или `("exit", текст)`."""
    from . import fsm
    if _pull_conflict_awaits_role_step(conn, task_id):
        store.journal(conn, task_id, "fsm", PRE_STEP_PULL_SKIPPED_ACTION,
                      t["branch"] or "")
        return "continue", None
    outcome = fsm._pull_main_or_escalate(conn, task_id, t, t["state"],
                                         run_plank=False)
    if outcome == "escalated":
        print(f"[{task_id}] шаг не начат: подтяжка main перед шагом "
              f"эскалирована")
        return "return", None
    if outcome == "refused":
        return "exit", (f"[{task_id}] run отклонён: подтяжка main перед "
                        f"шагом не выполнена — причина в журнале")
    if outcome == "pulled":
        store.journal(conn, task_id, "fsm", PRE_STEP_PULL_ACTION,
                      t["branch"] or "")
    return "continue", None


# Действие записи журнала отказа «модель не поддерживается CLI» (SPEC
# 01M2XJKV84SQ9VEVR0VNVKDNGJ, требования 3-4): одно и то же для
# предполётного отказа и отказа после попытки — тот же приём именованного
# отказа, что `pause.REFUSAL_ACTION`/`WAVE_BREAKER_REFUSAL_ACTION`.
MODEL_UNSUPPORTED_REFUSAL_ACTION = "run отклонён: модель не поддерживается CLI"

# То же самое для отказа по незарегистрированному провайдеру роли (SPEC
# 01M2ZNTHSNFYSTF904P6SZTPYF, требование 4).
PROVIDER_REFUSAL_ACTION = "run отклонён: провайдер роли не зарегистрирован"

# И для неразрешённой цепочки «роль -> ярус -> модель -> провайдер» (SPEC
# 01M3009Y9AGGY6ZCFA7H1HJ1TD, требования 5, 8): ярус роли не задан или вне
# перечня, ярус без модели в локальном слое, модель вне каталога,
# `experimental` без явного разрешения. Отдельное имя от отказа по версии
# CLI выше: чинятся они разными файлами (roles.yaml/.artel/models.yaml
# против установки CLI).
MODEL_UNRESOLVED_REFUSAL_ACTION = "run отклонён: модель роли не разрешена"

# Откат шага роли задачи с набором на боевую модель: пара роли из
# записанного состава к старту шага снята с допуска либо приостановлена в
# `model_sets.yaml` (SPEC 01M3YCHS4F08VTV6XX10VF92H3, требование 7). Не
# отказ — шаг идёт, но молчать о смене модели нельзя.
SET_PAIR_WITHDRAWN_ACTION = "модель набора снята: шаг на боевой модели"

# Проект задачи на пути шага не определён и `project_skills` его записи не
# годны (SPEC 01M545EB0A9F191WTDSPCH36GA, требования 2, 9): отказы до
# старта агента, тем же приёмом именованного отказа.
STEP_PROJECT_REFUSAL_ACTION = "run отклонён: проект задачи не определён"
PROJECT_SKILLS_REFUSAL_ACTION = "run отклонён: project_skills проекта не годны"

# Системный git-конфиг машины в шаге роли внешнего проекта не читается
# (ADR-0023, поправка 16.10, п.6).
GIT_CONFIG_NOSYSTEM_ENV = "GIT_CONFIG_NOSYSTEM"

# Граница git роли (SPEC 01M6JJ4J4NBV2Y1Q4XHE3C3FVT, требования 1, 6, 10):
# потолок подъёма git и корень механизма отказа — оба из разрешённого
# `config.ROOT`; каталог обёртки — рядом с этим модулем, а не от
# `config.ROOT`: тот же каталог, от которого обёртка считает свой корень и
# который диспетчер `artel.py` убирает из PATH своих дочерних процессов.
GIT_CEILING_ENV = "GIT_CEILING_DIRECTORIES"
GIT_GUARD_ROOT_ENV = "ARTEL_GIT_GUARD_ROOT"
ROLE_GIT_BIN = Path(__file__).resolve().parent / "role_bin"


def path_without_role_git(path_value: str) -> str:
    """PATH без каталога обёртки git роли; прочие элементы и их порядок
    прежние (требование 5)."""
    keep = []
    for item in path_value.split(os.pathsep):
        try:
            same = bool(item) and Path(item).resolve() == ROLE_GIT_BIN
        except OSError:
            same = False
        if not same:
            keep.append(item)
    return os.pathsep.join(keep)


class StepProjectError(Exception):
    """Проект задачи на пути шага не определён; текст — причина."""


def _step_project(t) -> tuple[str, dict | None]:
    """(имя проекта задачи, запись `targets.yaml`) для пути запуска шага
    (SPEC 01M545EB0A9F191WTDSPCH36GA, требование 9). У артели записи нет:
    `targets.yaml` не читается (ANSWER-1 п.2, как `repo_context.resolve`) —
    пульт работает над собой и при сломанном файле. Пустая колонка
    `target`, нечитаемый файл или необъявленный проект — `StepProjectError`,
    без отката на артель (`store.task_target`, ANSWER-1 п.3)."""
    name = t["target"]
    if not name:
        raise StepProjectError(f"у задачи {t['id']} пустая колонка target")
    if repo_context.is_artel(name):
        return name, None
    try:
        return name, targets.target(name)
    except targets.TargetsError as exc:
        raise StepProjectError(str(exc)) from exc


def _step_provider(t, role: str):
    """Провайдер шага роли с учётом набора задачи (SPEC
    01M3YCHS4F08VTV6XX10VF92H3, требование 4): роль, идущая на модели
    набора, — провайдер этой модели в каталоге; иначе провайдер роли
    (`providers.for_role`) ровно как до набора.

    Неразрешимая модель набора здесь не отказ: её именованный отказ даёт
    разрешение модели шага ниже по `_refuse_before_start`, а провайдер до
    него нужен лишь затем, чтобы дойти до этой точки."""
    step = _set_step_model(t, role)
    if step is not None:
        return providers.get(step.resolution.provider)
    return providers.for_role(role)


def _set_step_model(t, role: str):
    """Модель шага роли из набора задачи (`models.TaskModel`); `None` —
    шаг идёт на боевой модели: задачи без набора, роли вне состава,
    снятой пары, неразрешимой модели набора (её отказ — ниже по
    `_refuse_before_start`)."""
    try:
        step = (models.resolve_task_role(role, t)
                if models.task_set_members(t) else None)
    except models.ModelsError:
        return None
    return step if step is not None and step.from_set else None


def _step_set_name(t, role: str) -> str | None:
    """Имя набора задачи, если шаг роли идёт на его модели; иначе `None`
    (SPEC 01M3YXYAX5PW9BM67MB4GK85D1, требование 2: отказ предполёта
    такого шага называет набор)."""
    if _set_step_model(t, role) is None:
        return None
    return models.task_set_name(t)


def _model_refusal_exit(conn, task_id: str, role: str, detail: str) -> str:
    """Журнал + текст `sys.exit` именованного отказа шага по модели роли:
    `detail` уже несёт префикс `stack.MODEL_UNSUPPORTED_PREFIX`, модель,
    обе версии и подсказку `stack.CLI_UPGRADE_HINT` — `auto` печатает
    ровно этот текст, останавливая цикл (AC-7)."""
    store.journal(conn, task_id, role, MODEL_UNSUPPORTED_REFUSAL_ACTION, detail)
    return f"[{task_id}] run отклонён: {detail}"


def _model_unsupported_after_attempt(conn, task_id: str, role: str,
                                     model_id: str | None,
                                     reason: str) -> str:
    """Отказ шага после попытки класса «модель не поддерживается CLI»
    (SPEC 01M2XJKV84SQ9VEVR0VNVKDNGJ, требование 4, AC-9) — тот же
    именованный исход, что и у предполётной сверки, для модели, чья
    запись в каталоге занижена (модели ВНЕ каталога до попытки агента
    больше не доходят — SPEC 01M3009Y9AGGY6ZCFA7H1HJ1TD, требование 10:
    предполёт отказывает им раньше): требуемая версия — из текста попытки
    («version X or newer is required»), установленная — тем же
    `claude --version`, что и предполёт. Расхождение с каталогом чинится
    правкой `min_cli_version` записи модели в `models.yaml`."""
    # Версия, сигнатура и вердикт — у провайдера роли (SPEC
    # 01M2ZNTHSNFYSTF904P6SZTPYF требование 5, SPEC
    # 01M31ZHSA6HMH40C2JTDPQJQNZ требование 9): тот же источник, что у
    # предполётного вердикта выше, и тот же, по которому класс попытки
    # был распознан, — иначе отказ называл бы Оператору слова чужого CLI.
    # У задачи с набором это провайдер модели набора (`_step_provider`).
    provider = _step_provider(store.get_task(conn, task_id), role)
    required = failure_classification.required_cli_version(reason, provider)
    installed = provider.installed_cli_version()
    signature = failure_classification.class_signature_text(
        failure_classification.MODEL_UNSUPPORTED_CLASS, provider)
    detail = (f"{stack.MODEL_UNSUPPORTED_PREFIX}: "
              f"{_model_journal_label(model_id)} — CLI отверг модель в "
              f"попытке агента («{signature}»)")
    if required is not None:
        detail += f", требует claude ≥ {required}"
    if installed is not None:
        detail += f", установлен {stack.version_text(installed)}"
    detail += f"; {stack.CLI_UPGRADE_HINT}"
    if required is not None and model_id is not None:
        detail += (f"; подними {models.MIN_CLI_KEY} записи {model_id} в "
                   f"{config.MODELS} до {required} — следующий такой шаг "
                   f"остановится до запуска агента")
    return _model_refusal_exit(conn, task_id, role, detail)


def _build_prompt(conn, task_id: str, t, role: str, target: str,
                  skills: str) -> str:
    """Сборка промпта шага: бриф/миссия/ревью-пакет и история отказов
    advance (SPEC 01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-4) — перенесённое
    дословно тело `_run_developer_step` между чтением скилов и циклом
    попыток."""
    cwd_for_prompt = role_cwd_path(task_id, target)
    mission, brief_text, package = role_prompt.mission_brief_package(
        conn, task_id, t, role, cwd_for_prompt,
        docs_dir=_step_docs_dir(conn, task_id, target))
    prompt = f"{mission}\n\n--- СКИЛЫ РОЛИ ---\n\n{skills}"
    if brief_text is not None:
        prompt = f"{prompt}\n\n{brief_text}"
    if package is not None:
        # Размер входа — в журнал до первой попытки: стоимость прогона потом
        # сопоставляется именно с ним (SPEC T011, 5).
        store.journal(conn, task_id, role, "ревью-пакет собран",
                      review.package_note(package))
        print(f"[{task_id}] ревью-пакет: {review.package_note(package)}")
        # Требование 3 (tasks/01M1P9RJVYHTAC087J4B2CAR44): «diff не
        # собран» на итерации > 1 — алерт Оператору, не тихая строка
        # журнала; на итерации 1 `not_collected` штатно пуст (полный diff
        # всегда собирается), алерт не заводится и не трогается вовсе.
        if package["iteration"] > 1:
            if package["not_collected"]:
                alerts.raise_diff_not_collected_alert(
                    conn, task_id, package["not_collected"])
            else:
                alerts.close_diff_not_collected_alerts(conn, task_id)
        prompt = f"{prompt}\n\n--- РЕВЬЮ-ПАКЕТ ---\n\n{package['text']}"

    # Отказ advance доносится до следующего запуска роли (SPEC T078):
    # одна точка для всех ролей — механика не зависит от того, какая
    # роль читает бриф в этом состоянии, только от того, есть ли у
    # ТЕКУЩЕГО визита состояния своя история отказов (пусто — прежний
    # промпт без изменений, требование 5).
    refusal_block = brief.advance_refusal_history(conn, task_id, role,
                                                   t["state"])
    if refusal_block:
        prompt = f"{prompt}\n\n--- ОТКАЗ ADVANCE (история) ---\n\n{refusal_block}"

    return prompt


def _run_attempts(conn, task_id: str, t, role: str, prompt: str,
                  project: str, nproc_limit: int | None = None):
    """Цикл попыток агента: `run_agent_once` + бэкофф между попытками
    (SPEC 01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-4/AC-6). Возвращает `(attempt,
    reason, failure_class)`; `attempt is None` — шаг обязан завершиться
    без эскалации (потолок бюджета либо исход, отличный от "failed") —
    тот же ранний `return`, что раньше стоял прямо в теле
    `_run_developer_step`; иначе `attempt` — номер последней попытки, как
    в прежнем теле цикла (AC-6). `project` — проект задачи, определённый
    `_step_project` до сборки промпта; `nproc_limit` — предел процессов
    шага (`_step_nproc_limit`), один на все попытки."""
    reason = ""
    failure_class = None
    for attempt in range(1, config.AGENT_ATTEMPTS + 1):
        outcome, reason, failure_class = run_agent_once(
            conn, task_id, role, prompt, attempt, project=project,
            nproc_limit=nproc_limit)
        # Потолок проверяем после каждой попытки, до решения о ретрае: иначе
        # три попытки подряд потратят бюджет, исчерпанный ещё первой.
        if budget.enforce_budget(conn, task_id, t["state"]):
            return None, None, None
        if outcome != "failed":
            return None, None, None
        if failure_class == "session_limit":
            # Требование 4/AC-9: класс 2 не расходует остаток попыток шага —
            # отказ сразу, без ретрая (в отличие от связки «транзиентное
            # системное» ниже, которую ретрай как раз должен пережидать).
            break
        if failure_class == failure_classification.MODEL_UNSUPPORTED_CLASS:
            # «Модель не поддерживается CLI» (SPEC 01M2XJKV84SQ9VEVR0VNVKDNGJ,
            # требование 4, AC-9): отказ детерминирован — следующая попытка
            # не запускается, паузы нет; исход решает `_run_developer_step`
            # (именованный отказ, не эскалация).
            break
        if attempt < config.AGENT_ATTEMPTS:
            if failure_class in failure_classification.TRANSIENT_SYSTEM_CLASSES:
                # Требование 3/AC-7: связка 1а/1б/«системный кандидат» —
                # минутный бэкофф, не секундный; число попыток не меняется.
                backoff_sec = (config.TRANSIENT_SYSTEM_BACKOFF_SEC
                              * 2 ** (attempt - 1))
            else:
                backoff_sec = config.RETRY_BACKOFF_SEC * 2 ** (attempt - 1)
            detail = (f"пауза {backoff_sec} с перед попыткой "
                      f"{attempt + 1}/{config.AGENT_ATTEMPTS}")
            store.journal(conn, task_id, role, "agent run retry", detail)
            print(f"[{task_id}] {detail}")
            time.sleep(backoff_sec)
    return attempt, reason, failure_class


def _escalate_after_attempts(conn, task_id: str, t, role: str, target: str,
                             attempt: int, reason: str,
                             failure_class: str | None) -> None:
    """Эскалация задачи после исчерпания попыток шага (SPEC
    01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-4) — хвостовое тело
    `_run_developer_step`, перенесённое без изменений."""
    # Шаг, на котором упал агент, запоминаем: чинить надо его, а не задачу
    # целиком. Без этого approve увёл бы упавшее ревью в in_dev и поднял
    # разработчика на ветке, где всё уже сделано.
    note = ""
    if failure_class == "session_limit":
        # AC-10: причина — лимит сессии подписки, нужно дождаться reset
        # (текст печатается тем же `set_state` ниже, что и в журнал).
        note = (" — лимит сессии подписки исчерпан (класс 2), дождись "
                "сброса (reset) лимита и повтори")
    store.update_task(conn, task_id, escalated_from=t["state"])
    store.set_state(conn, task_id, "escalated", "fsm",
                    expected_state=t["state"],
                    detail=f"агент не отработал за {attempt} "
                    f"{_attempts_word(attempt)}{note}: "
                    f"{reason}")
    # Sha, зафиксированный этим же set_state (SPEC «approve: полный sha
    # в подсказках», требование 1) — тот же приём, что и у отказа
    # инцидента целостности выше.
    sha_hint = fixation.approve_sha_hint(task_id, target)
    print(f"  разберись по логам и: artel.py approve {task_id}{sha_hint}  "
          f"(вернёт в {t['state']}, шаг повторится)")


def git_identity() -> dict:
    """Имя и почта коммитера из git-конфига — готовыми переменными окружения.

    Смена HOME уводит из-под роли не только user-слой Оператора, но и его
    `~/.gitconfig`, а в этом репозитории `user.email` задан только
    глобально. Без переноса `git commit` внутри шага падает с rc=128
    («Author identity unknown»), то есть предписанный роли коммит
    (миссия разработчика выше, skills/conventions-core) не проходит,
    и ветка задачи остаётся пустой при отработавшем агенте.

    Читается `git config --get` в окружении Оператора, то есть с его
    ~/.gitconfig, — до подмены HOME. Значение не прочиталось (git молчит,
    идентичность не задана) — переменной нет, и это видно в журнале:
    молча уводить шаг в rc=128 нельзя.
    """
    identity = {}
    for option, names in GIT_IDENTITY:
        res = gitcmd.git("config", "--get", option)
        value = res.stdout.strip() if res.returncode == 0 else ""
        if value:
            identity.update(dict.fromkeys(names, value))
    return identity


def role_token(role: str | None) -> str | None:
    """Подписочный токен роли из keychain — по слотам roles.yaml."""
    try:
        slots = roles.token_slots(role)
    except roles.RolesError:
        return None
    for slot in slots:
        token = keychain.token(slot)
        if token:
            return token
    return None


def _resolve_declared_tools() -> dict[str, str]:
    """Абсолютные пути объявленных в манифесте инструментов (SPEC
    01M1RDCEF0JZ4AVQRE43JFH8TN, требования 1, 3, AC-1, AC-2, AC-6):
    `shutil.which` вызывается ровно один раз на инструмент, в окружении
    Оператора (эта функция не трогает `os.environ`, только читает его через
    `which`). Отсутствие ЛЮБОГО объявленного инструмента — `OSError`,
    называющий его по имени, вместо тихой сборки окружения без него.
    """
    resolved = {}
    missing = []
    for name in stack.DECLARED_TOOLS:
        path = shutil.which(name)
        if name == "git" and path is not None and role_git.is_role_wrapper(path):
            # Обёртка git роли на PATH процесса (роль гоняет тесты, а они
            # собирают `role_env`): её каталог в PATH роли дал бы вторую
            # обёртку рядом со своей — берём настоящий git за всеми обёртками.
            path = role_git.real_git(str(ROLE_GIT_BIN))
        if path is None:
            missing.append(name)
        else:
            resolved[name] = path
    if missing:
        raise OSError(
            f"объявленный инструмент не найден в PATH: {', '.join(missing)}")
    return resolved


def declared_tool_path(name: str) -> str:
    """Абсолютный путь ОДНОГО объявленного инструмента манифеста — тот
    же резолв, из которого собирается PATH роли (`_resolve_declared_
    tools`), отданный наружу одним значением.

    Провайдер исполнителя роли берёт отсюда argv[0] команды шага (SPEC
    01M2ZNTHSNFYSTF904P6SZTPYF, требование 5): резолв инструментов —
    общая часть runner, а не знание конкретного провайдера, но литерал
    `claude` в argv[0] искался бы по PATH роли в момент запуска
    (инцидент 06.09, см. `providers/claude.py::command`). Отсутствие
    ЛЮБОГО объявленного инструмента по-прежнему `OSError`, называющий
    его по имени.
    """
    return _resolve_declared_tools()[name]


def _role_path_dirs(resolved: dict[str, str]) -> list[str]:
    """PATH роли — каталоги объявленных инструментов, в порядке манифеста
    (SPEC, AC-1, AC-3): для `python3` — каталог `sys.executable` пульта, а
    не which-результат (тот каталог в PATH вообще не попадает), — иначе
    первый `python3` на PATH мог бы оказаться pyenv-шимом Оператора, а не
    интерпретатором пульта.
    """
    dirs = []
    for name in stack.DECLARED_TOOLS:
        directory = (str(Path(sys.executable).parent) if name == "python3"
                    else str(Path(resolved[name]).parent))
        if directory not in dirs:
            dirs.append(directory)
    return dirs


def _allowlisted_env(source) -> dict:
    """Копия `source`, суженная до белого списка манифеста (SPEC,
    требования 2, 5, AC-4/AC-5): переменные Оператора вне списка (и вне
    префиксов вроде `LC_*`) в окружение роли не попадают.
    """
    prefixes = tuple(stack.ROLE_ENV_ALLOWLIST_PREFIXES)
    return {name: value for name, value in source.items()
           if name in stack.ROLE_ENV_ALLOWLIST or name.startswith(prefixes)}


def foreign_secret_env_names(provider) -> set[str]:
    """Имена переменных, которыми приходит секрет ЧУЖОГО для `provider`
    исполнителя (SPEC 01M3F7BYE82S9AQCBSP1RTQQTR, требование 4).

    Набор считается по РЕЕСТРУ провайдеров, а не литералами: своим секрет
    называет один провайдер (`secret_env_names()`), чужим — все остальные,
    и следующий провайдер со своим секретом не придётся дописывать в двух
    местах. Собственные имена провайдера роли вычитаются в конце — иначе
    шаг роли на Claude остался бы без токена подписки и падал бы «Not
    logged in» на провайдере, который сам же этот токен объявил.

    Публичная (не `_foreign_...`), потому что читателя два: сборка
    окружения ниже и строка `doctor.check_foreign_provider_secrets`,
    которая сверяет УЖЕ СОБРАННОЕ окружение шага тем же набором имён — тем
    же приёмом единственного определения, которым смок Codex зовёт
    `_allowlisted_env` вместо своей копии правила.
    """
    own = set(provider.secret_env_names())
    foreign: set[str] = set()
    for other in providers.PROVIDERS.values():
        if other is provider:
            continue
        foreign.update(other.secret_env_names())
    return foreign - own


def _venv_interpreter_bin() -> str:
    """Требование 4 (SPEC 01M1REVEZ1HESMJ7AFD5A9MEJ8, AC-12/AC-13): каталог
    `<.artel/venv>/bin` — интерпретатор роли, если `.artel/venv` существует
    и согласован с файлом закреплённых версий (та же проверка, что
    `stack.check_stack()` уже даёт AC-7/AC-8 — не отдельная копия логики).

    Зовёт ПОЛНЫЙ `check_stack()`, а не более узкую `stack.venv_checks()`,
    хотя интересна только пара venv-проверок (REVIEW.md итерация 1,
    R1-F2 — три лишних subprocess-вызова к `git`/`gh`/`claude` на каждый
    шаг роли): планка приёмки (`tasks/01M1REVEZ1HESMJ7AFD5A9MEJ8/
    acceptance_tests/test_ac12_ac13_role_env_venv_interpreter.py`, залочена
    T023) мокает именно `runner.stack.check_stack` — сужение вызова здесь
    без правки планки оставило бы мок без эффекта и уронило бы приёмку
    реальным отсутствием venv по временному пути теста. Риск принят,
    описан в PLAN.md «Риски».
    """
    checks = stack.check_stack()
    warn = [c for c in checks if "venv" in c.name.lower() and c.status == "warn"]
    if warn:
        detail = "; ".join(c.detail for c in warn)
        raise OSError(f"venv не готов для роли: {detail}")
    return str(config.VENV_DIR / "bin")


def role_env(role: str | None = None, task_id: str | None = None,
             *, provider=None, project: str | None = None) -> dict:
    """Окружение процесса роли: PATH и переменные — из манифеста, не копия
    `os.environ` Оператора (SPEC 01M1RDCEF0JZ4AVQRE43JFH8TN, требования 1-3).

    `ARTEL_ROLE`/`ARTEL_TASK` (SPEC 01M2B6K3EM7F2J72RC2F520Y2K, требование
    1) — признак процесса роли, читаемый самим CLI (`conftest.py`,
    `artel.py`) вместо клиентского PreToolUse-хука: ставятся, только если
    значение передано — вызовы без `task_id` (`orchestrator/doctor/*`,
    часть тестов) продолжают работать без правки и просто не несут
    `ARTEL_TASK` в результате.

    Роль не наследует user-слой Оператора (ADR-0003 п.14): его
    ~/.claude/CLAUDE.md, хуки его плагинов и его MCP исполнялись бы
    внутри шага — конфиг-инъекция, и заодно недетерминированное
    окружение, зависящее от того, что Оператор поставил себе вчера. То же
    самое верно для PATH (pyenv/shim'ы Оператора — сегодняшняя причина
    217 логов шагов с чужим `pytest`, «Контекст» SPEC) и для остальных
    переменных `os.environ`: роль видит только каталоги/переменные,
    объявленные манифестом (`orchestrator.stack`), а не весь мир
    Оператора. Курируемый слой живёт в .artel/ пульта: что в нём лежит,
    решает Оператор, но адрес слоя решает пульт.

    Резолвинг инструментов (`_resolve_declared_tools`) — ПЕРВАЯ операция
    функции и единственное место, где вообще читается `os.environ`
    Оператора (через `shutil.which`, до того, как PATH/HOME роли
    подставлены хоть в один словарь) — AC-2. Отсутствие инструмента
    останавливает сборку целиком (`OSError` наружу, без частичного
    результата) — AC-6/AC-8: тихого отката на PATH/переменные Оператора
    нет, `run_agent_once` ловит это исключение и не запускает агента.

    Курируемый слой обязан нести то, без чего шаг не выполним, — отсюда
    git-идентичность (см. `git_identity`). Ставится через `setdefault`:
    git предпочитает переменную окружения конфигу, поэтому уже заданная
    Оператором должна остаться сильнее — так роль видит ровно ту
    идентичность, которую увидел бы git в его HOME.

    Провайдерская часть окружения (дом роли, каталог конфига CLI, токен
    подписки — и создание каталога конфига) приходит от провайдера
    исполнителя роли (SPEC 01M2ZNTHSNFYSTF904P6SZTPYF, требование 5):
    `providers.for_role(role).environment(role, task_id)` поверх белого
    списка манифеста. Общими у runner остаются сам белый список, PATH,
    метки роли/задачи и git-идентичность — они не зависят от того, каким
    CLI исполняется шаг.

    `provider` позволяет офлайн-смоку проверить этот же путь сборки для
    Codex, даже когда в текущей карте ролей нет роли на этом провайдере.

    Белый список при этом ОБЩИЙ на пульт, а провайдеры разные (SPEC
    01M3F7BYE82S9AQCBSP1RTQQTR, требование 4): имена секретов ЧУЖОГО
    исполнителя (`foreign_secret_env_names`) из ambient-копии вычитаются,
    иначе токен подписки Claude, заданный Оператором, доставался бы и шагу
    роли на Codex — утечка секрета в чужой CLI тем самым каналом, который
    список и открывает. Сам список остаётся источником РАЗРЕШЁННЫХ имён:
    сужение вычитает из него по провайдеру шага, а не заменяет его.

    Интерпретатор роли — `.artel/venv` (SPEC 01M1REVEZ1HESMJ7AFD5A9MEJ8,
    требование 4), если он согласован с файлом закреплённых версий
    (`_venv_interpreter_bin`, вызывается сразу после резолвинга
    инструментов манифеста — тот же принцип «отказ до частичного
    результата», что и у `_resolve_declared_tools` выше): его `bin/`
    встаёт ПЕРВЫМ в PATH роли, раньше каталога `sys.executable` пульта —
    голый `python3`/`pytest` внутри шага роли резолвится в venv.

    `project` — проект задачи, определённый на пути шага (`_step_project`):
    шагу внешнего проекта — `GIT_CONFIG_NOSYSTEM=1` у любого провайдера
    (SPEC 01M545EB0A9F191WTDSPCH36GA, требование 4), системный git-конфиг
    машины в его шаг не попадает. Артель и вызовы без проекта (doctor,
    офлайн-смоки) — без изменений (требование 6).

    Граница git роли (SPEC 01M6JJ4J4NBV2Y1Q4XHE3C3FVT): вторым элементом
    PATH — обёртка git `orchestrator/role_bin/` (отказ git в репозитории
    пульта, в чужой задаче и `git clean`, `orchestrator/role_git.py`);
    `GIT_CEILING_DIRECTORIES` не даёт git из каталогов `.artel`, которые
    сами не репозитории, подняться до репозитория пульта;
    `ARTEL_GIT_GUARD_ROOT` добавляет обёртке защищаемый корень —
    `config.ROOT` этого вызова (дублёр в тестах).
    """
    resolved = _resolve_declared_tools()
    venv_bin = _venv_interpreter_bin()
    if provider is None:
        provider = providers.for_role(role)
    env = _allowlisted_env(os.environ)
    # Секреты ЧУЖИХ провайдеров — из ambient-копии вон (SPEC
    # 01M3F7BYE82S9AQCBSP1RTQQTR, требование 4): белый список манифеста
    # общий на пульт, и заданный Оператором токен подписки одного
    # исполнителя иначе уезжал бы в CLI другого. Вычитание идёт ДО
    # накладки провайдера: своё провайдер кладёт поверх и сильнее.
    for name in foreign_secret_env_names(provider):
        env.pop(name, None)
    env.update(provider.environment(role, task_id))
    if project is not None and not repo_context.is_artel(project):
        env[GIT_CONFIG_NOSYSTEM_ENV] = "1"
    env["PATH"] = os.pathsep.join([venv_bin, str(ROLE_GIT_BIN)]
                                  + _role_path_dirs(resolved))
    # Потолок равен самому корню (решение Оператора, возврат 5): при
    # потолке `<ROOT>/.artel` git из самого `.artel` находит репозиторий
    # пульта. Значение разрешено (`/tmp` → `/private/tmp`): git сравнивает
    # потолок с физическим путём текущего каталога.
    guard_root = str(Path(config.ROOT).resolve())
    env[GIT_CEILING_ENV] = guard_root
    env[GIT_GUARD_ROOT_ENV] = guard_root
    if role:
        env[config.ARTEL_ROLE_ENV] = role
    if task_id:
        env[config.ARTEL_TASK_ENV] = task_id
    for name, value in git_identity().items():
        env.setdefault(name, value)
    # `commit_author` записи проекта сильнее идентичности окружения роли и
    # сессии (SPEC 01M5WDB7JY0VJGHVKCABA2QC5T, требование 1).
    author = gitcmd.commit_author(project) if project is not None else None
    if author is not None:
        for option, names in GIT_IDENTITY:
            value = author[0] if option == "user.name" else author[1]
            env.update(dict.fromkeys(names, value))
    return env


def in_role_environment(env=None) -> bool:
    """Распознаёт шаг роли в переданном или текущем окружении.

    Общий для провайдеров маркер `ARTEL_ROLE` ставит `role_env()`;
    без маркера достаточно `HOME`, равного дому роли (SPEC
    01M3XTF5506GF43HD51ECE230T, требование 2): дом роли переписывают оба
    провайдера, а `CLAUDE_CONFIG_DIR` есть только у Claude, и шаг Codex со
    снятым маркером прежней парой HOME/CLAUDE_CONFIG_DIR не распознавался.
    Пара по-прежнему достаточна — её HOME совпадает с домом роли.

    Признак отсекает ошибочный вызов, но не граница: процесс, сменивший и
    `HOME`, и `ARTEL_ROLE`, его обходит (`docs/stack.md`, «Паритет
    безопасности роли»).
    """
    if env is None:
        env = os.environ
    return (bool(env.get(config.ARTEL_ROLE_ENV)) or
            _is_role_home(env.get("HOME")))


def _is_role_home(home) -> bool:
    """`home` — дом роли с точностью до абсолютного вида и завершающей
    черты. Пустой `HOME` не роль: `abspath("")` дал бы текущий каталог."""
    if not home:
        return False
    return os.path.abspath(home) == os.path.abspath(str(config.ROLE_HOME))


def role_cwd_path(task_id: str, target: str) -> Path:
    """Путь `role_cwd` этого шага без побочных эффектов (без `workspace.
    ensure`/материализации `tasks/<id>/`) — та же формула, что и внутри
    `role_cwd` ниже (SPEC 01M1RQ12JVHE3PQYDFV1XPSTQ3, требование 2):
    промпт обязан назвать рабочий каталог шага буквальной строкой ДО
    первой попытки агента, раньше первого реального вызова `role_cwd`
    внутри `run_agent_once`."""
    return workspace.path(task_id, target)


def role_cwd(conn, task_id: str, target: str,
             role: str | None = None) -> Path:
    """Рабочий каталог роли: worktree задачи для self/артели, workspace
    target'а — иначе.

    Пересмотр планки решением Оператора 03.09 (вариант A по блокеру
    R1-F1 ревью итерации 1 задачи A7; канал ADR-0012): требование 2
    SPEC A7 («первичка артефактов вне git пульта») относится к
    АРТЕФАКТАМ, не к коду. Self/артель (`config.DEFAULT_TARGET`) с
    T045 — не общая рабочая копия пульта (`config.ROOT`), а собственный
    git worktree задачи в стандартном месте (`workspace.ensure`, SPEC
    T045 требования 1-2): агентный шаг исполняется там, рабочая копия
    пульта остаётся территорией оркестратора и не переключается
    запуском роли (инцидент 26–27.08, из-за которого решение и
    принято). Draft-MR, merge_gate, гейт ёмкости и WIP-чекпоинты
    работают только с кодовой веткой, физически связанной с
    `config.ROOT` — именно этот worktree, не внешний артефактный
    каталог.

    Внешний target по ADR-0003 §4 обязан видеть только свой workspace:
    `.artel/projects/<target>/workspace/`, не дерево пульта с его
    CLAUDE.md, `.claude/`, `.mcp.json` (та же конфиг-инъекция, от
    которой T019 увёл HOME/CLAUDE_CONFIG_DIR, — здесь другой вектор,
    cwd, а не окружение); этот путь T045 не меняет. Каталог workspace
    внешнего target создаётся здесь же, как и курируемый слой ролей: до
    git-первички (A2b) он пуст, но роль обязана стартовать в НЁМ, а не
    тихо съехать на ROOT из-за отсутствия каталога.

    Материализация `tasks/<id>/` из артефактной ветки (SPEC
    01M1NKTF173WV5CPDZ1C3WW69K, требование 1, AC-1/AC-2, AC-8): на
    каждом вызове каталог задачи здесь же перезаписывается ГОЛОВОЙ
    артефактной ветки — правка Оператора на гейте между шагами доезжает
    до диска следующего шага, а не остаётся стухшей копией с прошлого
    (инцидент 04.09, «Контекст» SPEC). sha использованной головы —
    baseline конфликт-гварда автокоммита (`checkpoint.
    _commit_external_step_artifacts`, AC-6/AC-7), в колонку БД, не в
    файл диска — переживает `shutil.rmtree` каталога, которым автокоммит
    убирает `tasks/<id>/` после переноса. `task_id is None` — офлайн-смоук
    изоляции (`doctor.isolation_smoke`, синтетический target без реальной
    задачи) — материализация здесь бессмысленна, пропускается тихо, той
    же деградацией, что и отсутствие артефактной ветки.

    Документы выкладываются НЕ в рабочую копию кода, а в каталог
    документов задачи `.artel/projects/<проект>/tasks/<id>/`
    (`artifact_branch.docs_dir`, ADR-0021 пп. 2, 12, этап 1) — для любого
    проекта, включая артель. Роль получает его на запись флагом
    `--add-dir` (`_spawn_and_wait`). `tasks/<id>/` рабочей копии кода,
    оставшийся от прежней механики или от прогона планки ролью, здесь же
    убирается: документы задачи в рабочей копии кода вне прогона не лежат.
    """
    if task_id is None:
        path = role_cwd_path("smoke", target)
        path.mkdir(parents=True, exist_ok=True)
    else:
        branch = store.task_branch(conn, task_id)
        path, error = workspace.ensure(task_id, branch)
        if error is not None:
            raise OSError(error)
    if task_id is not None:
        from . import acceptance, artifact_branch
        # Сначала забрать `tasks/<id>/` рабочей копии кода в ссылку, потом
        # убирать: иначе файл, оставленный там между шагами, пропал бы до
        # запуска роли, и сбор в конце шага его уже не увидел бы.
        harvested = checkpoint.harvest_code_copy_docs(conn, task_id, target)
        acceptance.drop_from_code_copy(task_id, path)
        # Каталог документов заводит сама выкладка (ссылка есть с `new`);
        # отдельный `mkdir` здесь завёл бы его и без ссылки — в том числе
        # песочницам тестов без подменённого `config.PROJECTS`.
        materialized_sha = artifact_branch.materialize_task_dir(
            task_id, artifact_branch.docs_root(target), role=role)
        store.update_task(conn, task_id,
                          materialized_artifact_sha=materialized_sha or None)
        if harvested and not materialized_sha:
            _place_harvested_docs(harvested, artifact_branch.docs_root(target))
        artifact_branch.restrict_materialized_notes(
            task_id, artifact_branch.docs_root(target), role)
    return path


def _place_harvested_docs(files: dict[str, bytes], docs_root: Path) -> None:
    """Файлы, забранные из рабочей копии кода (`checkpoint.
    harvest_code_copy_docs`), — в каталог документов, когда выкладка из
    ссылки не состоялась: роль увидит их там, а автокоммит конца шага
    заберёт их тем же путём, что и правку роли."""
    for rel, content in files.items():
        dest = docs_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)


def _step_docs_dir(conn, task_id: str, project: str | None = None) -> Path:
    """Каталог документов задачи шага (`artifact_branch.docs_dir`) — тот
    же адрес, куда `role_cwd` выкладывает документы и откуда их забирает
    автокоммит шага. `project` — проект, определённый на пути шага
    (`_step_project`); `None` — вне пути шага, по колонке задачи."""
    from . import artifact_branch
    if project is None:
        project = store.task_target(conn, task_id)
    return artifact_branch.docs_dir(task_id, project)


def role_cmd() -> list[str]:
    """Argv шага роли провайдером по умолчанию, без модели — зеро-арг
    точка для офлайн-сверки `doctor.isolation_smoke` (SPEC T069,
    требование 2) и для вызывающего кода, у которого роли под рукой нет.

    Сами флаги живут у провайдера (`providers/claude.py::command`, SPEC
    01M2ZNTHSNFYSTF904P6SZTPYF, требование 5) — здесь не остаётся ни
    одного литерала команды, иначе их было бы два списка,
    синхронизируемых руками.

    Функция заперта на нулевой список параметров (AC-5 этой задачи,
    AC-4 задачи 01M2DTT96FS25SHXP0HDTWARQH), поэтому провайдера
    АКТИВНОГО ШАГА она не резолвит: это делает `_spawn_and_wait`, у
    которого роль шага уже есть в контексте вызова, — не глобальная
    переменная окружения и не параметр, протаскиваемый через всех
    вызывающих.
    """
    return providers.for_role(None).command()


def _missing_required_artifact(role: str, cwd: Path, task_id: str,
                               docs_dir: Path | None = None,
                               conn=None) -> str | None:
    """Имя обязательного артефакта роли, отсутствующего в РЕАЛЬНОМ рабочем
    каталоге шага (`cwd`, где роль пишет инструментом Write) — `None`,
    если артефакт на месте либо роль не несёт обязательного выхода этого
    шага (SPEC 01M1RQ12JVHE3PQYDFV1XPSTQ3, требование 3).

    Проверяется диск рабочего каталога роли, не артефактная ветка: rc=0
    без файла на диске — тот же класс отказа, что и rc != 0 (два
    инцидента 05.09, «Контекст» SPEC) — headless-шаг не получает
    подтверждения записи вне рабочего каталога и молча ничего не
    оставляет там, где реально смотрит эта проверка.

    `docs_dir` — каталог документов задачи шага (ADR-0021, этап 1): там
    роль пишет свои документы; `None` — прежний адрес `cwd/tasks/<id>`.
    `tasks/<id>/` рабочей копии кода засчитывается и при `docs_dir`: его
    оставляет роль на прежнем правиле путей, и автокоммит шага забирает
    его в ссылку документов (`checkpoint._commit_external_step_artifacts`).
    Долгоживущий файл test_author по-прежнему ищется в `cwd`.

    `conn` — БД пульта: по ней проверка находит проект задачи и его профиль
    тестов; `None` — проект артели (тот же ответ, что `store.task_target`
    у задачи без строки)."""
    code_copy_dir = cwd / "tasks" / task_id
    task_dirs = [code_copy_dir] if docs_dir is None else [docs_dir, code_copy_dir]

    def has_file(name: str) -> bool:
        return any((d / name).is_file() for d in task_dirs)

    if role == "reviewer":
        return None if has_file("REVIEW.md") else "REVIEW.md"
    if role == "spec_auditor":
        return None if has_file("SPEC-AUDIT.md") else "SPEC-AUDIT.md"
    if role == "developer":
        return None if has_file("PLAN.md") else "PLAN.md"
    if role == "analyst":
        if has_file("SPEC.md") or has_file("QUESTIONS.md"):
            return None
        return "SPEC.md/QUESTIONS.md"
    if role == "test_author":
        for task_dir in task_dirs:
            acc = task_dir / "acceptance_tests"
            if acc.is_dir() and any(p.is_file() for p in acc.rglob("*")):
                return None
        # Каталог и шаблон долгоживущего файла — из профиля проекта задачи
        # (SPEC 01M551W0TFCT2XRQ71XFXJDKB9, требования 4, 5); без профиля
        # умолчания артели не подставляются, и файл не засчитывается.
        target = (store.task_target(conn, task_id) if conn is not None
                  else config.DEFAULT_TARGET)
        decision = project_profile.for_task_target(target, task_id, conn)
        profile = decision.profile
        if profile is None:
            if decision.refusal and conn is not None:
                store.journal(conn, task_id, "orchestrator",
                              LONG_LIVED_NOT_COUNTED_ACTION,
                              f"{task_id}: {decision.refusal}")
            return (f"acceptance_tests/ (файл в "
                    f"tasks/{task_id}/acceptance_tests/)")
        # Файлы модуля из зон — только у задачи артели (SPEC
        # 01M8SE352G4BYM2TDH4GHYYN86, требование 8).
        zones = (checkpoint._declared_zones(store.get_task(conn, task_id))
                 if conn is not None and store.task_exists(conn, task_id)
                 and repo_context.is_artel(target) else [])
        if own_long_lived_test(cwd, task_id, profile, zones):
            return None
        return (f"acceptance_tests/ (файл в tasks/{task_id}/acceptance_tests/ "
                f"либо долгоживущий файл "
                f"{profile.long_lived_hint(task_id)})")
    return None


# Действие журнала: долгоживущий файл test_author не засчитан проверкой
# обязательного артефакта, потому что профиль тестов проекта не дал ответа
# (SPEC 01M551W0TFCT2XRQ71XFXJDKB9, требование 5).
LONG_LIVED_NOT_COUNTED_ACTION = ("долгоживущий файл не засчитан: профиль "
                                 "тестов проекта")


def _has_own_long_lived_test(cwd: Path, task_id: str, profile) -> bool:
    """В рабочем каталоге роли есть долгоживущий файл задачи по профилю
    проекта (`profile.is_long_lived`), новый или изменённый относительно
    базы ветки (SPEC 01M3Y8570H9Y57YTP3M7E1AMHG, требование 1; ADR-0020):
    планка может быть целиком долгоживущей, а перечень сумм в
    `acceptance_tests/` пульт пишет уже после шага.

    Сравнение — дерево worktree против базы, не только `git status`, как у
    `checkpoint._test_author_own_paths`: роль вправе закоммитить файл сама,
    и тогда незакоммиченного изменения уже нет. Удалённый путь артефактом
    не считается. Git не ответил — `False`: шаг получает прежний отказ, а не
    засчитывается вслепую."""
    base = gitcmd.diff_base("HEAD", repo=cwd)
    if base is None:
        return False
    directory = profile.long_lived_dir
    changed = gitcmd.in_repo(cwd, "diff", "--name-only", base, "--", directory)
    untracked = gitcmd.in_repo(cwd, "ls-files", "--others",
                               "--exclude-standard", "--", directory)
    if (changed is None or untracked is None
            or changed.returncode != 0 or untracked.returncode != 0):
        return False
    paths = changed.stdout.splitlines() + untracked.stdout.splitlines()
    return any(profile.is_long_lived(task_id, rel)
               and (cwd / rel).is_file() for rel in paths)


def own_long_lived_test(cwd: Path, task_id: str, profile,
                        zones: list[str]) -> bool:
    """Обязательный артефакт test_author в рабочем каталоге роли (SPEC
    01M8SE352G4BYM2TDH4GHYYN86, требование 8): прежний долгоживущий файл
    задачи (`_has_own_long_lived_test`) либо файл модуля из зон `zones`
    (`guard.module_test_files`), новый или изменённый против базы ветки, с
    хотя бы одной добавленной функцией без ошибок правила
    `guard.appended_test_functions`. Правка одного комментария и файл вне
    зон артефактом не считаются. Git не ответил — `False`, как у прежнего
    ответа."""
    if _has_own_long_lived_test(cwd, task_id, profile):
        return True
    modules = [rel for rel in guard.module_test_files(zones)
               if (cwd / rel).is_file()]
    if not modules:
        return False
    base = gitcmd.diff_base("HEAD", repo=cwd)
    if base is None:
        return False
    for rel in modules:
        data, ok = checkpoint.base_file_bytes(cwd, base, rel)
        if not ok:
            return False
        added, errors = guard.appended_test_functions(rel, data,
                                                      (cwd / rel).read_bytes())
        if added and not errors:
            return True
    return False


def _resolved_task_model(role: str, t=None):
    """Модель шага с учётом задачи (`models.resolve_task_role`, SPEC
    01M3YCHS4F08VTV6XX10VF92H3, требования 2, 4), деградируя к `None` на
    любом `ModelsError` — защитный повтор: неразрешимая цепочка уже
    остановила бы шаг раньше, в `_refuse_before_start`, ДО первой
    попытки, поэтому деградация на живом пути недостижима. Повтор здесь
    нужен только потому, что `run_agent_once` (AC-7
    `tasks/01M2CN3ZCSZ54TFJGTDCXTDHXD` — 101 патч по имени модуля) не
    вправе принять новый параметр — модель попытки резолвится тем же
    вызовом заново, а не передаётся аргументом. `t is None` — задача без
    набора: цепочка роли, как до набора."""
    try:
        return models.resolve_task_role(role, t)
    except models.ModelsError:
        return None


def _resolved_role_model(role: str, t=None) -> str | None:
    """Идентификатор модели шага (`_resolved_task_model`); `None` —
    цепочка не разрешилась (SPEC 01M3009Y9AGGY6ZCFA7H1HJ1TD, требование
    9)."""
    step = _resolved_task_model(role, t)
    return step.resolution.model if step is not None else None


def _model_journal_label(model_id: str | None) -> str:
    """`<идентификатор>` либо `дефолт CLI` — общий текст поля `model=` для
    записей журнала шага (SPEC 01M2DTT96FS25SHXP0HDTWARQH, требования
    5-6)."""
    return model_id if model_id is not None else "дефолт CLI"


def executor_journal_fields(provider_name: str, model_id: str | None,
                            cli_name: str, cli_version: str) -> str:
    """Выбранный исполнитель; эти сведения не подтверждают запуск процесса."""
    return (f"provider={provider_name}, model={_model_journal_label(model_id)}, "
            f"cli={cli_name}, cli_version={cli_version}")


def _numbered_with_model(numbered: str, role: str,
                         model_id: str | None, provider=None) -> str:
    """`numbered`, дополненный `model=` и `provider=` — источник для
    записей «agent cost KNOWN»/«agent cost PARTIAL», журналируемых
    `spend.py`: тот же приём, что и «agent run started» в
    `_prepare_step`, применённый к параметру, который `spend.charge_step`/
    `charge_missing_result` дословно вставляют в начало своей записи.

    Имя провайдера (SPEC 01M31ZHSA6HMH40C2JTDPQJQNZ, требование 8) —
    провайдера ЭТОЙ роли, а не провайдера записи модели в каталоге:
    разрез расхода по провайдерам отвечает на вопрос «чей это счёт»,
    а счёт выставляет тот, кто исполнял шаг. Берётся именем
    (`name_for_role`), а не резолвом объекта: незарегистрированное имя
    сюда не доходит (шаг отказал бы до старта агента), но строка
    журнала не должна падать вместе с реестром.

    `provider` — провайдер шага задачи с набором (SPEC
    01M3YCHS4F08VTV6XX10VF92H3, требование 4): счёт выставляет провайдер
    модели набора, а не провайдер роли в карте исполнителей.
    """
    name = (provider.name if provider is not None
            else providers.name_for_role(role))
    return (f"{numbered}, model={_model_journal_label(model_id)}, "
            f"provider={name}")


def _cost_partial_expected(role: str, pump, t=None) -> bool:
    """Верно — ровно то же условие, при котором `spend.
    charge_missing_result` заведёт «agent cost PARTIAL», а не «agent cost
    LOST»/«agent cost ESTIMATED» (SPEC 01M2DTT96FS25SHXP0HDTWARQH,
    требование 6): usage-события в потоке были, и курс роли считает
    частичную сумму без `ValueError`. Условие читается ОТСЮДА (не
    правкой `spend.py`, вне зоны этой задачи) вызовом её же публичной
    `partial_cost_usd` — дублируется только ветвление, не арифметика
    курса. `t` — строка задачи: у задачи с набором тариф модели набора."""
    if not pump.saw_usage_event:
        return False
    try:
        return spend.partial_cost_usd(role, pump.partial_tokens,
                                      t) is not None
    except ValueError:
        return False


def run_agent_once(conn, task_id: str, role: str, prompt: str,
                   attempt: int, project: str | None = None,
                   nproc_limit: int | None = None
                   ) -> tuple[str, str, str | None]:
    """Один запуск агента: исход попытки, пояснение и класс отказа.

    Исход — "ok" | "failed" | "timeout" | "skipped"; ретраится в `cmd_run`
    только "failed" (ненулевой rc). Таймаут не ретраится: три подряд — это
    полтора часа до возврата управления Оператору. Отсутствие CLI — тоже:
    повторный запуск ничего не изменит, промпт уже сохранён для ручного
    прогона. Класс отказа (SPEC T082, требования 1-2) — `None` вне
    "failed" и для нераспознанного текста; иначе решает `cmd_run` —
    бэкофф связки «транзиентное системное» или немедленный отказ класса 2.

    Разбит на фазы `_prepare_step`/`_spawn_and_wait`/`_account_step` и
    функции исходов `_finish_*` (SPEC 01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-1) —
    значение и тип возврата не меняются.

    `project` — проект задачи, определённый `_step_project` до сборки
    промпта; без него (прямой вызов) проект определяется здесь той же
    функцией и с тем же отказом — без отката на артель (SPEC
    01M545EB0A9F191WTDSPCH36GA, требование 9).

    `nproc_limit` — предел процессов шага, посчитанный до цикла попыток
    (SPEC 01M6KB0FS809DG55K9A20CYKJE, требование 1); `None` — процесс
    агента без предела, как до этой задачи.
    """
    t = store.get_task(conn, task_id)
    if project is None:
        try:
            project, _ = _step_project(t)
        except StepProjectError as exc:
            store.journal(conn, task_id, role, STEP_PROJECT_REFUSAL_ACTION,
                          str(exc))
            print(f"[{task_id}] run отклонён: проект задачи не определён — "
                  f"{exc}")
            return "skipped", f"проект задачи не определён: {exc}", None
    step = _resolved_task_model(role, t)
    model_id = step.resolution.model if step is not None else None
    source = step.source if step is not None else None
    local = getattr(step, "local", None)
    if step is not None and step.from_set:
        provider = providers.get(step.resolution.provider)
    elif local is not None:
        # Ярус сохраняет отдельное назначение роли из того же слоя.
        # У role_models назначение уже разрешено с учётом role_providers.
        try:
            if source == models.ROLE_MODELS_KEY:
                name = roles.provider(role, local=local,
                                      resolved_provider=step.resolution.provider)
            else:
                name = roles.provider(role, local=local)
        except roles.RolesError:
            provider = providers.for_role(role)
        else:
            try:
                provider = providers.get(name)
            except providers.UnknownProviderError as exc:
                raise providers.UnknownProviderError(f"{exc}; роль {role}") from None
    elif step is not None and source == models.ROLE_MODELS_KEY:
        provider = providers.get(step.resolution.provider)
    else:
        provider = providers.for_role(role)

    skip, ctx = _prepare_step(conn, task_id, role, prompt, attempt, model_id,
                              project, source, provider)
    if skip is not None:
        return skip
    log_path, prompt_path, env, cwd, numbered, journal_fields = ctx
    # Снимок главной копии пульта до запуска агента — сверка после шага
    # назовёт только появившееся за шаг (SPEC 01M4G8KPP8DVNBCPGCAPSVMAKZ).
    watch = checkpoint.main_copy_watch_start(conn, task_id)

    # Исполнитель запросов роли — на всё время агента, своим потоком: агента
    # по-прежнему ждёт единственный `proc.wait` (SPEC
    # 01M6TR3Q3SQSS1ZNGA4T7V39RW, «Не входит»); прогон по запросу снят и
    # итог записан до учёта шага (требование 13).
    executor = RoleRequestExecutor(task_id, role, attempt)
    executor.start()
    try:
        skip, spawn_ctx = _spawn_and_wait(
            conn, task_id, role, log_path, prompt_path, cwd, env, numbered,
            model_id, project, provider, nproc_limit=nproc_limit)
    finally:
        executor.stop()
    if skip is not None:
        return skip
    proc, pump, rc, timed_out, killed_group = spawn_ctx

    spent = _account_step(conn, task_id, role, pump, timed_out, numbered,
                          model_id, provider, t)
    agent_pid = getattr(proc, "pid", None)

    if timed_out:
        return _finish_timeout(conn, task_id, role, numbered, spent,
                               killed_group, agent_pid, watch)

    if rc != 0:
        return _finish_failed(conn, task_id, role, rc, numbered, spent,
                              log_path, watch)

    missing_artifact = _missing_required_artifact(
        role, cwd, task_id, _step_docs_dir(conn, task_id, project), conn=conn)
    if missing_artifact is not None:
        return _finish_missing_artifact(conn, task_id, role,
                                        missing_artifact, cwd, numbered,
                                        spent, watch)

    result = _finish_ok(conn, task_id, role, pump, rc, numbered, spent, watch,
                        journal_fields=journal_fields)
    return result


def _prepare_step(conn, task_id: str, role: str, prompt: str, attempt: int,
                  model_id: str | None, project: str,
                  source: str | None = None, provider=None):
    """Подготовка попытки шага: лог/промпт на диске, окружение и рабочий
    каталог роли (SPEC 01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-2/AC-3) — три из
    пяти исходов SKIPPED (промпт не записан; окружение роли не создано;
    рабочий каталог роли не создан), с прежними текстами возврата и
    записями журнала. Возвращает `(skip, ctx)`: `skip` — то, что
    `run_agent_once` обязан вернуть немедленно (`None` при успехе); `ctx`
    — `(log_path, prompt_path, env, cwd, numbered, journal_fields)` для
    запуска и записи завершения с теми же сведениями исполнителя.

    `source` — источник модели шага (набор задачи, `role_models` либо
    ярус) для записи старта шага; `provider` — выбранный исполнитель
    попытки, `None` — провайдер роли. `project` — проект задачи шага
    (`_step_project`)."""
    numbered = f"попытка {attempt}/{config.AGENT_ATTEMPTS}"
    log_path = agent_log.new_agent_log(task_id, role)
    # Промпт уходит агенту файлом на stdin, а не аргументом командной строки
    # (SPEC T017, требование 4): в argv он упирается в предел ядра, режется
    # по длине и целиком виден в `ps` любому процессу машины. Файл рядом
    # с логом заодно делает шаг воспроизводимым руками — раньше промпт
    # сохранялся только в ветке «CLI не найден» (T011, ревью 1).
    prompt_path = log_path.with_suffix(".prompt.txt")
    try:
        prompt_path.write_text(prompt, encoding="utf-8")
    except OSError as exc:
        store.journal(conn, task_id, role, "agent run SKIPPED",
                      f"промпт не записан в {prompt_path}: {exc}")
        print(f"[{task_id}] промпт шага не записан ({exc}) — шаг не начат")
        return ("skipped", f"промпт не записан: {exc}", None), None

    # Окружение готовится до запуска и без запасного пути: не создался
    # каталог курируемого слоя — шаг не начинается. Тихо откатиться на HOME
    # Оператора было бы молчаливой сменой периметра (ADR-0003 п.14).
    try:
        env = role_env(role, task_id, provider=provider, project=project)
    except OSError as exc:
        store.journal(conn, task_id, role, "agent run SKIPPED",
                      f"каталог окружения роли не создан: {exc}")
        print(f"[{task_id}] окружение роли не подготовлено ({exc}) — "
              f"шаг не начат")
        return (("skipped", f"окружение роли не подготовлено: {exc}", None),
                None)

    # Тот же принцип, что у окружения выше: рабочий каталог roли не создался —
    # шаг не стартует, тихого отката на ROOT нет (ADR-0003 §4).
    try:
        cwd = role_cwd(conn, task_id, project, role=role)
    except OSError as exc:
        store.journal(conn, task_id, role, "agent run SKIPPED",
                      f"рабочий каталог роли не создан: {exc}")
        print(f"[{task_id}] рабочий каталог роли не подготовлен ({exc}) — "
              f"шаг не начат")
        return (("skipped", f"рабочий каталог роли не подготовлен: {exc}",
                 None), None)

    # Отсутствие идентичности — не повод не запускать шаг (агент делает не
    # только коммит), но повод сказать об этом до запуска: иначе Оператор
    # узнает о ней из хвоста лога упавшего `git commit` получасом позже.
    # Полный набор GIT_IDENTITY (author И committer), не только пара
    # GIT_AUTHOR_* (SPEC T034, требование 5, ревью T019): committer-часть
    # молча проходила бы мимо предупреждения, хотя коммит роли одинаково
    # падает с rc=128 без неё («committer identity unknown»).
    absent = [name for _, names in GIT_IDENTITY for name in names
              if not env.get(name)]
    if absent:
        detail = (f"git-идентичность роли не задана ({', '.join(absent)}) — "
                  f"коммит шага упадёт; чинится "
                  f"`git config --global user.name/user.email`")
        store.journal(conn, task_id, role, "agent env WARNING", detail)
        print(f"[{task_id}] ВНИМАНИЕ: {detail}")

    # Отсутствие токена теперь блокирует шаг раньше, в pre-flight
    # `cmd_run` (SPEC T022, требование 2) — до этой точки код не доходит,
    # если токена нет ни в keychain, ни в ambient-окружении.

    print(f"[{task_id}] лог шага: {log_path}  (наблюдать: tail -f {log_path})")
    source_text = (f", роль {role}, источник модели: {source}"
                   if source is not None else "")
    executor = provider if provider is not None else providers.for_role(role)
    fingerprint, cli_version = agent_log.executor_fingerprint(executor.name)
    executor_fields = executor_journal_fields(
        executor.name, model_id, executor.cli_tool().name, cli_version)
    journal_fields = (f"исполнитель: {executor_fields}, "
                      f"окружение: {fingerprint}")
    store.journal(conn, task_id, role, "agent run started",
                  f"{numbered}, model={_model_journal_label(model_id)}"
                  f"{source_text}, "
                  f"лог: {log_path}, промпт: {prompt_path}, "
                  f"{journal_fields}")
    return None, (log_path, prompt_path, env, cwd, numbered, journal_fields)


def _reports_vitest(project: str, task_id: str, conn=None) -> bool:
    """Профиль проекта задачи — компонент `pult-vitest` (SPEC
    01M5ENWTDD8NP9SMPFX3JN08J9, требование 3; у записи из нескольких
    компонентов — компонент задачи, SPEC 01M5JGSAANR1NZYQD4FCSVE48Y);
    профиль не определён — `False`."""
    profile = project_profile.for_task_target(project, task_id, conn).profile
    return profile is not None and \
        profile.report == project_profile.REPORT_VITEST


def _spawn_and_wait(conn, task_id: str, role: str, log_path: Path,
                    prompt_path: Path, cwd: Path, env: dict, numbered: str,
                    model_id: str | None, project: str, provider=None,
                    nproc_limit: int | None = None):
    """Запуск агента и ожидание завершения: открытие промпта, `spawn_
    agent`, перекачка вывода, таймаут и снятие группы процессов (SPEC
    01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-3) — оставшиеся два из пяти исходов
    SKIPPED (промпт не прочитан; claude CLI не найден). Возвращает
    `(skip, ctx)`: `skip` — то, что `run_agent_once` обязан вернуть
    немедленно (`None` при успехе); `ctx` — `(proc, pump, rc, timed_out,
    killed_group)`. `provider` — выбранный исполнитель попытки, `None` —
    провайдер роли; `project` — проект задачи шага (`_step_project`)."""
    if provider is None:
        provider = providers.for_role(role)
    # Открытие файла держится вне `try` вокруг Popen: там ловится
    # FileNotFoundError, и пропавший промпт (ручная уборка `.artel/logs`,
    # внешний tmp-reaper) отчитывался бы Оператору как «claude CLI не найден» —
    # он пошёл бы чинить установку CLI вместо диска.
    try:
        prompt_file = open(prompt_path, encoding="utf-8")
    except OSError as exc:
        store.journal(conn, task_id, role, "agent run SKIPPED",
                      f"промпт не прочитан из {prompt_path}: {exc}")
        print(f"[{task_id}] промпт шага не прочитан ({exc}) — шаг не начат")
        return ("skipped", f"промпт не прочитан: {exc}", None), None

    # Файл открыт только на время запуска: у процесса свой дескриптор,
    # а держать его открытым в оркестраторе незачем.
    from .canary_interruption import ACTIVE
    canary_owner = ACTIVE.get()
    if canary_owner is not None:
        canary_owner.attempt(conn, task_id)
    with prompt_file:
        # Команду шага собирает провайдер РОЛИ этого шага (SPEC
        # 01M2ZNTHSNFYSTF904P6SZTPYF, требование 5): роль здесь уже
        # известна из контекста вызова, а зеро-арг `role_cmd()` знает
        # только провайдера по умолчанию. Модель — параметром метода, а
        # не довеском на стороне runner: флаг `--model` per-role (SPEC
        # 01M2DTT96FS25SHXP0HDTWARQH, требование 3), и его место в
        # списке знает тот же, кто знает остальные флаги. Сам список от
        # этого не меняется: модель по-прежнему в конце argv.
        #
        # Каталог документов задачи — вне рабочей копии кода и открыт
        # роли на запись флагом `--add-dir` (ADR-0021 пп. 2, 7, этап 1):
        # его место в argv (флаг подкоманды у codex) знает провайдер.
        #
        # Проект задачи — тоже параметром: белый список роли задачи
        # внешнего проекта уже, чем у артели (SPEC
        # 01M545EB0A9F191WTDSPCH36GA, требование 5).
        cmd = provider.command(model_id,
                               docs_dir=_step_docs_dir(conn, task_id, project),
                               project=project)
        # Шаг роли длится долго, и его CI/брифы читают origin: недосланное
        # командой — туда до запуска агента (ADR-0021 п.3).
        from . import artifact_branch
        artifact_branch.send_pending()
        # Предел процессов шага (SPEC 01M6KB0FS809DG55K9A20CYKJE,
        # требование 1) — аргументом, только когда он посчитан: прямой
        # вызов попытки без него запускает агента как прежде.
        limit_kwargs = ({"nproc_limit": nproc_limit}
                        if nproc_limit is not None else {})
        store.refuse_review_checkpoint(conn, task_id, "run", role)
        previous_attempt = store.review_attempt_stage(conn, task_id, role)
        try:
            proc = spawn_agent(
                # Промпт — файлом на стандартном входе, им и отдаётся
                # `prompt_file` (см. `role_cmd`, флаги — там).
                cmd,
                cwd=cwd, env=env, text=True, bufsize=1,
                stdin=prompt_file, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, **limit_kwargs,
            )
        except FileNotFoundError:
            if previous_attempt is not None:
                store.review_attempt_stage(conn, task_id, role, restore=previous_attempt)
            # Промпт уже на диске, и это весь смысл ветки: ручной прогон роли
            # делается тем же текстом, из скроллбэка его было бы не скопировать.
            store.journal(conn, task_id, role, "agent run SKIPPED",
                          f"claude CLI не найден, промпт: {prompt_path}")
            print(f"claude CLI не найден. Промпт шага целиком записан в "
                  f"{prompt_path} — запусти роль вручную с ним.")
            return ("skipped", "claude CLI не найден", None), None
        except PermissionError:
            # ОС отклонила создание/exec до выдачи роли; право не потрачено.
            if previous_attempt is not None:
                store.review_attempt_stage(conn, task_id, role, restore=previous_attempt)
            raise
        except BaseException:
            # Неизвестный исход создания нельзя считать доказанным отсутствием
            # процесса: новая сессия должна удержать повтор до диагностики.
            if previous_attempt is not None:
                store.review_attempt_stage(conn, task_id, role, pending_result="spawn_unknown")
            raise
        store.review_attempt_stage(conn, task_id, role, spawned=True)

    # pgid агентного процесса — рядом с существующим pid держателя lease
    # (SPEC 01M1PNBSHR2PMFECMP7C204MF1, AC-2): `spawn_agent` спавнит его
    # лидером собственной сессии (AC-1), поэтому pgid всегда равен его
    # же pid — запрос `os.getpgid` не нужен. Лизы может не быть вовсе
    # (шаг запущен в обход `lease.acquire`, тесты) — `update_lease_pgid`
    # тогда тихо не меняет ни одной строки. `agent_pid` — не всегда `int`:
    # существующие тесты (T005/T007/…) мокают `spawn_agent` фейковым
    # объектом БЕЗ реального OS-процесса (`FakeProc`/`mock.Mock`) — `pid`
    # такого объекта либо отсутствует, либо сам `Mock`, и группу
    # процессов, которой нет, снимать/записывать некуда и незачем
    # (реальный `subprocess.Popen` продакшена таким никогда не бывает).
    agent_pid = getattr(proc, "pid", None)
    if isinstance(agent_pid, int):
        store.update_lease_pgid(conn, task_id, agent_pid)

    # Перекачка в потоке: чтение строк блокируется, пока агент молчит, а
    # таймаут шага должен срабатывать и на замолчавшем агенте.
    # Строки вывода разбирает провайдер РОЛИ шага (SPEC
    # 01M31ZHSA6HMH40C2JTDPQJQNZ, требование 3): лог, трение, токены и
    # стоимость — всё из одного разбора, а формат знает тот, чей CLI
    # его написал.
    # Итоговая строка pytest пишется в журнал из потока насоса — своим
    # соединением: соединение `conn` принадлежит этому потоку, а sqlite
    # не отдаёт его другому (SPEC 01M446X1B7FB8JDMYFP5APWTVE, требование 1).
    # Сводка Vitest — только у задачи с компонентом `pult-vitest` (SPEC
    # 01M5ENWTDD8NP9SMPFX3JN08J9, требование 3): у прочих, в том числе при
    # неопределённом профиле, насос прежний.
    vitest = {}
    if _reports_vitest(project, task_id, conn):
        vitest["on_vitest_summary"] = lambda summary: store.journal(
            store.db(), task_id, role, agent_log.VITEST_RUN_ACTION, summary)
    pump = agent_log.OutputPump(
        proc.stdout, log_path, provider,
        on_pytest_summary=lambda summary: store.journal(
            store.db(), task_id, role, agent_log.PYTEST_RUN_ACTION, summary),
        **vitest)
    pump.start()
    timed_out = False
    killed_group = None
    try:
        # Только ожидание с пределом (SPEC 01M91H9WMPXB3WZBS5F82010E1,
        # требование 4): `proc.wait()` после снятия группы ниже идёт без
        # продления отметки — зависший процесс не выглядит живым без конца.
        with lease.step_heartbeat(task_id):
            rc = proc.wait(timeout=config.AGENT_TIMEOUT_SEC)
    except subprocess.TimeoutExpired:
        if isinstance(agent_pid, int):
            # Группа целиком (AC-3), не только сам процесс — потомок,
            # заведённый ролью (`pytest`/`unittest`), иначе переживает
            # завершение шага и виснет под launchd (инцидент 04.09, SPEC
            # «Контекст»). `agent_pid` — pgid этой же группы (AC-1),
            # запрос `os.getpgid` не нужен.
            if canary_owner is not None:
                if not canary_owner.stop(proc):
                    raise RuntimeError("canary: остановка роли unconfirmed")
            else:
                killed_group = liveness.terminate_process_group(agent_pid)
        else:
            proc.kill()
        rc = proc.proc.wait() if canary_owner is not None else proc.wait()
        timed_out = True
    else:
        if isinstance(agent_pid, int):
            # Обычный исход (SPEC 01M6KB0FS809DG55K9A20CYKJE, требование
            # 5): оставленное ролью в группе шага снимается тем же
            # механизмом, что на таймауте, и ДО `close_pump` — потомок,
            # держащий stdout агента, иначе держал бы перекачку до
            # `PUMP_JOIN_TIMEOUT_SEC`. Пустая группа — без записи.
            if canary_owner is not None:
                if not canary_owner.stop(proc):
                    raise RuntimeError("canary: остановка роли unconfirmed")
                leftover = 0
            else:
                leftover = liveness.terminate_process_group(agent_pid)
            if leftover:
                store.journal(conn, task_id, role, GROUP_LEFTOVER_ACTION,
                              liveness.group_kill_detail(agent_pid, leftover))

    close_pump(conn, task_id, role, pump, proc)
    return None, (proc, pump, rc, timed_out, killed_group)


def _account_step(conn, task_id: str, role: str, pump, timed_out: bool,
                  numbered: str, model_id: str | None, provider=None,
                  t=None) -> str:
    """Учёт шага: трение, стоимость и конверт эпика (SPEC
    01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-3) — без изменения вызовов и их
    порядка. Возвращает `spent` — хвост строки для журналов и печати
    исхода. `provider`/`t` — провайдер модели набора и строка задачи
    (SPEC 01M3YCHS4F08VTV6XX10VF92H3, требование 5): тариф и подпись
    провайдера — модели, на которой шаг шёл."""
    # Трение шага (tasks/T095/SPEC.md, вариант 4б — точка завершения
    # шага, обоснование в tasks/T095/PLAN.md): журналируется сразу по
    # завершении перекачки, независимо от исхода попытки — провалившийся
    # или оборвавшийся шаг тоже тратит вызовы инструментов вхолостую, и
    # это не менее интересное число, чем у успешного. Из ЖИВОГО потока
    # (`pump.friction`), не из персистентного лога: тот несёт рендер, не
    # сырой JSON (см. `agent_log.step_friction`, докстринг).
    store.journal(conn, task_id, role, agent_log.FRICTION_JOURNAL_ACTION,
                  f"{pump.friction:.4f}")
    # Деньги сжигает любая попытка, а не только успешная: провалившаяся стоит
    # столько же, и не учитывать её значило бы обходить потолок ретраями.
    # Финального события потока нет ИМЕННО из-за таймаута или обрыва
    # stdout-пайпа (tasks/T040) — отдельная ветка учёта, без изменений
    # `charge_step` (её сигнатуру напрямую зовут другие тесты, SPEC T040
    # требование 4). Признак обрыва пайпа — тот же `pump.error`, что уже
    # заводит «agent log INCOMPLETE» в `close_pump`; новый способ его
    # обнаружить не заводится.
    # `model=` в «agent cost KNOWN»/«agent cost PARTIAL» (SPEC
    # 01M2DTT96FS25SHXP0HDTWARQH, требование 6) — без правки `spend.py`
    # (вне зоны этой задачи): условие «эта попытка заведёт именно ТУ
    # запись» читается здесь тем же приёмом, что и выбор между веткой
    # `charge_missing_result`/`charge_step` уже ниже, и `numbered`
    # достаётся `spend.py` с довеском ТОЛЬКО когда ветка внутри неё и
    # правда журналирует KNOWN/PARTIAL — иначе «agent cost UNKNOWN»/
    # «agent cost LOST»/«agent cost ESTIMATED» получили бы `model=` по
    # ошибке, хотя требование 6 называет только KNOWN и PARTIAL.
    if pump.cost is None and (timed_out or pump.error is not None):
        cause = "таймаут шага" if timed_out else "обрыв stdout-пайпа"
        numbered_for_cost = (_numbered_with_model(numbered, role, model_id,
                                                  provider)
                             if _cost_partial_expected(role, pump, t)
                             else numbered)
        spent = spend.charge_missing_result(
            conn, task_id, role, numbered_for_cost, cause,
            pump.partial_tokens, pump.saw_usage_event)
    else:
        numbered_for_cost = (_numbered_with_model(numbered, role, model_id,
                                                  provider)
                             if pump.cost and pump.cost.get("tokens_by_type")
                             else numbered)
        # Модель шага уходит в учёт ПАРАМЕТРОМ, а не полем текста
        # `numbered`: им выбирается ветка учёта денег (признак каталога
        # `cost_from_cli`, SPEC 01M31ZHSA6HMH40C2JTDPQJQNZ, требование
        # 4), а `model=` приписывается строке только тогда, когда
        # разбивка токенов есть, — итог запуска без неё остался бы без
        # признака и списался бы ценой, которую каталог объявил
        # недостоверной.
        spent = spend.charge_step(conn, task_id, role, pump.cost,
                                  numbered_for_cost, model_id)
    # Алерт 80 % конверта эпика (SPEC 01M5TBCY7WTN121S136XP2C6SR,
    # требование 5) — тем же общим хвостом после обеих ветвей учёта.
    budget.check_epic_alert(conn, task_id)
    return spent


def _finish_timeout(conn, task_id: str, role: str, numbered: str,
                    spent: str, killed_group, agent_pid, watch=None):
    """Исход «таймаут шага» (SPEC 01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-1) —
    перенесённая без изменений ветка `run_agent_once`. `watch` — снимок
    главной копии на старте шага для сторожа (SPEC
    01M4G8KPP8DVNBCPGCAPSVMAKZ); так же у остальных `_finish_*`."""
    # Чекпоинт — до журнала таймаута, чтобы рестарт, начатый сразу по
    # этой записи, уже видел чистое дерево (SPEC T041, требования 1–4).
    checkpoint.commit_timeout_checkpoint(conn, task_id, role)
    checkpoint.watch_main_copy(conn, task_id, role, watch)
    # «без ретрая» — чтобы читающий журнал не ждал попыток 2 и 3.
    timeout_min = f"{config.AGENT_TIMEOUT_SEC // 60} мин"
    detail = f"{timeout_min}, {numbered} (без ретрая){spent}"
    if killed_group is not None:
        # Только когда группа реально снята (AC-7) — `agent_pid`
        # тестового дубля выше не участвовал в group-kill вовсе.
        detail = f"{detail}; {liveness.group_kill_detail(agent_pid, killed_group)}"
    store.journal(conn, task_id, role, "agent run TIMEOUT", detail)
    # Стоп-кран волны (01M1THKPNZ11DBZAQDMJ33EMJR, требование 3, вторая
    # точка вызова): считает только СЕЙЧАС записанное событие и все
    # прежние в пределах окна — журнал выше уже несёт эту попытку.
    alerts.check_wave_breaker_timeout(conn)
    print(f"[{task_id}] таймаут шага ({timeout_min}) — разберись и "
          f"перезапусти run")
    return "timeout", f"таймаут шага ({timeout_min})", None


def _finish_failed(conn, task_id: str, role: str, rc: int, numbered: str,
                   spent: str, log_path: Path, watch=None):
    """Исход «агент упал» (rc != 0) (SPEC 01M2CN3ZCSZ54TFJGTDCXTDHXD,
    AC-1) — перенесённая без изменений ветка `run_agent_once`."""
    # Чекпоинт — до журнала провала, тем же доводом, что и у таймаута
    # выше (SPEC T074, требование 3 — расширение правила T041: провал
    # по коду возврата тоже аварийное завершение шага, не только
    # таймаут). Сам провал/ретрай/эскалация ниже не меняются.
    checkpoint.commit_abnormal_checkpoint(conn, task_id, role, f"rc={rc}")
    checkpoint.watch_main_copy(conn, task_id, role, watch)
    reason = (f"rc={rc}, {numbered}{spent}; "
              f"хвост {log_path}:\n{agent_log.log_tail(log_path)}")
    store.journal(conn, task_id, role, "agent run FAILED", reason)
    # Эвристики ошибок агента (SPEC T082): классификация по ПОЛНОМУ
    # тексту попытки (не по усечённому хвосту выше) — журналирует
    # сырой текст структурно и заводит алерты классов «обрыв
    # потока»/2, решение о бэкоффе/немедленном отказе — за `cmd_run`.
    failure_class = failure_classification._record_failure_classification(
        conn, task_id, role, numbered,
        failure_classification._attempt_output_text(log_path))
    # Стоп-кран волны (01M1THKPNZ11DBZAQDMJ33EMJR, требование 3, первая
    # точка вызова): без действия для классов вне TRANSIENT_SYSTEM_
    # CLASSES (в т.ч. failure_class=None) — фильтр внутри check_wave_
    # breaker_failure.
    alerts.check_wave_breaker_failure(conn, failure_class)
    # В консоли хвост не повторяем: эти строки Оператор только что видел
    # вживую (перекачка пишет и в stdout, и в лог). В журнале он нужен —
    # `log <id>` читают потом, когда вывода на экране уже нет.
    print(f"[{task_id}] {role}: агент упал (rc={rc}, {numbered}), "
          f"причина в {log_path}")
    return "failed", reason, failure_class


def _finish_missing_artifact(conn, task_id: str, role: str,
                             missing_artifact: str, cwd: Path,
                             numbered: str, spent: str, watch=None):
    """Исход «rc=0, но обязательный артефакт роли не оставлен» (SPEC
    01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-1) — перенесённая без изменений ветка
    `run_agent_once`."""
    # Требование 3: rc=0, но роль не оставила обязательный артефакт в
    # своём рабочем каталоге — тот же класс отказа, что rc != 0 выше
    # (чекпоинт WIP, ретрай/эскалацию решает `cmd_run`), а не штатное
    # «agent run finished» (иначе цикл ретраев съедает попытку и
    # бюджет впустую — оба инцидента 05.09, «Контекст» SPEC).
    checkpoint.commit_abnormal_checkpoint(
        conn, task_id, role, f"без артефакта {missing_artifact}")
    checkpoint.watch_main_copy(conn, task_id, role, watch)
    reason = (f"rc=0, {numbered}{spent}; шаг завершён без артефакта "
              f"{missing_artifact} в рабочем каталоге роли {cwd}")
    store.journal(conn, task_id, role, "agent run FAILED", reason)
    print(f"[{task_id}] {role}: шаг завершён без артефакта "
          f"{missing_artifact} (rc=0, {numbered})")
    return "failed", reason, None


def _finish_ok(conn, task_id: str, role: str, pump, rc: int,
              numbered: str, spent: str, watch=None, *,
              journal_fields: str | None = None):
    """Исход «шаг завершён» (rc=0, обязательный артефакт на месте) (SPEC
    01M2CN3ZCSZ54TFJGTDCXTDHXD, AC-1) — перенесённая без изменений ветка
    `run_agent_once`."""
    if pump.error is not None:
        # Обрыв stdout-пайпа без таймаута (rc=0, но перекачка сама поймала
        # исключение) — тоже аварийное завершение (SPEC T074, требование 3):
        # безусловный `commit_step_artifacts` ниже закоммитил бы тот же WIP
        # сообщением обычного успешного автокоммита, неотличимым от штатного
        # завершения шага (см. `commit_abnormal_checkpoint`, докстринг).
        checkpoint.commit_abnormal_checkpoint(conn, task_id, role, "обрыв потока")
    else:
        # WIP-коммит кода пультом за роль developer, если рабочее дерево
        # вне tasks/<id>/ осталось грязным после обычного успешного шага
        # (SPEC 01M283NC4JJXK7QS68Y9ET8TBK, требования 1-3) — до
        # артефактного автокоммита ниже, тем же порядком, что у трёх
        # аварийных WIP-чекпоинтов (код сначала, перенос tasks/<id>/
        # потом).
        checkpoint.commit_success_checkpoint(conn, task_id, role)
        # Автокоммит — до журнала завершения шага и до advance-логики
        # (SPEC T059, требование 1): роль может не успеть закоммитить свой
        # артефакт, а `advance` уже проверяет чистоту рабочей копии.
        checkpoint.commit_step_artifacts(conn, task_id, role)
    checkpoint.watch_main_copy(conn, task_id, role, watch)
    if journal_fields is None:
        journal_fields = f"окружение: {agent_log.environment_fingerprint()}"
    result_kind, result_digest = (_review_attempt_result(conn, task_id, role)
                                  if pump.error is None else ("unfinished", None))
    store.review_attempt_stage(
        conn, task_id, role, complete=result_kind == "complete",
        pending_result=result_kind if result_kind in {"question", "unreadable"} else None,
        result_digest=result_digest,
        finished_detail=f"rc={rc}, {numbered}{spent}, {journal_fields}")
    print(f"[{task_id}] {role} завершил (rc={rc}{spent}); "
          f"дальше: artel.py advance {task_id}")
    return "ok", "", None


def close_pump(conn, task_id: str, role: str, pump: agent_log.OutputPump,
               proc) -> None:
    """Дожидается перекачки и отмечает в журнале, если лог неполный.

    Join с таймаутом: процесс агента уже мёртв, но EOF на пайпе приходит,
    только когда его закрыли все унаследовавшие — фоновый процесс, оставленный
    агентом, держал бы `run` вечно. Пайп закрываем лишь после успешного join:
    `close()` при живом читателе ждёт лок буфера, то есть меняет одно вечное
    ожидание на другое.
    """
    pump.join(config.PUMP_JOIN_TIMEOUT_SEC)
    if pump.is_alive():
        detail = (f"перекачка не завершилась за "
                  f"{config.PUMP_JOIN_TIMEOUT_SEC} с "
                  f"(пайп держит чужой процесс) — лог неполный")
    elif pump.error is not None:
        proc.stdout.close()
        detail = f"лог не записан: {pump.error}"
    else:
        proc.stdout.close()
        return
    store.journal(conn, task_id, role, "agent log INCOMPLETE", detail)
    print(f"[{task_id}] {detail}")


# ------------------------------------------------ исполнитель запросов роли
#
# Раннер `compose` в процессе роли не исполняется; `plank-run`/`suite-run`
# роли такой задачи пишут запрос в очередь каталога `suite-run`
# (`suite_run`, раздел «запросы роли»), а исполняет его этот процесс пульта,
# пока идёт шаг (SPEC 01M6TR3Q3SQSS1ZNGA4T7V39RW; ADR-0023, пятая поправка).
# От роли берутся только вид прогона и файл задачи: имя проекта Compose, pid
# и прочее из файлов каталога `suite-run` (их пишет роль) не читаются.

REQUEST_POLL_SEC = 0.2
# Запас ожидания выхода дочернего прогона сверх его снятия стенда
# (`config.COMPOSE_TEARDOWN_TIMEOUT_SEC`): выход интерпретатора и `finally`.
REQUEST_TEARDOWN_MARGIN_SEC = 15
REQUEST_ACTOR = "orchestrator"
_PS_ARGS = ("ps", "-a", "--filter", "label=com.docker.compose.project",
            "--format", "{{json .}}")


class RoleRequestExecutor:
    """Исполнитель запросов роли одного шага задачи (требования 8-14).

    `start` — до запуска агента: запросы, уже лежащие в очереди, отказаны
    итогом «без шага роли в полёте» по собственному перечню файлов, затем
    поток берёт новые по одному. `stop` — после выхода агента, до учёта
    шага: идущий прогон снят, оставшимся — «шаг роли завершён». На пустой
    очереди исполнитель не создаёт файлов, не открывает БД и не пишет
    журнал."""

    def __init__(self, task_id: str, role: str, attempt: int):
        self.task_id, self.role, self.attempt = task_id, role, attempt
        self._stop = threading.Event()
        self._thread = None
        self._seen: set[int] = set()

    # --- жизненный цикл
    def start(self) -> None:
        from . import suite_run  # suite_run -> ... -> runner
        try:
            stale = suite_run.pending_requests(self.task_id)
            self._seen.update(stale)
            for number in stale:
                self._finish(number, self._kind_of(number), "отказ",
                             suite_run.REQUEST_NOT_IN_FLIGHT)
        except Exception:  # исполнитель не роняет шаг роли
            traceback.print_exc()
        self._thread = threading.Thread(
            target=self._loop, name=f"role-requests-{self.task_id}",
            daemon=True)
        self._thread.start()

    def stop(self) -> None:
        from . import suite_run  # suite_run -> ... -> runner
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        try:
            for number in suite_run.pending_requests(self.task_id):
                self._finish(number, self._kind_of(number), "не исполнен",
                             suite_run.REQUEST_STEP_OVER)
        except Exception:
            traceback.print_exc()

    def _loop(self) -> None:
        from . import suite_run  # suite_run -> ... -> runner
        while not self._stop.is_set():
            try:
                fresh = [n for n in suite_run.queued_requests(self.task_id)
                         if n not in self._seen]
                if not fresh:
                    self._stop.wait(REQUEST_POLL_SEC)
                    continue
                number = fresh[0]
                self._seen.add(number)
                self._handle(number)
            except Exception:
                traceback.print_exc()
                self._stop.wait(REQUEST_POLL_SEC)

    # --- один запрос
    def _kind_of(self, number: int) -> str:
        from . import suite_run
        data = suite_run.read_request(self.task_id, number)
        kind = data.get("kind") if isinstance(data, dict) else None
        return kind if kind in suite_run.REQUEST_KINDS else "?"

    def _refusal(self, conn, data) -> str:
        """Причина отказа запросу (требование 11); пусто — исполнить."""
        from . import plank_run, suite_run
        if not isinstance(data, dict):
            return "файл запроса не читается как объект JSON"
        extra = sorted(str(key) for key in set(data) - suite_run.REQUEST_KEYS)
        if extra:
            return (f"лишний ключ запроса {', '.join(extra)} — допустимы только "
                    f"{', '.join(sorted(suite_run.REQUEST_KEYS))}")
        missing = sorted(suite_run.REQUEST_KEYS - set(data))
        if missing:
            return f"в запросе нет ключа {', '.join(missing)}"
        kind = data["kind"]
        if kind not in suite_run.REQUEST_KINDS:
            return (f"вид запроса «{kind}» вне допустимых "
                    f"({', '.join(suite_run.REQUEST_KINDS)})")
        if data["task_id"] != self.task_id:
            return (f"запрос чужой задачи {data['task_id']} — шаг ведёт задачу "
                    f"{self.task_id}")
        runner_name = suite_run.task_runner(
            conn, self.task_id, store.task_target(conn, self.task_id))
        if runner_name != targets.PROFILE_RUNNER_COMPOSE:
            shown = runner_name or "не определён"
            return (f"раннер профиля прогона задачи — {shown}, "
                    f"не {targets.PROFILE_RUNNER_COMPOSE}: по "
                    f"запросу роли исполняется только прогон в контейнере")
        if kind == suite_run.MODE_FULL and \
                self.role == config.STATE_ROLE["in_dev"]:
            return (f"вид {kind} (новый полный прогон) запрещён роли "
                    f"{self.role} своего шага")
        file_arg = data["file"]
        if file_arg is None:
            return ""
        if kind != suite_run.KIND_PLANK:
            return f"файл {file_arg} у вида {kind} не допускается"
        if not isinstance(file_arg, str) or not file_arg:
            return f"файл {file_arg!r} — не путь строкой"
        return plank_run.request_file_refusal(conn, self.task_id, file_arg)

    def _handle(self, number: int) -> None:
        from . import suite_lock, suite_run
        data = suite_run.read_request(self.task_id, number)
        conn = store.db()
        try:
            refusal = self._refusal(conn, data)
            if refusal:
                self._finish(number, self._kind_of(number), "отказ", refusal,
                             conn=conn)
                return
            kind, file_arg = data["kind"], data["file"]
            full = kind != suite_run.KIND_PLANK
            if full:
                # Замок полных прогонов — без ожидания (требование 9).
                holder = suite_lock.acquire(self.task_id, number)
                if holder is not None:
                    self._finish(number, kind, "отказ",
                                 f"{suite_run.REQUEST_LOCK_BUSY} "
                                 f"{suite_lock.describe(holder)}", conn=conn)
                    return
            lease_row = store.lease_row(conn, self.task_id)
            session = lease_row["session_id"] if lease_row is not None else "?"
            accepted = (f"принят шагом {session}/{self.attempt}, "
                        f"{store.now()}")
            suite_run.mark_taken(self.task_id, number, accepted)
            self._run_child(conn, number, kind, file_arg, accepted, full)
        finally:
            conn.close()

    def _run_child(self, conn, number: int, kind: str, file_arg,
                   accepted: str, full: bool) -> None:
        from . import suite_lock, suite_run
        log = suite_run.request_log_path(self.task_id, number)
        # Окружение пульта, не роли: дочерний прогон — прогон пульта.
        env = {k: v for k, v in os.environ.items()
               if k != config.ARTEL_ROLE_ENV}
        try:
            with open(log, "wb") as out:
                # Своя группа в той же сессии (требование 13): сигнал конца
                # шага до него доходит, а снимается только эта группа.
                child = subprocess.Popen(
                    [sys.executable, "-c", suite_run.REQUEST_CHILD, kind,
                     self.task_id, str(number), file_arg or ""],
                    cwd=str(config.ROOT), env=env, stdin=subprocess.DEVNULL,
                    stdout=out, stderr=subprocess.STDOUT, process_group=0)
        except OSError as exc:
            if full:
                suite_lock.release()
            self._finish(number, kind, "отказ",
                         f"дочерний прогон не запущен: {exc}", conn=conn,
                         accepted=accepted)
            return
        if full:
            suite_lock.hand(self.task_id, number, child.pid)
        interrupted = self._await(child)
        leftovers = self._down_leftovers(conn, child.pid) if interrupted else ""
        if full:
            self._drop_child_lock(child.pid)
        if interrupted:
            self._finish(number, kind, suite_run.REQUEST_INTERRUPTED,
                         suite_run.REQUEST_INTERRUPTED + leftovers,
                         conn=conn, accepted=accepted)
            return
        output = log.read_bytes().decode("utf-8", errors="replace").rstrip()
        if full:
            result = suite_run._read_json(suite_run._result_path(self.task_id))
            if result is not None and result.get("run") == number:
                green, report = bool(result.get("green")), result.get("report", "")
            else:
                green, report = False, (
                    f"[{self.task_id}] suite-run №{number}: прогон оборван — "
                    f"дочерний прогон вышел с кодом {child.returncode} без "
                    f"отчёта; вывод: {log}")
            self._finish(number, kind, "исполнен, " + ("зелёный" if green
                                                       else "красный"),
                         report, conn=conn, accepted=accepted, green=green)
            return
        code = child.returncode
        self._finish(number, kind, f"исполнен, код выхода {code}", output,
                     conn=conn, accepted=accepted, green=code == 0, code=code)

    def _await(self, child) -> bool:
        """Ждёт дочерний прогон; `True` — шаг кончился раньше, прогон снят."""
        while child.poll() is None:
            if self._stop.wait(REQUEST_POLL_SEC):
                break
        if child.poll() is not None:
            return False
        # SIGTERM дочерний прогон превращает в исключение: `finally`
        # `_compose_report_run` снимает стенд прежним `_compose_teardown`;
        # ждём дольше этого снятия, и только потом снимаем его группу.
        with contextlib.suppress(ProcessLookupError):
            os.kill(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=config.COMPOSE_TEARDOWN_TIMEOUT_SEC
                       + REQUEST_TEARDOWN_MARGIN_SEC)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(child.pid, signal.SIGKILL)
            child.wait()
        return True

    def _down_leftovers(self, conn, child_pid: int) -> str:
        """Запасной путь снятия (требование 13): проекты Compose этой задачи
        с меткой pid своего дочернего прогона (pid — из объекта процесса)
        — явный `down --remove-orphans` без `-v`. Пояснение для итога."""
        from . import acceptance
        docker = acceptance.find_docker()
        if docker is None:
            return "; программа docker не найдена — оставшиеся стенды не проверены"
        profile = acceptance.task_own_profile(conn, self.task_id)
        env = acceptance.compose_env(profile, docker)
        limit = config.COMPOSE_TEARDOWN_TIMEOUT_SEC
        code, out = acceptance.compose_call([docker, *_PS_ARGS], env,
                                            config.ROOT, limit)
        if code != 0:
            return (f"; docker ps не ответил (код {code}) — оставшиеся стенды "
                    f"не проверены")
        prefix = acceptance.compose_project_name(self.task_id, "")
        found = []
        for line in out.splitlines():
            try:
                record = json.loads(line)
            except ValueError:
                continue
            labels = record.get("Labels") if isinstance(record, dict) else None
            if not isinstance(labels, str):
                continue
            pairs = dict(part.split("=", 1) for part in labels.split(",")
                         if "=" in part)
            project = pairs.get("com.docker.compose.project", "")
            if project.startswith(prefix) and project not in found and \
                    pairs.get(acceptance.COMPOSE_RUN_LABELS[0]) == str(child_pid):
                found.append(project)
        notes = []
        for project in found:
            code, _out = acceptance.compose_call(
                [docker, "compose", "--project-name", project, "down",
                 "--remove-orphans"], env, config.ROOT, limit)
            notes.append(f"{project}: down --remove-orphans "
                         f"{'выполнен' if code == 0 else f'код {code}'}")
        return f"; оставшийся стенд снят — {', '.join(notes)}" if notes else ""

    @staticmethod
    def _drop_child_lock(child_pid: int) -> None:
        """Замок, оставшийся за вышедшим дочерним прогоном, снимается."""
        from . import suite_lock
        holder = suite_lock.holder()
        if holder is not None and holder.get("pid") == child_pid:
            suite_lock.hand(holder.get("task_id"), holder.get("run"),
                            os.getpid())
            suite_lock.release()

    def _finish(self, number: int, kind: str, outcome: str, report: str, *,
                conn=None, accepted: str | None = None, green: bool = False,
                code: int | None = None) -> None:
        """Итог запроса и запись журнала (требование 14) — только здесь."""
        from . import suite_run
        reason = report if outcome == "отказ" else ""
        if reason:
            report = f"отказ — {reason}"
        if not report.startswith(f"[{self.task_id}]"):
            report = f"[{self.task_id}] запрос №{number} ({kind}): {report}"
        if accepted:
            report = f"{report}\n{accepted}"
        suite_run.write_request_result(self.task_id, number, {
            "kind": kind, "outcome": outcome, "green": green, "code": code,
            "report": report})
        own = conn is None
        conn = store.db() if own else conn
        try:
            store.journal(conn, self.task_id, REQUEST_ACTOR,
                          suite_run.REQUEST_ACTION,
                          f"{kind}, итог {outcome}"
                          f"{f' — {reason}' if reason else ''} "
                          f"(запрос №{number})")
        finally:
            if own:
                conn.close()


def refresh_review_attempt_result(conn, task_id):
    """Под lease повторить только неудавшееся чтение завершившейся роли."""
    permit = store.review_checkpoint_facts(conn, task_id)["attempt"]
    if not permit or permit.get("pending_result") != "unreadable":
        return
    if not store.review_attempt_basis_current(
            conn, task_id, store.review_checkpoint_facts(conn, task_id)):
        return
    kind, digest = _review_attempt_result(conn, task_id, permit["stage"])
    if kind != "unreadable":
        store.review_attempt_stage(
            conn, task_id, permit["stage"], complete=kind == "complete",
            pending_result=kind, result_digest=digest, resolved_result=True)


def _review_attempt_result(conn, task_id, role):
    """Вопрос требует бесплатного advance, а черновик — продолжения роли."""
    from . import artifacts, yamlmini, artifact_source, artifact_branch
    if store.review_checkpoint_facts(conn, task_id)["attempt"] is None:
        return "unfinished", None
    if role not in {"developer", "reviewer"}:
        return "unfinished", None
    name = "PLAN.md" if role == "developer" else "REVIEW.md"
    branch, foreign = artifact_source.resolve(conn, task_id)
    if foreign:
        text, error = artifact_branch.show(task_id, branch, f"tasks/{task_id}/{name}")
        if error or text is None:
            return "unreadable", None
    else:
        try:
            text = (config.TASKS / task_id / name).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return "unreadable", None
    meta = yamlmini.frontmatter(text) or {}
    if guard.check_content(f"tasks/{task_id}/{name}", text):
        return "unfinished", None
    if role == "reviewer" and artifacts.fresh_verdict_iteration(
            meta, store.get_task(conn, task_id)["reviewed_iter"]) is None:
        return "unfinished", None
    if meta.get("status") == "escalate":
        return "question", hashlib.sha256(text.encode("utf-8")).hexdigest()
    ready = {"ready", "approved"} if role == "developer" else {"approved", "changes_requested"}
    return ("complete" if meta.get("status") in ready else "unfinished"), None
