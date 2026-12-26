"""Переходы автомата: advance по артефактам, approve/reject Оператора.

Обработчики `cmd_advance` по состояниям — `orchestrator/fsm_advance.py`;
тело гейта `merge_gate` (конфликты, ожидание CI, сам merge) —
`orchestrator/fsm_merge_gate.py`; побочные эффекты после merge (карта
кодовой базы, RETRO) — `orchestrator/fsm_postmerge.py`; автогейт
acceptance — `orchestrator/fsm_autogate.py` (T091, декомпозиция
диспетчеров fsm/runner). Здесь остаются диспетчеры (`cmd_advance`,
`cmd_approve`, `cmd_reject`) и узлы, общие для нескольких состояний/
гейтов (сверка свежести ветки, чтения с ветки задачи, guard-отказ).
"""
import hashlib
import json
import re
import subprocess  # шов для tests/test_ac3_ac9_pull_message_fixtures.py:
                    # mock.patch.object(fsm.subprocess, "run", ...) —
                    # сам fsm.py вызовов subprocess не делает (они в pull.py)
import sys
from datetime import datetime, timezone
from functools import partial
from pathlib import Path

# Один список состояний FSM (SPEC 01M5TB6VDVV6AM8DWPGVQE8CDW, требование 11;
# ADR-0028 п. 17): `STATES` — все состояния в порядке показа (борд
# `report`), `TERMINAL_STATES` — окончательные. Прочие модули пакета берут
# значения отсюда, своих перечислений не держат (сторож —
# tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_terminal_literal_guard.py).
#
# Объявлены ДО импортов модулей пакета намеренно: `cleanup`, `watch` и
# другие, импортирующие эти имена на уровне модуля, сами входят в граф
# импортов `fsm` — на круговом импорте они получают частично загруженный
# `fsm`, в котором обе константы уже есть.
STATES = (
    "spec_writing", "spec_audit", "spec_gate", "tests_writing", "in_dev",
    "review", "verifying", "acceptance", "merge_gate", "awaiting_human",
    "escalated", "done", "killed",
)
TERMINAL_STATES = ("done", "killed")
# Ожидание людей проекта (SPEC 01M5XZ9Z68V75VXF5Z66C708T4, требования 5,
# 17): MR вливают люди проекта `target-human`, у состояния нет ни роли, ни
# гейта Оператора; команды Оператора в нём отказывают этой подсказкой.
AWAITING_HUMAN = "awaiting_human"
AWAITING_HUMAN_HINT = "состояние ждёт людей проекта — artel.py mr-sync <id> [--confirm]"

from scripts import guard

from . import (acceptance, appendix_tree, artifact_branch, artifact_source, artifacts, budget, checkpoint, ci,
              config, cycle_hint, fixation, github_adapter, gitcmd, lease,
              merge_after, project_profile, pull, repo_context,
              review, store, workspace, yamlmini)
from .advance_gates import refusal_classes
from .pull import _merge_conflict_note

# Алиас прежнего публичного имени команды `ci-rerun`, переехавшей в
# `orchestrator/ci_rerun.py` (SPEC 01M3H3T8RKTVKTJJYEAGW19BPS,
# требование 3; находка CR-2026-09-26-4). Держится ОДНУ волну — ради
# внешних вызовов, которые ещё адресуют `fsm.cmd_ci_rerun`; снять
# следующей волной, когда все они переведены на новый модуль (диспетчер
# `orchestrator/artel.py` уже зовёт `ci_rerun.cmd_ci_rerun`). Именно
# алиас, а не обёртка: подмена `fsm.cmd_ci_rerun` в тестах обязана быть
# подменой той же функции. Импорт по имени здесь цикла не заводит —
# `ci_rerun.py` знает про `fsm` только отложенно, внутри функций.
from .ci_rerun import cmd_ci_rerun  # noqa: F401

# Буквальная строка «сигналов нет» (ANSWER-2, tasks/01M1KS8K9RXWHX2PW3ZKB0P903,
# AC-12) — снимок секции «Оценка объёма и деление» пустой/отсутствующей,
# не «неизвестно» (NULL остаётся зарезервирован за «снимок не удался/
# задача старше колонки», `report.py` различает эти два случая).
SPLIT_ASSESSMENT_NONE = "сигналов нет"

# Action журнала статуса CI, прочитанного в ветке `verifying` — общий
# текст с `orchestrator/auto.py` (SPEC T086, требование 1):
# `_verifying_poll_note` там ищет среди записей журнала ИМЕННО этот
# action, чтобы различить красный CI от «нет ответа»/«идёт», не опрашивая
# `ci.verifying_status` второй раз за ту же итерацию цикла.
VERIFYING_STATUS_ACTION = "статус CI ветки (verifying)"

# Фиксированный текст action (SPEC 01M2XFSJ1Z7BS6HR69SAT1D81Y, требования
# 1-2, П1 копилки 13.09): эскалация, поднятая СОДЕРЖИМЫМ артефакта роли —
# пометкой `AC-n: escalate` в планке (`fsm_advance.tests_writing`) или
# батчем `QUESTIONS.md` (`fsm_advance.spec_writing`), — метит задачу
# признаком «ответ Оператора должен дойти до роли до следующего
# предварительного advance»: записью журнала сразу ПОСЛЕ `state ->
# escalated`, до возврата Оператора. Без него `auto._pre_advance_step`
# после `approve` перечитывал ту же пометку/тот же батч и повторял уже
# отвеченную эскалацию за 0 секунд, поднимая `answer_baseline` (инцидент
# 13.09). Читает `orchestrator/auto.py::_role_step_since_state_entry` —
# тем же приёмом, что `pull.PULL_CONFLICT_ROLE_STEP_MARKER` для эскалации
# `in_dev` по конфликту подтяжки; значение своё, константа `pull.py` не
# переиспользуется (SPEC «Не входит»). Живёт здесь, а не в
# `fsm_advance.py`: и обе точки записи, и читатель уже импортируют этот
# модуль, обратного импорта не возникает.
ARTIFACT_ESCALATION_ROLE_STEP_MARKER = (
    "эскалация по артефакту роли: ответ Оператора должен дойти до роли "
    "до следующего предварительного advance")

# Метки эскалации «нужен шаг роли» — один перечень на двух читателей:
# анкер рубежа переделки `auto._role_step_since_state_entry` и проверку
# ответа на `approve` из `escalated` (SPEC 01M44ENW1B73Z80PR73HP1C9CG,
# требование 2) — определения не могут разойтись.
ROLE_STEP_REQUIRED_MARKERS = (pull.PULL_CONFLICT_ROLE_STEP_MARKER,
                              ARTIFACT_ESCALATION_ROLE_STEP_MARKER)

# Префикс записей о создании ANSWER — их пишут `answer` (в том числе
# «ANSWER создан: указание Оператора») и `zones-extend`.
ANSWER_CREATED_ACTION_PREFIX = "ANSWER создан"

NO_ANSWER_FLAG = "--no-answer"
# Эпик из поделённого родителя на гейте SPEC (SPEC
# 01M5TBBDFS6DWQY6MS263T1KPY, требование 7).
AS_EPIC_FLAG = "--as-epic"
# Указание Оператора на гейте SPEC (SPEC 01M6KWKZ8GKZZFABDG8QC9RDJF):
# `approve <id> --note <файл>` пишет текст файла записью этого действия,
# читает её `brief.spec_gate_note`. Действие не начинается с `state -> `:
# выборки переходов и гейтов мандатов запись не видят.
SPEC_GATE_NOTE_FLAG = "--note"
SPEC_GATE_NOTE_ACTION = "указание Оператора на гейте SPEC"
# Мерж и запись в main при живом прогоне канарейки (SPEC
# 01M5C6QA6S3RY9PS4H9ZJ58WQ0, требование 6); здесь, а не в `canary`:
# `canary` импортирует этот модуль.
DURING_CANARY_FLAG = "--during-canary"
APPROVE_NO_ANSWER_REFUSED_ACTION = "approve отклонён: нет ANSWER после эскалации"
ESCALATION_CLEARED_WITHOUT_ANSWER_ACTION = "эскалация снята без ответа"

# Признак «Оператор ответил на этот батч QUESTIONS.md и вернул задачу»
# (SPEC 01M4R4JKC28J80Z82TZA62RF2J, требование 1): строка журнала, а не
# колонка БД — схема не меняется. Detail — `sha256=<хэш>; ANSWER-<n>`;
# читает `fsm_advance.spec_writing`, сравнивая хэш только с ПОСЛЕДНЕЙ
# такой строкой задачи.
QUESTIONS_ANSWERED_ACTION = "батч вопросов отвечен"
_QUESTIONS_ANSWERED_DETAIL = re.compile(r"sha256=([0-9a-f]{64}); ANSWER-(\d+)")

# Действия журнала о полном наборе tests/ на `approve` из `acceptance`
# (SPEC 01M3FQ3JVC3DGGM33XCX8TC7ME, требования 6-8): три исхода — прогон
# пропущен (worktree не заведён), набор зелёный, краснота принята
# осознанно. Четвёртый (отказ приёмки) идёт общим для команды действием
# «approve отклонён».
ACCEPTANCE_SUITE_SKIPPED_ACTION = ("полный набор не проверен — worktree "
                                   "не заведён")
ACCEPTANCE_SUITE_GREEN_ACTION = "приёмка: полный набор tests/ зелёный"
ACCEPTANCE_RED_ACCEPTED_ACTION = ("приёмка: красный полный набор tests/ "
                                  "принят осознанно")


def _verifying_elapsed_seconds(updated_at: str) -> float:
    """Секунды с момента входа в `verifying` (SPEC T086, требование 3):
    `updated_at` последнего `set_state -> verifying` пишется с точностью
    до микросекунд (`store.set_state`) — не секундным форматом `store.
    now()` (`liveness._age_seconds` парсит именно его для heartbeat).
    Второй формат разбирается тоже: строка `tasks.updated_at`, оставшаяся
    от завода задачи (`store.insert_task` пишет её через `now()`), не
    успевает смениться `set_state`-переходом там, где тест заводит
    `verifying` в обход самих переходов FSM прямой записью в БД.
    """
    try:
        entered = datetime.strptime(updated_at, "%Y-%m-%d %H:%M:%S.%fZ")
    except ValueError:
        entered = datetime.strptime(updated_at, "%Y-%m-%d %H:%M:%SZ")
    return (datetime.now(timezone.utc) - entered.replace(
        tzinfo=timezone.utc)).total_seconds()


def _maybe_ensure_draft_mr(conn, task_id: str) -> None:
    """Draft MR — побочный эффект каждого входа в `in_dev` (SPEC T079,
    требование 1); идемпотентность несёт `github_adapter.ensure_draft_mr`
    сама (колонка `draft_mr_created`), так что этот узел зовётся
    одинаково с любой из точек входа в `in_dev`, не только с первой.
    """
    t = store.get_task(conn, task_id)
    github_adapter.ensure_draft_mr(conn, task_id, t)


# --- сверка свежести ветки до гейта (SPEC T051) ---------------------------

def _origin_main_source(target_name: str) -> tuple[str, str] | None:
    """(remote, ветка) main конкретного target'а (SPEC
    01M1NBWPKNBXP9ZXXQDJM7AXPJ, требование 5, AC-10, ANSWER-1): источник
    сверки/подтяжки берётся из конфигурации target задачи, не хардкожен
    как `origin` пульта. `None` — запись target'а не читается (файл или
    сама запись не годны): молчаливый откат на литерал `"origin"` был бы
    ОПАСНЕЕ обычной деградации «git не ответил» — сравнил/смержил бы
    задачу внешнего target против совсем другого репозитория (main
    пульта), не «ничего не сделал»; вызывающий код обязан деградировать
    так же, как при неответившем git (AC-8: расхождение/поломка
    конфигурации не имеет права двигать ни сверку, ни merge).

    Адрес и база — из `repo_context.resolve`, единственного места
    разрешения контекста проекта; своего разрешения по имени проекта здесь
    нет (SPEC 01M484RNV3QBDY3B0M16J916ZP, строка 17). У артели это
    `"origin"` и `config.MAIN_BRANCH` без чтения `targets.yaml`, у прочих
    проектов — адрес форджа (`url`) и база (`base`) их записи: протокол git
    одинаково принимает и имя remote, и голый URL вторым аргументом
    `git fetch`/`git merge`.
    """
    ctx = repo_context.resolve(target_name)
    if ctx is None:
        return None
    return ctx.remote, ctx.base


def _origin_main_sha(target_name: str, *, repo: Path | None = None) -> str | None:
    """sha текущего HEAD main конкретного target'а на её удалённом
    источнике (SPEC 01M1NBWPKNBXP9ZXXQDJM7AXPJ, AC-1/AC-2/AC-8/AC-10) —
    своя копия узла `orchestrator/fsm_merge_gate.py::_origin_main_sha`
    (тот же приём дублирования по модулю, что уже несёт `MAP_REL` в
    `orchestrator/pull.py`): `fsm_merge_gate` импортирует `fsm`, обратный
    импорт завёл бы цикл. `_origin_main_sha` там остаётся про main АРТЕЛИ
    конкретно (плотницкий merge Stage0 — только self-target/`operator`
    гейт), эта — про main ЗАДАННОГО target'а (`_origin_main_source`).

    Фетч и чтение результата идут через `gitcmd.fetch_ref_sha` (SPEC
    01M2ARQGY51B99YNP9PY806AN1) — временную приватную ссылку `refs/artel/
    fetch/<pid>-<uuid>`, БЕЗ обращения к общему `FETCH_HEAD` репозитория
    (до этой задачи здесь стоял голый `git fetch` + `rev-parse
    FETCH_HEAD` — общий на репозиторий/worktree файл, который
    параллельный шаг другой задачи мог переписать между двумя этими
    вызовами, инцидент 12.09 07:15Z). `git fetch` пишет только в
    объектную базу и саму приватную ссылку (удаляемую сразу после
    чтения), никогда в локальный `refs/heads/<MAIN_BRANCH>` — ни рабочее
    дерево, ни HEAD `config.ROOT`, ни зафиксированный там пин не задеты
    (AC-8). `None` — git не ответил на fetch или на `rev-parse`, либо
    конфигурация target'а не читается (`_origin_main_source`) — тот же
    вырожденный случай, что у остальных примитивов оркестратора: сверка
    ниже деградирует на «ничего не делать».

    `repo` (SPEC 01M1R5B33CC7E6BZK085XV3ZCX, требование 3, AC-4) — клон
    контекста target'а, когда target ≠ self: весь git-трафик
    `fetch_ref_sha` идёт ТАМ (`gitcmd.in_repo`), не в `config.ROOT` —
    ветки внешнего target в `config.ROOT` нет вовсе. Remote — литеральное
    имя `"origin"` (не `remote` из `_origin_main_source`, которая для
    внешнего target несёт адрес форджа, не настроенный в клоне git
    remote): клон внешнего target несёт свой `origin` по тому же
    соглашению, что и `config.ROOT` пульта (`orchestrator/repo_context.py`
    докстринг). `repo=None` (по умолчанию, self) — прежнее поведение
    байт-в-байт, включая `remote` из `_origin_main_source` (там уже
    литерал `"origin"` для self).
    """
    source = _origin_main_source(target_name)
    if source is None:
        return None
    remote, branch = source
    effective_remote = "origin" if repo is not None else remote
    sha, _ = gitcmd.fetch_ref_sha(effective_remote, branch, repo=repo)
    return sha or None


def _pull_main_or_escalate(conn, task_id: str, t, state: str,
                           run_plank: bool = True, *,
                           operator_pull: bool = False,
                           merge_main: bool = True) -> str:
    """Сверка свежести ветки задачи на входе в гейт (SPEC T051, требования
    1-7, 10; ADR-0006 п.2; переведена на origin — SPEC
    01M1NBWPKNBXP9ZXXQDJM7AXPJ, AC-1..AC-4/AC-8) и, начиная с T053
    требование 5, ВНУТРИ окна `merge_gate` под мьютексом merge — один и
    тот же узел для всех трёх точек сверки (`in_dev -> review`,
    `acceptance -> merge_gate`, `merge_gate -> done`).

    Вычисление исхода (сверка `base`/`behind` против origin, `git merge`,
    авторазрешение конфликта карты, детализация неразрешённого конфликта,
    WIP-чекпоинт, материализация и прогон приёмочной планки) — целиком
    `orchestrator/pull.py::evaluate` (роадмап §3, фаза R, R3): эта функция
    остаётся точкой входа с прежней сигнатурой/контрактом возврата,
    переводя исход `pull.evaluate` (`Fresh`/`Pulled`/`Conflict`/`Refused`)
    в прежние строки `"fresh"`/`"pulled"`/`"escalated"`/`"refused"` —
    записи журнала/эскалации для каждого исхода несёт сам `pull.py`.

    `_origin_main_source`/`_origin_main_sha` (сверка свежести против
    origin target'а задачи, не локального `config.MAIN_BRANCH` — см. их
    докстринги) и `_read_foreign_branch_text_or_refuse` (чтение SPEC.md —
    документа другой роли — с ветки) передаются в
    `pull.evaluate` ПАРАМЕТРАМИ, не импортом `fsm` тем модулем: так
    `mock.patch.object(fsm, "_origin_main_sha", ...)` (существующие
    тесты, AC-5) продолжает долетать до реального `git merge` — патч
    меняет ИМЕННО то имя, которое эта функция передаёт дальше как
    значение, вычисленное в момент вызова.

    Возврат — один из четырёх исходов, контракт которых не меняется этой
    задачей (AC-2): `"escalated"`/`"refused"`/`"fresh"`/`"pulled"` — их
    семантика (когда состояние меняется, что означает каждый) описана в
    `orchestrator/pull.py` докстринге `evaluate`/классов исходов.

    `repo_path` (SPEC 01M1R5B33CC7E6BZK085XV3ZCX, требование 3, AC-4;
    SPEC 01M42PENCS26D0656X8FR7DFA7, требование 2): клон проекта задачи
    (`orchestrator/repo_context.py`) для любого проекта, включая артель;
    merge подтяжки — в рабочей копии задачи этого клона. `origin_main_sha`
    передаётся замыканием,
    связанным с ТЕМ ЖЕ `repo_path` — весь git-трафик `gitcmd.fetch_ref_sha`
    внутри него идёт в тот же клон, не в `config.ROOT`.

    `run_plank=False` — четвёртая точка, перед шагом разработчика (SPEC
    01M443BPQEA9ZMJ3R50THNB1MF, требование 6): тот же узел без прогона
    планки после слияния (см. `pull.evaluate`).

    `operator_pull=True` — команда Оператора `pull-main` (SPEC
    01M4PMR5EVFK4KQDPWB1KEGM7V, `orchestrator/pull_main.py`): см.
    `pull.evaluate`. Только на этом пути возможен пятый исход
    `"unavailable"` — сверка свежести не дала ответа; прежние вызыватели
    его не получают.

    `merge_main=False` — переход `in_dev -> verifying` проекта с
    `freshness: rebase` (SPEC 01M5WDB7JY0VJGHVKCABA2QC5T, требование 10):
    чекпоинт без `git merge`, см. `pull.evaluate`.
    """
    ctx = repo_context.resolve(t["target"] or config.DEFAULT_TARGET)
    repo_path = repo_context.path_or_none(ctx)
    # Флаг передаётся, только когда он отличен от умолчания: прочие
    # вызовы узла остаются прежними байт в байт.
    extra = {} if merge_main else {"merge_main": False}
    outcome = pull.evaluate(
        conn, task_id, t, state,
        origin_main_source=_origin_main_source,
        origin_main_sha=lambda name: _origin_main_sha(name, repo=repo_path),
        read_branch_text_or_refuse=_read_foreign_branch_text_or_refuse,
        repo_path=repo_path, run_plank=run_plank, operator_pull=operator_pull,
        **extra)
    if isinstance(outcome, pull.Unavailable):
        store.journal(conn, task_id, "fsm", pull.UNAVAILABLE_ACTION,
                      outcome.reason)
        print(f"[{task_id}] {pull.UNAVAILABLE_ACTION}: {outcome.reason}")
        return "unavailable"
    if isinstance(outcome, pull.Fresh):
        return "fresh"
    if isinstance(outcome, pull.Pulled):
        return "pulled"
    if isinstance(outcome, pull.Refused):
        return "refused"
    return "escalated"


def guard_refuses(conn, task_id: str, path: Path, text: str | None = None) -> bool:
    """Прогон guard по артефакту-условию перехода; True — переход отменён.

    Структуру артефакта проверяет код на самом переходе, а не роль по
    договорённости и не CI задним числом (SPEC T017, требование 5): задачу
    двигают статусы артефактов, значит артефакт со сломанной структурой
    двигать её не должен. Отказ — журнал, названный файл и все причины
    списком: разбирать его будет Оператор, и трейсбека ему тут не надо.

    `text` — уже прочитанное содержимое (с ВЕТКИ задачи при чужом чекауте
    рабочей копии, SPEC T031) вместо чтения `path` с диска; `None` (по
    умолчанию) — прежнее поведение, `guard.check(path)`.
    """
    errors = guard.check(path) if text is None else guard.check_content(str(path), text)
    if not errors:
        return False
    store.journal(conn, task_id, "fsm", "переход отклонён guard'ом",
                  "; ".join(errors))
    print(f"[{task_id}] переход отклонён: {path.name} не проходит guard")
    for error in errors:
        print(f"  - {error}")
    print(f"  дальше: почини артефакт и повтори artel.py advance {task_id}")
    return True


def _uncommitted_step_result_refuses(conn, task_id: str) -> bool:
    """Отказ по незакоммиченному результату шага после отказа git на
    коммите пульта; True — переход отменён (SPEC
    01M3VFYP4RXBY0BG8D3A0B18HD, требования 3-4). Только догфуд — target
    сверяет вызывающий.

    Общая для `_dirty_refuses` (`spec_writing`/`review`/`in_dev`) и выхода
    из `tests_writing` (`_tests_writing_ac_state`): отказ git у test_author
    оставляет его долгоживущие файлы вне кодовой ветки, и требование 4
    («срабатывает требование 3») держит задачу на месте и там.
    """
    uncommitted = checkpoint.pult_commit_failed_paths(conn, task_id)
    if uncommitted is None or uncommitted:
        paths = (", ".join(uncommitted) if uncommitted
                 else "git не ответил на статус worktree")
        detail = (f"результат шага не закоммичен в кодовую ветку: git отказал "
                  f"коммиту пульта (запись журнала «"
                  f"{checkpoint.PULT_COMMIT_GIT_FAILED_ACTION}»), в worktree "
                  f"остались {paths}; устрани причину отказа git и повтори "
                  f"шаг роли либо закоммить результат вручную, затем advance")
        store.journal(conn, task_id, "fsm",
                      "переход отклонён: результат шага не закоммичен", detail)
        print(f"[{task_id}] переход отклонён: {detail}")
        return True
    return False


def _dirty_refuses(conn, task_id: str, target: str, artifact_name: str) -> bool:
    """Отказ по грязной копии артефакта-условия перехода; True — переход
    отменён (SPEC T033, требование 1 — симметрия с `approve`).

    Та же сверка, что и `confirm_fixation` у `approve`: `fixation.read()`,
    не `fix()` — проверка не имеет права коммитить чужой WIP как побочный
    эффект сравнения (REVIEW.md T021, замечание 1 итерации 2). `current`
    пустой (git не ответил, коммитов ещё нет) — сверять не с чем, тот же
    вырожденный случай, на котором `confirm_fixation` пропускает дальше;
    старые (не-git) песочницы `advance` продолжают работать без изменений.

    У задачи любого проекта есть рабочая копия кода (этап 2, ADR-0021
    п.2), поэтому сверка одна для всех проектов (SPEC
    01M484RNV3QBDY3B0M16J916ZP, строка 12); документы задачи — в ссылке
    `refs/artifacts/<id>` её проекта, чистоту которой даёт
    `fixation.read`.

    Код результата шага коммитит пульт (`checkpoint.commit_success_
    checkpoint`), не роль (SPEC 01M3VFYP4RXBY0BG8D3A0B18HD, требование 3):
    после отказа git на этом коммите незакоммиченный код worktree —
    отказ перехода с названием результата шага и отсылкой к записи
    журнала об отказе git, а не к долгу роли коммитить.
    """
    if _uncommitted_step_result_refuses(conn, task_id):
        return True
    current, clean = fixation.read(task_id, target)
    if not current or clean:
        return False
    detail = (f"{artifact_name} не закоммичен — результат шага остался в "
              f"рабочей копии артефактов незакоммиченным; разбери её "
              f"(git status) и повтори advance")
    store.journal(conn, task_id, "fsm",
                  "переход отклонён: рабочая копия артефактов грязная", detail)
    print(f"[{task_id}] переход отклонён: {detail}")
    return True


def _read_branch_text_or_refuse(conn, task_id: str, branch: str,
                                rel_name: str) -> str | None:
    """Текст `tasks/<id>/<rel_name>` С ВЕТКИ задачи; `None` — дерево на
    чужой ветке, а файл там не прочитан — отказ уже журналирован и
    напечатан (SPEC T031, T047: общий узел для мест, где отсутствие
    файла на ветке — не легитимное «ещё не готово», а именованный отказ,
    прецедент — прежнее инлайн-чтение PLAN.md в `in_dev`).

    Звать только когда `gitcmd.on_foreign_branch(branch)` истинно — сама
    функция это не проверяет, только читает и оформляет отказ.

    Только для артефакта роли ТЕКУЩЕГО состояния (SPEC
    01M446WEVJXARR5CDED8RE9CCR, требование 5.4): его отсутствие на ветке
    чинит сама роль. Документ другой роли — `_read_foreign_branch_text_or_
    refuse`.
    """
    text, reason = artifact_branch.show(task_id, branch,
                                        f"tasks/{task_id}/{rel_name}")
    if text is None:
        detail = (f"дерево не на ветке задачи {branch} — {rel_name} "
                  f"ветки не прочитан ({reason})")
        store.journal(conn, task_id, "fsm",
                      refusal_classes.TREE_NOT_ON_BRANCH_REFUSAL_ACTION, detail)
        print(f"[{task_id}] переход отклонён: {detail}")
    return text


def _branch_unread_refusal(conn, task_id: str, detail: str) -> None:
    """Отказ «git не ответил на ветку документов / чужой документ не
    прочитан» — класс «чинит Оператор» (SPEC 01M446WEVJXARR5CDED8RE9CCR,
    требование 5.4): роль текущего состояния его не починит."""
    store.journal(conn, task_id, "fsm",
                  refusal_classes.BRANCH_UNREAD_REFUSAL_ACTION, detail)
    print(f"[{task_id}] переход отклонён: {detail}")


def _read_foreign_branch_text_or_refuse(conn, task_id: str, branch: str,
                                        rel_name: str) -> str | None:
    """Текст `tasks/<id>/<rel_name>` — документа ДРУГОЙ роли (SPEC.md в
    `tests_writing`, в подтяжке main и при поиске планки на выходе
    `in_dev`) — с ветки; `None` — не прочитан, отказ уже журналирован и
    напечатан действием класса «чинит Оператор» (требование 5.4)."""
    text, reason = artifact_branch.show(task_id, branch,
                                        f"tasks/{task_id}/{rel_name}")
    if text is None:
        _branch_unread_refusal(
            conn, task_id, f"{rel_name} не прочитан с ветки документов "
                           f"{branch} ({reason})")
    return text


def _snapshot_split_assessment(conn, task_id: str, t) -> None:
    """Заполняет `diff_bytes`/`split_assessment` на входе в `merge_gate`
    (tasks/01M1KS8K9RXWHX2PW3ZKB0P903, требование 6; ANSWER-1, ANSWER-2)
    — материал для калибровки порогов `artel report`, не условие
    перехода: сбой git по любой из двух колонок оставляет её NULL и НЕ
    отказывает переходу (в отличие от `fsm_advance._capacity_gate_
    refuses`, которая именно отказывает на том же diff).

    Diff — у задачи любого проекта, в клоне её проекта
    (`repo_context.resolve`, SPEC 01M484RNV3QBDY3B0M16J916ZP, строка 23):
    база — база проекта, ветка задачи живёт в его клоне. Контекст не
    разрешён — колонка остаётся NULL, как при сбое git. Секция «Оценка
    объёма и деление» читается с АРТЕФАКТНОЙ ветки —
    `tasks/<id>/` живёт только там (A7, `artifact_source.resolve`),
    независимо от target.
    """
    ctx = repo_context.resolve(store.task_target(conn, task_id))
    if ctx is not None:
        diff, _, reason = review.git_diff_part(ctx.base, t["branch"],
                                               repo=ctx.path)
        if not reason:
            store.update_task(conn, task_id, diff_bytes=len(diff.encode("utf-8")))

    branch, _ = artifact_source.resolve(conn, task_id)
    spec_text, _ = artifact_branch.show(task_id, branch,
                                        f"tasks/{task_id}/SPEC.md")
    if spec_text is not None:
        body = guard.section_body(spec_text, "Оценка объёма и деление").strip()
        store.update_task(conn, task_id,
                          split_assessment=body or SPLIT_ASSESSMENT_NONE)


def _print_spec_gate_calibration_hint(conn, task_id: str, budget_usd: float,
                                      meta: dict, spec_text: str) -> None:
    """Печатает ориентир калибровки и действующий `budget_usd` рядом со
    строкой «дальше:» гейта SPEC и, при занижении больше чем на треть,
    предупреждение + запись в журнал (SPEC 01M1TQ11K4WJZD7ZE3MR0J4ZK4,
    требование 3, AC-9/AC-10). Не отказывает и не меняет потолок
    (AC-11) — только печатает и, при срабатывании, журналирует.
    """
    ac_count = len(guard.AC_ITEM.findall(
        guard.section_body(spec_text, "Критерии приёмки")))
    zone_files = budget.count_zone_paths(meta.get("zones"))
    orientir = budget.recommended_budget_usd(ac_count, zone_files)
    print(f"[{task_id}] калибровка: ориентир ~${orientir:.2f} "
         f"({ac_count} AC-n, {zone_files} файлов zones) — действующий "
         f"потолок ${budget_usd:.2f}")
    warning = budget.calibration_warning(budget_usd, orientir)
    if warning is not None:
        store.journal(conn, task_id, "fsm", "калибровка бюджета", warning)
        print(f"[{task_id}] ВНИМАНИЕ: {warning}")


def _answer_file_count(conn, task_id: str, tdir: Path) -> int | None:
    """Число `ANSWER-*.md` задачи — с ВЕТКИ-ИСТОЧНИКА `tasks/<id>/`
    (`artifact_source.resolve`, SPEC T031/T047/T094 требование 10, тот же
    приём, что и остальные чтения этого файла в модуле), если она чужая
    рабочей копии пульта, иначе с диска. `None` — git не ответил на чужой
    ветке (нельзя посчитать — не значит «ноль», вызывающий код решает,
    как трактовать).

    Считает файлы, не разбирает номер `n`: гейту возврата (`_cmd_approve`)
    достаточно знать, что число ANSWER-файлов ВЫРОСЛО относительно
    зафиксированного на эскалации снимка (`answer_baseline`), не какой
    именно номер у нового файла.
    """
    branch, foreign = artifact_source.resolve(conn, task_id)
    if foreign:
        paths = artifact_branch.ls_tree(task_id, branch, f"tasks/{task_id}")
        if paths is None:
            return None
        return sum(1 for p in paths
                  if Path(p).name.startswith("ANSWER-")
                  and Path(p).name.endswith(".md"))
    return len(list(tdir.glob("ANSWER-*.md")))


def _answer_baseline_or_refuse(conn, task_id: str, tdir: Path) -> int | None:
    """Снимок числа ANSWER-*.md на момент эскалации — тем же приёмом
    отказа, что `_read_branch_text_or_refuse` (SPEC T031, T047): `None`
    от `_answer_file_count` — git не ответил на чужой ветке, а не «файлов
    ноль» — молчаливое схлопывание в `or 0` замаскировало бы именно тот
    класс сбоя, от которого рядом стоящий код (`q_paths is None` и
    остальные ветки этого модуля) отказывает громко (REVIEW T075
    итерация 1, замечание minor). Возврат `None` — отказ уже
    журналирован и напечатан, переход обязан не эскалировать в этот
    момент, а не эскалировать с недостоверным `baseline=0`."""
    count = _answer_file_count(conn, task_id, tdir)
    if count is None:
        branch, _ = artifact_source.resolve(conn, task_id)
        _branch_unread_refusal(
            conn, task_id, f"git не ответил на перечисление ветки документов "
                           f"{branch} — число ANSWER-*.md не посчитано, "
                           f"эскалация отложена")
    return count


def _questions_batch_sha256(text: str) -> str:
    """Хэш батча `QUESTIONS.md` — sha256 его текста в UTF-8; одна функция
    для ветки документов и диска (SPEC 01M4R4JKC28J80Z82TZA62RF2J,
    требование 4): ни время изменения файла, ни sha объекта git в нём не
    участвуют."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _latest_answer_number(conn, task_id: str) -> int | None:
    """Наибольший `n` среди `ANSWER-*.md` задачи — тем же источником, что
    `_answer_file_count` (ветка документов; диск — только при
    `foreign=False`), разбор номера — как `brief._latest_answer_rel`.
    `None` — номера нет или git не ответил."""
    branch, foreign = artifact_source.resolve(conn, task_id)
    if foreign:
        paths = artifact_branch.ls_tree(task_id, branch, f"tasks/{task_id}")
        if paths is None:
            return None
        names = [Path(p).name for p in paths]
    else:
        names = [p.name for p in (config.TASKS / task_id).glob("ANSWER-*.md")]
    numbers = [int(name[len("ANSWER-"):-len(".md")]) for name in names
               if name.startswith("ANSWER-") and name.endswith(".md")
               and name[len("ANSWER-"):-len(".md")].isdigit()]
    return max(numbers) if numbers else None


def _questions_text(conn, task_id: str) -> str | None:
    """Текст `QUESTIONS.md` тем же источником, что в
    `fsm_advance.spec_writing`; `None` — файла нет или он не прочитан.
    Без записи отказа в журнал: на `approve` непрочитанный батч только
    лишает задачу признака, возврат идёт как прежде (требование 2)."""
    branch, foreign = artifact_source.resolve(conn, task_id)
    if foreign:
        text, _ = artifact_branch.show(task_id, branch,
                                       f"tasks/{task_id}/QUESTIONS.md")
        return text
    path = config.TASKS / task_id / "QUESTIONS.md"
    if not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _mark_questions_answered(conn, task_id: str) -> None:
    """Строка `QUESTIONS_ANSWERED_ACTION` на `approve` из эскалации по
    батчу, уже прошедшего сверку числа ANSWER (требования 1-3). Нет батча,
    не прочитан он или номер ANSWER не найден — признака нет."""
    text = _questions_text(conn, task_id)
    if text is None:
        print(f"[{task_id}] QUESTIONS.md не прочитан — батч не признан "
              f"отвеченным, следующий advance эскалирует его снова")
        return
    number = _latest_answer_number(conn, task_id)
    if number is None:
        return
    store.journal(conn, task_id, "operator", QUESTIONS_ANSWERED_ACTION,
                  f"sha256={_questions_batch_sha256(text)}; ANSWER-{number}")


def _last_questions_answered(conn, task_id: str) -> tuple[str, int] | None:
    """(хэш, номер ANSWER) ПОСЛЕДНЕЙ строки `QUESTIONS_ANSWERED_ACTION`
    задачи; `None` — строки нет или её detail не разобран. Более ранние
    строки не участвуют: возврат к тексту старого отвеченного батча —
    новый вопрос (требование 5)."""
    rows = [row for row in store.task_steps(conn, task_id)
            if row["action"] == QUESTIONS_ANSWERED_ACTION]
    if not rows:
        return None
    match = _QUESTIONS_ANSWERED_DETAIL.fullmatch(rows[-1]["detail"] or "")
    if match is None:
        return None
    return match.group(1), int(match.group(2))


def _tests_writing_ac_state(conn, task_id: str, branch: str, tdir: Path,
                            long_lived_sources: list[str] = ()
                            ) -> tuple[set, dict, list[str]] | None:
    """(тестировано, пометки, ошибки трассируемости) на выходе из
    `tests_writing`; `None` — переход отклонён (уже журналирован).

    Рабочее дерево точно на чужой ветке (`gitcmd.on_foreign_branch`, SPEC
    T031, AC-3) — SPEC.md и acceptance_tests/ читаются с ВЕТКИ задачи
    (`git show`/`git ls-tree`), не с рабочей копии; иначе — прежний путь
    через диск (`guard.scan_acceptance_tests`/`acceptance_traceability_errors`),
    не тронутый T031: оба пути считают одним и тем же ядром
    (`guard.scan_ac_content`/`traceability_errors_from_content`), так что
    результат не расходится по источнику файлов, только по тому, где их
    искать.

    `errors` несёт ошибки трассируемости AC (T023), ошибки маркера
    красноты (`guard.redness_marker_errors_from_files`/`scan_redness_markers`,
    SPEC T064) и ошибки образца формата идентификатора задачи
    (`guard.id_format_sample_errors`/`scan_id_format_samples`, SPEC
    01M1H186VEVG6NF40YKH1338MD) — единственное место, где все три проверки
    подключены к выходу именно из `tests_writing`: задача, чьё состояние
    это состояние уже прошло, сюда больше не попадает (обратная
    совместимость T064, требование 4, — структурно, через
    однонаправленность FSM).

    `long_lived_sources` — тексты долгоживущих файлов `tests/` кодовой
    ветки ЭТОЙ задачи (файлы с её префиксом, SPEC 01M3N3Z1ZHTGMSQZ4SNRYNJ2SJ,
    требование 5, Р3): их методы `test_ac<n>_…` покрывают критерии; прочие
    файлы `tests/`, в том числе одноимённые методы смерженных задач, — нет.
    Элемент — текст (разбор Python) либо пара (путь, текст) у профиля из
    шаблона `long_lived`: `it('AC-<n>: …')` файла с меткой по правилу планки
    (SPEC 01M5AA5TS90RDJ2AFXB882WTPD, требование 7).

    Первым — сверка незакоммиченного результата шага (SPEC
    01M3VFYP4RXBY0BG8D3A0B18HD, требование 4): после отказа git на коммите
    пульта долгоживущие файлы test_author лежат в worktree, а не на
    кодовой ветке, откуда их читает `long_lived_sources`, — считать по
    ветке покрытие AC значило бы пропустить задачу в `in_dev` мимо лока
    либо отказать с ложной причиной «не все критерии покрыты».
    """
    if _uncommitted_step_result_refuses(conn, task_id):
        return None
    # Правило планки проекта (SPEC 01M59KMPG2ZMK10V556VZVQD65, требования
    # 2-3, 7): отказ построения — отказ перехода, чинит Оператор
    # `targets.yaml`. Пути ветки фильтруются только методами правила:
    # сторож предпроверки сверяет функции guard этого тела с `preflight`.
    rule = project_profile.plank_rule(store.task_target(conn, task_id))
    if rule.refusal:
        store.journal(conn, task_id, "fsm", project_profile.REFUSAL_ACTION,
                      rule.refusal)
        print(f"[{task_id}] переход отклонён: {rule.refusal}")
        return None
    extra_tested, extra_markers = guard.scan_ac_content(list(long_lived_sources),
                                                        rule=rule)
    if not artifact_branch.on_foreign_rev(task_id, branch):
        tested, markers = guard.scan_acceptance_tests(tdir, rule=rule)
        tested = tested | extra_tested
        markers = {**extra_markers, **markers}
        errors = guard.acceptance_traceability_errors(tdir, long_lived_sources,
                                                      rule=rule)
        errors = errors + guard.scan_redness_markers(tdir, rule=rule)
        errors = errors + guard.scan_id_format_samples(tdir, rule=rule)
        return tested, markers, errors

    spec_rel = f"tasks/{task_id}/SPEC.md"
    tests_rel = f"tasks/{task_id}/acceptance_tests"
    spec_text, spec_reason = artifact_branch.show(task_id, branch, spec_rel)
    paths = artifact_branch.ls_tree(task_id, branch, tests_rel)
    if spec_text is None or paths is None:
        # SPEC.md — документ analyst, перечисление `acceptance_tests/` —
        # ответ git: ни то, ни другое test_author не чинит (SPEC
        # 01M446WEVJXARR5CDED8RE9CCR, требование 5.4).
        reason = (f"SPEC.md не прочитан ({spec_reason})" if spec_text is None
                  else "git не ответил на перечисление acceptance_tests/")
        _branch_unread_refusal(
            conn, task_id, f"ветка документов {branch}: {reason}, "
                           f"трассируемость AC не проверена")
        return None

    sources: list = []
    redness_files: list[tuple[str, str]] = []
    id_format_files: list[tuple[str, str]] = []
    for p in paths:
        # У правила-умолчания — прежняя область: все `.py` ссылки.
        rel = p[len(tests_rel) + 1:]
        if not (p.endswith(".py") if rule.is_default else rule.owns(rel)):
            continue
        text, _ = artifact_branch.show(task_id, branch, p)
        if text is None:
            continue
        id_format_files.append((p, text))
        if rule.is_default:
            sources.append(text)
            if Path(p).name.startswith("test_"):
                redness_files.append((p, text))
        elif rule.is_test(rel):
            sources.append((p, text))
            redness_files.append((p, text))
    meta = yamlmini.frontmatter(spec_text) or {}
    tested, markers = guard.scan_ac_content(sources, rule=rule)
    tested = tested | extra_tested
    markers = {**extra_markers, **markers}
    errors = guard.traceability_errors_from_content(spec_text, meta, tested,
                                                     markers, rule=rule)
    errors = errors + guard.redness_marker_errors_from_files(redness_files,
                                                             rule=rule)
    errors = errors + guard.id_format_sample_errors(id_format_files)
    return tested, markers, errors


def cmd_advance(task_id: str, session_id: str | None = None) -> bool:
    """Единственная точка движения FSM: читает статусы артефактов.

    Возврат `True` — переход отклонён именно `guard_refuses()` (структура
    артефакта-условия сломана); `False` — любой другой исход, включая
    успешное продвижение и отказ по другой причине (артефакт не ready,
    грязная копия, вердикт не свежий и т.п., а также отказ по чужому
    живому lease — SPEC T044, требование 2). Различение нужно циклу
    `auto` (SPEC T034, требование 2): отказ guard'ом — гейт, на котором
    цикл обязан остановиться, а не звать `cmd_run` заново для того же
    состояния.

    Отказ по lease печатается и возвращает `False`, не бросает исключение
    (в отличие от остальных шести мутирующих команд, `sys.exit`): `advance`
    уже возвращает исход значением, а не исключением, во всех остальных
    ветках — новый способ отказа не должен становиться единственным,
    который `auto` не умеет поймать.

    Префикс -> полный id (SPEC T094, требование 3, AC-3) резолвится ЗДЕСЬ,
    до lease/путей на диске — иначе `advance <префикс>` строил `tdir` из
    несуществующего каталога и ложно отказывал переход (REVIEW T094
    итерация 1, замечание 1: живой репро — `cmd_advance` с уникальным
    префиксом печатал «PLAN.md не ready» на задаче с реально готовым
    PLAN.md).
    """
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    return bool(lease.run_locked(
        conn, task_id, session_id,
        lambda sid: _advance_with_refixation(conn, task_id),
        on_refusal="print"))


def _advance_with_refixation(conn, task_id: str) -> bool:
    """`_cmd_advance` + перефиксация sha на пути отклонённого перехода
    (SPEC T076, требования 1-5): переход отклонён (guard/условие не
    пройдено), задача осталась в исходном состоянии, а голова ветки
    сдвинулась ТОЛЬКО коммитами собственного шага задачи (роль легитимно
    коммитила артефакты внутри шага, T069/T073) — фиксация подтягивается
    на текущую голову тем же итогом, каким её обновил бы успешный
    переход, без эскалации «инцидент целостности» на следующем старте
    шага.

    Успешный переход (состояние сменилось) уже перефиксировал sha сам
    через `store.set_state` -> `record_fixation` — здесь нечего делать
    (требование 5, проверка `state` замыкает функцию раньше сравнения
    sha). Посторонний коммит вне окна шага, класс «грязная копия»
    (голова не сдвинулась вовсе) — `fixation.read()` не изменился или
    `refixate_after_rejected_transition` вернула `False` — фиксация
    остаётся прежней, `check_integrity` эскалирует как и раньше
    (требования 3-4).
    """
    t_before = store.get_task(conn, task_id)
    state_before = t_before["state"]
    entry_sha = t_before["fixed_sha"]
    result = _cmd_advance(conn, task_id)
    if entry_sha and store.get_task(conn, task_id)["state"] == state_before:
        target = store.task_target(conn, task_id)
        current, _clean = fixation.read(task_id, target)
        if current and current != entry_sha:
            fixation.refixate_after_rejected_transition(
                conn, task_id, target, entry_sha, current)
    return result


def _cmd_advance(conn, task_id: str) -> bool:
    from . import runner
    store.refuse_review_checkpoint(conn, task_id, "advance")
    runner.refresh_review_attempt_result(conn, task_id)
    t = store.get_task(conn, task_id)
    state = t["state"]
    tdir = config.TASKS / task_id
    target = store.task_target(conn, task_id)

    # Обработчик на состояние (SPEC T091): каждое состояние — своя
    # функция в orchestrator/fsm_advance.py, отсюда только выбор.
    # Импорт внутри функции, не на уровне модуля (тем же приёмом, что
    # `runner._cmd_run` уже применяет к `doctor`, ADR-0003 3ж): fsm.py
    # несёт узлы, общие для advance/approve/merge_gate, поэтому не
    # должен статически зависеть от модулей, которые сами зависят от
    # него.
    from . import fsm_advance
    handler = {
        "spec_writing": fsm_advance.spec_writing,
        "spec_audit": fsm_advance.spec_audit,
        "review": fsm_advance.review,
        "verifying": fsm_advance.verifying,
        "tests_writing": fsm_advance.tests_writing,
        "in_dev": fsm_advance.in_dev,
    }.get(state)
    if handler is None:
        print(f"[{task_id}] состояние {state} двигается через approve/reject/run")
        return False
    return handler(conn, task_id, t, tdir, target, state)


# Состояния, на входе в approve которых требуется подтверждённый sha
# (SPEC T021, требование 4): именно те 4 ветки, которые ниже что-то
# подтверждают, а не просто отвечают «нечего подтверждать».
APPROVE_NEEDS_SHA = ("spec_gate", "acceptance", "merge_gate", "escalated")

# Минимальная длина префикса sha, принимаемого `approve` вместо полного
# значения (SPEC «approve: полный sha в подсказках», требование 2; SPEC
# «Не входит» — фиксированная величина, не предмет настройки в этой
# задаче). Тот же порядок приёма, что и уникальный префикс id задач
# (T094, `store.resolve_task_id`), но сверяется с ОДНИМ эталоном —
# зафиксированным sha ЭТОЙ задачи, не поиском среди множества
# кандидатов: «уникальный» здесь про отсечение случайных опечаток
# короткой длиной, не про отсутствие коллизий.
APPROVE_SHA_PREFIX_MIN = 8


def confirm_fixation(conn, task_id: str, sha: str | None) -> bool:
    """True — approve может продолжить; False — отклонено (не запрос sha).

    Живьём пересчитывает состояние через `fixation.read()`, а не читает
    `tasks.fixed_sha` напрямую для сравнения с САМИМ СОБОЙ — но именно
    `tasks.fixed_sha` служит эталоном сверки на ветке `sha is None`
    (SPEC 01M1SHJX22EMEP4AJ9FFJJ09DC, требование 1): approve обязан
    сверяться с ТЕКУЩИМ состоянием (ADR-0003 п.15, «сверка на каждом
    следующем гейте... = сравнение sha + чистота рабочей копии»), а не
    заново набранным Оператором значением. `read()`, не `fix()`
    (REVIEW.md T021, замечание 1 итерации 2): approve — точка ПРОВЕРКИ,
    не фиксации, и не имеет права коммитить незакоммиченный WIP чужой
    задачи того же target как побочный эффект сравнения — легитимный
    коммит перехода случится позже, в `store.set_state` → `fix()`, если
    сверка сошлась.

    Фиксации нет (`current == ""` — git не ответил, песочница без
    репозитория) — сверять не с чем: approve ведёт себя как до T021
    (требование 3, критерий 3).

    `sha is None` (SPEC 01M1SHJX22EMEP4AJ9FFJJ09DC, требования 1-2,
    AC-1..AC-3): живой `current`/`clean` сверяются с `tasks.fixed_sha` —
    совпало и чисто → `True` без печати запроса sha (переход, который
    сделает вызывающий код, сам зафиксирует и зажурналирует этот sha
    через `store.set_state` → `record_fixation`, отдельного журнала
    здесь для этого не нужно); разошлось или грязно → именованный отказ
    с ОБОИМИ sha (живым и зафиксированным) — мягкий `return False`, НЕ
    `sys.exit`: единственный существующий (ADR-0002) тест на эту ветку,
    `tests/test_git_fixation.py::ExternalApproveDoesNotCommitOthersWorkInProgressTest.
    test_approve_without_sha_does_not_commit_another_tasks_wip`, ждёт
    именно мягкого возврата, не исключения.

    `sha` передан явно — прежняя семантика T021 байт-в-байт (SPEC
    требование 2, AC-4): сверяется с ЖИВЫМ `current` (не с
    `tasks.fixed_sha`), отказ — `sys.exit`, тем же стилем, что и отказ
    merge по красному CI ниже. Короче `APPROVE_SHA_PREFIX_MIN` —
    именованный отказ про минимальную длину, ДО сравнения (SPEC T021
    требование 3, AC-4): короткий отрезок совпал бы с зафиксированным
    почти всегда случайно, отличить опечатку от намеренного префикса
    нечем. От `APPROVE_SHA_PREFIX_MIN` и длиннее — `current.startswith
    (sha)` принимает как полный sha (совпадает с собой целиком), так и
    любой его префикс той же длины (SPEC T021 требование 2, AC-2); не
    префикс — прежний отказ «не совпадает» с печатью зафиксированного
    sha (SPEC T021 требование 3, AC-3), байт-в-байт как до этой задачи.
    """
    target = store.task_target(conn, task_id)
    current, clean = fixation.read(task_id, target)
    if not current:
        return True
    if sha is None:
        fixed = store.get_task(conn, task_id)["fixed_sha"] or ""
        if fixed and current == fixed and clean:
            print(f"[{task_id}] approve: живой sha совпадает с "
                  f"зафиксированным {current} — переход подтверждён "
                  f"механикой")
            return True
        reason = (f"живой sha {current} расходится с зафиксированным "
                  f"{fixed or '(нет)'}" if current != fixed else
                  f"грязная копия артефактов при sha {current}")
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        print(f"[{task_id}] approve отклонён: {reason}")
        # Живой sha (`current`), не зафиксированный (`fixed`, REVIEW.md
        # 01M1SHJX22EMEP4AJ9FFJJ09DC итерация 1, R1-F2): явный путь ниже
        # (`matches = current.startswith(sha)`) сравнивает переданный sha
        # с ЖИВЫМ, значит и подсказанная команда обязана называть живой
        # sha — подсказка `fixed` детерминированно проваливалась бы
        # повторно на той же сверке. В ветке «грязная копия» current ==
        # fixed, подстановка не меняется.
        print(f"  перепроверь артефакты и повтори: artel.py approve "
              f"{task_id} {current}")
        return False
    if len(sha) < APPROVE_SHA_PREFIX_MIN:
        reason = (f"sha {sha!r} короче минимальной длины "
                  f"{APPROVE_SHA_PREFIX_MIN} символов — approve принимает "
                  f"полный sha или его уникальный префикс от "
                  f"{APPROVE_SHA_PREFIX_MIN} символов")
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        sys.exit(f"[{task_id}] approve отклонён: {reason}")
    matches = current.startswith(sha)
    if not matches or not clean:
        reason = (f"sha {sha} не совпадает с зафиксированным {current}"
                  if not matches else
                  f"грязная копия артефактов при sha {current}")
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        sys.exit(f"[{task_id}] approve отклонён: {reason}")
    return True


def cmd_approve(task_id: str, sha: str | None = None,
               session_id: str | None = None,
               accept_red: str | None = None,
               fixes_main: str | None = None,
               no_answer: str | None = None,
               fresh_suite: bool = False,
               accept_audit_fail: str | None = None,
               during_canary: str | None = None,
               as_epic: bool = False,
               note: str | None = None,
               review_once: str | None = None) -> None:
    """Берёт lease задачи перед работой (SPEC T044, требование 2).

    Префикс -> полный id (SPEC T094, требование 3, AC-3) резолвится ЗДЕСЬ,
    до lease/CAS (REVIEW T094 итерация 1, замечание 1).

    `accept_red` (SPEC 01M3FQ3JVC3DGGM33XCX8TC7ME, требование 8) —
    основание флага `approve <id> --accept-red "<основание>"`: осознанное
    принятие не-зелёного полного набора tests/ на приёмке. `None` (флага
    нет) — не-зелёный набор отказывает приёмке; сам флаг разбирает
    диспетчер (`orchestrator/artel.py`), здесь он только доезжает до
    обработчика состояния `acceptance`.

    `fixes_main` (SPEC 01M3SF7DPFGEZ7VYEGGXGTX49E, AC-5) — основание флага
    `approve <id> <sha> --fixes-main "<основание>"`: снимает сверку
    красного CI main на гейте мержа для этой задачи и этого вызова;
    доезжает только до обработчика `merge_gate`.

    `no_answer` (SPEC 01M44ENW1B73Z80PR73HP1C9CG, требования 3, 5) —
    основание флага `approve <id> --no-answer "<основание>"`: снимает
    эскалацию «нужен шаг роли» без ANSWER после неё; допустим только в
    `escalated`.

    `accept_audit_fail` (SPEC 01M4MQAGRWMWR0GFDM9086P3TD, требование 16) —
    основание флага `approve <id> [sha] --accept-audit-fail "<основание>"`:
    принятие последнего вердикта `fail` аудита SPEC Оператором; допустим
    только на `spec_gate`.

    Форму обоих оснований проверяет диспетчер (SPEC
    01M92NG6FTM7C8RTYMY12TZZMH, требование 4): здесь — только истинность
    значения, основание доезжает до записи журнала как есть.

    `during_canary` (SPEC 01M5C6QA6S3RY9PS4H9ZJ58WQ0, требование 6) —
    основание флага `approve <id> [sha] --during-canary "<основание>"`:
    мерж при живом прогоне канарейки набора по умолчанию; допустим только
    на `merge_gate`.

    `as_epic` (SPEC 01M5TBBDFS6DWQY6MS263T1KPY, требование 7) — флаг
    `approve <id> [sha] --as-epic`: эпик из поделённого родителя на гейте
    SPEC. Отказы флага — до `lease.run_locked` и без записей.

    `note` (SPEC 01M6KWKZ8GKZZFABDG8QC9RDJF, требования 1-4) — файл флага
    `approve <id> --note <файл>`: указание Оператора на гейте SPEC для
    test_author и ревьювера. Отказы флага — до lease без записей и
    повторно под lease; без флага `_cmd_approve` зовётся прежним вызовом."""
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    as_epic_goal = _as_epic_goal(conn, task_id) if as_epic else None
    note_text = (_spec_gate_note_text(conn, task_id, note)
                 if note is not None else None)
    extra = {} if review_once is None else {"review_once": review_once}
    lease.run_locked(
        conn, task_id, session_id,
        lambda sid: (_cmd_approve(conn, task_id, sha, sid, accept_red,
                                  fixes_main, no_answer, fresh_suite,
                                  accept_audit_fail, during_canary,
                                  as_epic_goal, **extra)
                     if note_text is None else
                     _cmd_approve(conn, task_id, sha, sid, accept_red,
                                  fixes_main, no_answer, fresh_suite,
                                  accept_audit_fail, during_canary,
                                  as_epic_goal, note_text=note_text, **extra)))


def _spec_gate_note_state_refusal(t) -> str:
    return (f"флаг {SPEC_GATE_NOTE_FLAG} допустим только в состоянии "
            f"spec_gate, задача в {t['state']}")


def _spec_gate_note_text(conn, task_id: str, note_file: str) -> str:
    """Текст файла указания `approve --note` — либо отказ до lease без
    единой записи (SPEC 01M6KWKZ8GKZZFABDG8QC9RDJF, требования 1-4):
    задача не на гейте SPEC; файл не прочитан, крупнее
    `config.CONTEXT_FILE_MAX_BYTES` байт или пуст после `strip()`; в нём
    строка мандата или заголовок файла решения; `approve` поведёт задачу
    не в `tests_writing`."""
    t = store.get_task(conn, task_id)
    if t["state"] != "spec_gate":
        sys.exit(f"[{task_id}] approve отклонён: "
                 f"{_spec_gate_note_state_refusal(t)}")
    path = Path(note_file)
    try:
        # Предел — по байтам файла: `read_text` сворачивает CRLF в LF, и
        # длина прочитанного текста меньше размера файла.
        size = len(path.read_bytes())
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        sys.exit(f"[{task_id}] approve отклонён: флаг {SPEC_GATE_NOTE_FLAG}: "
                 f"файл указания {note_file} не прочитан ({exc})")
    if size > config.CONTEXT_FILE_MAX_BYTES:
        sys.exit(f"[{task_id}] approve отклонён: флаг {SPEC_GATE_NOTE_FLAG}: "
                 f"файл указания {note_file} — {size} байт, больше предела "
                 f"{config.CONTEXT_FILE_MAX_BYTES}")
    if not text.strip():
        sys.exit(f"[{task_id}] approve отклонён: флаг {SPEC_GATE_NOTE_FLAG}: "
                 f"файл указания {note_file} пуст")
    reason = (_spec_gate_note_content_refusal(task_id, text)
              or _spec_gate_note_path_refusal(conn, task_id))
    if reason:
        sys.exit(f"[{task_id}] approve отклонён: флаг {SPEC_GATE_NOTE_FLAG}: "
                 f"{reason}")
    return text


def _spec_gate_note_content_refusal(task_id: str, text: str) -> str:
    """Почему текст не принят указанием: строка мандата (подсказка — по
    виду маркера) или заголовок файла решения; пустая строка — принят.
    `answer._has_mandate_lines` не импортируется: `answer` импортирует
    этот модуль."""
    from . import spec_gate_decision
    from .advance_gates import mandate
    test_markers = (mandate.TEST_WEAKENING_MANDATE_MARKER,
                    mandate.TEST_ID_MANDATE_MARKER)
    for line in text.splitlines():
        for marker in mandate.MANDATE_MARKERS:
            if mandate.line_elements(line, marker) is None:
                continue
            if marker in test_markers:
                return (f"строка мандата тестов «{marker}» — мандат подаётся "
                        f"файлом ответа: artel.py answer {task_id} <файл>")
            return (f"строка мандата «{marker}» — зоны и зависимости мержа "
                    f"задаются полями SPEC и подаются возвратом SPEC: "
                    f"artel.py reject {task_id} …")
    if spec_gate_decision.starts_with_header(text):
        return (f"файл начинается заголовком файла решения — он подаётся "
                f"возвратом: artel.py reject {task_id} --decision <файл>")
    return ""


def _spec_gate_note_path_refusal(conn, task_id: str) -> str:
    """Почему `approve` поведёт задачу не в `tests_writing` — те же
    условия, что ветви обработчика `_approve_spec_gate` (деление,
    `skip_tests`, SPEC без AC-разметки); пустая строка — поведёт. SPEC
    читается напрямую, как в `_as_epic_goal`: узел
    `_read_branch_text_or_refuse` свой отказ журналирует."""
    branch, _foreign = artifact_source.resolve(conn, task_id)
    text, reason = artifact_branch.show(task_id, branch,
                                        f"tasks/{task_id}/SPEC.md")
    if text is None:
        return f"SPEC не прочитан ({reason})"
    meta = yamlmini.frontmatter(text) or {}
    if guard.parse_division_subsections(text):
        return ("SPEC несёт деление — approve заведёт части, а не "
                "tests_writing; указанию некого ждать")
    if meta.get("skip_tests"):
        return ("SPEC несёт skip_tests — approve уведёт задачу в in_dev "
                "мимо tests_writing")
    if not guard.requires_ac_markup(meta):
        return ("SPEC без AC-разметки — approve уведёт задачу в in_dev "
                "мимо tests_writing")
    return ""


def _as_epic_state_refusal(t) -> str:
    if t["state"] != "spec_gate":
        return (f"флаг {AS_EPIC_FLAG} допустим только в состоянии spec_gate, "
                f"задача в {t['state']}")
    return f"флаг {AS_EPIC_FLAG}: задача уже в эпике {t['epic_id']}"


def _as_epic_goal(conn, task_id: str) -> str:
    """Цель эпика `--as-epic` — первый абзац «Контекст» SPEC родителя —
    либо отказ до lease без единой записи (требование 7): задача не на
    гейте SPEC или уже в эпике, SPEC не прочитан, деления нет. SPEC
    читается напрямую, не узлом гейта `_read_branch_text_or_refuse`: тот
    свой отказ журналирует."""
    t = store.get_task(conn, task_id)
    if t["state"] != "spec_gate" or t["epic_id"]:
        sys.exit(f"[{task_id}] approve отклонён: {_as_epic_state_refusal(t)}")
    branch, _foreign = artifact_source.resolve(conn, task_id)
    text, reason = artifact_branch.show(task_id, branch,
                                        f"tasks/{task_id}/SPEC.md")
    if text is None:
        sys.exit(f"[{task_id}] approve отклонён: флаг {AS_EPIC_FLAG}: SPEC "
                 f"родителя не прочитан ({reason})")
    if not guard.parse_division_subsections(text):
        sys.exit(f"[{task_id}] approve отклонён: флаг {AS_EPIC_FLAG}: у задачи "
                 f"нет деления — в SPEC нет секции «## Деление» с частями")
    context = guard.section_body(text, "Контекст").strip()
    paragraphs = [p.strip() for p in re.split(r"\n[ \t]*\n", context)
                  if p.strip()]
    return paragraphs[0] if paragraphs else t["title"]


def _division_check(conn, task_id: str, t, subsections: list) -> tuple:
    """(порядок частей `merge_after.DivisionOrder`, рамки частей,
    [(id части, ветка части)], причина отказа) заявки на деление — до
    первой записи `approve` (SPEC 01M5TB6VDVV6AM8DWPGVQE8CDW, требования 5,
    6, 9). Рамка перепроверяется здесь, а не только guard'ом на входе в
    гейт: SPEC мог быть поправлен уже на гейте.

    Имена веток частей по шаблону проекта (SPEC 01M5WDB7F14SQ30QVWJY2XYBG2,
    требование 2) — здесь же, последними: id частей выдаются до проверки, и
    части заводятся именно с ними."""
    from . import catalog
    frames, reasons = [], []
    for number, sub in enumerate(subsections, 1):
        value, refused = guard.division_frame(sub["budget"])
        frames.append(value)
        if refused:
            reasons.append(f"часть {number} «{sub['title']}»: Рамка: {refused}")
    order, order_reasons = merge_after.division_order(
        conn, task_id, t["target"] or config.DEFAULT_TARGET,
        [(sub["title"], sub["order"]) for sub in subsections])
    reasons += order_reasons
    parts = []
    if not reasons:
        parts, branch_reason = catalog.division_branches(
            conn, t["target"] or config.DEFAULT_TARGET,
            [sub["title"] for sub in subsections])
        if branch_reason:
            reasons.append(branch_reason)
    if reasons:
        return None, None, None, "деление: " + "; ".join(reasons)
    return order, frames, parts, ""


def _spawn_division_subtasks(conn, task_id: str, t, state: str,
                             subsections: list, order, frames: list,
                             as_epic_goal: str | None = None,
                             parts: list | None = None) -> None:
    """Заводит по одной подзадаче на каждый подраздел секции «## Деление»
    (01M1SHJZCE0Y4DXAAWQ2W585A7, требования 2-3, AC-5/AC-6/AC-11) и
    переводит родителя в `killed` — единственное терминальное
    непродолжаемое состояние FSM, подходящее по смыслу «поделена»
    (`orchestrator/config.py::AUTO_STOP`, требование 2 SPEC) — с признаком
    `closed_as='divided'`, отличающим деление от `kill` (SPEC
    01M5TB6VDVV6AM8DWPGVQE8CDW, требование 1). Зависящие от родителя задачи
    переходят на часть, которая мержится последней по графу частей
    (`merge_after.replace_divided`, SPEC 01M4JC58GZFHZ4PZHW254P22M2).

    `order`/`frames` — уже проверенные `_division_check` порядок и рамки.
    `merge_after` частей пишется после заведения ВСЕХ частей: «после
    части N» может ссылаться на часть с бо́льшим номером (требование 4).

    Ленивый импорт `catalog` — тем же приёмом, что `_approve_merge_gate`
    выше зовёт `fsm_merge_gate`: `catalog.py` не импортирует `fsm.py` на
    уровне модуля, цикла нет, но локальный импорт держит связку явной
    только там, где она нужна.

    Части наследуют эпик родителя (SPEC 01M5TBBDFS6DWQY6MS263T1KPY,
    требование 7); `as_epic_goal` — `approve --as-epic`: эпик заводится
    здесь, перед частями, — только вместе с ними, мягкий отказ гейта сюда
    не доходит.

    `parts` — (id, ветка) каждой части, проверенные `_division_check`;
    None — id и ветки выдаёт `spawn_subtask` (шаблон по умолчанию).
    """
    from . import catalog, epics
    epic_id = t["epic_id"]
    if as_epic_goal is not None:
        epic_id = epics.create_from_division(
            conn, task_id, t["title"], t["target"] or config.DEFAULT_TARGET,
            as_epic_goal)
    parts = parts or [(None, None)] * len(subsections)
    new_ids = [catalog.spawn_subtask(task_id, t["title"], sub["title"],
                                     sub["body_raw"], target=t["target"],
                                     epic_id=epic_id, task_id=part_id,
                                     branch=branch)
              for sub, (part_id, branch) in zip(subsections, parts)]
    for part_id, own in zip(new_ids, order.deps):
        merge_after.record_declared(
            conn, part_id,
            [new_ids[d] if isinstance(d, int) else d for d in own])
    for number, (part_id, frame) in enumerate(zip(new_ids, frames), 1):
        if frame is not None:
            budget.apply_division_frame(conn, part_id, frame, task_id, number)
    if order.loose:
        loose = ", ".join(
            f"часть {n} «{subsections[n - 1]['title']}» ({new_ids[n - 1]})"
            for n in order.loose)
        print(f"[{task_id}] ВНИМАНИЕ: «Порядок:» без «после» — части не ждут "
              f"мержа соседних частей: {loose}")
    ids_text = ", ".join(new_ids)
    store.set_state(conn, task_id, "killed", "operator",
                    expected_state=state,
                    detail=f"{store.DIVIDED_DETAIL_PREFIX} {ids_text}")
    store.update_task(conn, task_id, closed_as=store.CLOSED_AS_DIVIDED)
    merge_after.replace_divided(conn, task_id, new_ids[order.successor])
    _cleanup_divided_parent(conn, task_id, t["branch"])


def _cleanup_divided_parent(conn, task_id: str, branch: str) -> None:
    """Убирает хвосты поделённого родителя тем же узлом, что и kill
    (01M3EM7EFQ4X4CAYMNG35P9D7Y, требования 1-3): worktree, каталог
    артефактов и кодовая ветка — одной записью «уборка» в журнале.

    `cleanup.cleanup_killed_task`, а НЕ полный `cleanup._cmd_kill`: тот по
    дороге зовёт `_publish_snapshot_if_pending` -> `snapshot.publish_and_
    cleanup`, который удаляет ЛОКАЛЬНУЮ артефактную ветку задачи
    (`artifact_branch.drop`), а требование 3 велит оставить артефактную
    ветку родителя и её SPEC.md с разделом «## Деление», из которого
    нарезаны части, нетронутыми. Переход в `killed` и снятие lease
    `_cmd_kill` здесь тоже не нужны: первое уже сделал вызыватель, второго
    не требуется — lease держит сам `approve` (`cmd_approve` ->
    `lease.run_locked`).

    Сбой уборки не может отменить деление (требование 2): подзадачи к
    этому моменту уже заведены, и исключение, поднятое наружу, оставило бы
    approve упавшим на полпути — родитель в `killed`, подзадачи есть,
    Оператор видит трейс вместо гейта. Поэтому `except Exception`
    намеренно широкий: причина целиком уходит записью «уборка» в журнал
    родителя и в вывод approve. Штатные отказы git исключениями не
    являются вовсе — `cleanup_killed_task` превращает их в строки
    «оставлено/не удалено» внутри своей же записи журнала.
    """
    from . import cleanup
    try:
        cleanup.cleanup_killed_task(conn, task_id, branch)
    except Exception as exc:  # noqa: BLE001 — см. докстринг, требование 2
        note = f"уборка поделённого родителя не доведена: {exc!r}"
        store.journal(conn, task_id, "orchestrator", "уборка", note)
        print(f"  {note}")


def _disk_spec_text(task_id: str) -> str:
    """Текст SPEC.md задачи с диска; нечитаемый — пустой (раздела
    обоснования тогда нет)."""
    try:
        return (config.TASKS / task_id / "SPEC.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _main_head_for_declaration(repo: Path) -> str:
    """sha головы main репозитория задачи: `origin/<main>`, если такая
    ссылка есть (её же берёт база сравнения `gitcmd.diff_base`), иначе
    локальный `<main>`; пустая строка — git не ответил."""
    return (gitcmd.branch_head_sha(f"refs/remotes/origin/{config.MAIN_BRANCH}",
                                   repo=repo)
            or gitcmd.branch_head_sha(config.MAIN_BRANCH, repo=repo))


def _behavior_change_declaration(task_id: str, t, spec_text: str) -> tuple:
    """(текст записи «объявлена смена поведения тестов», причина отказа
    approve) по разделу SPEC «Меняемое поведение» (SPEC
    01M45FJD46BX45VHC36S4VS9QN, требование 3). Раздела нет, задача
    канареечная или не артели (`repo_context.is_artel`) — `("", "")`: ни
    сверки, ни записи. Перевод сверки на внешние проекты — вне SPEC
    01M484RNV3QBDY3B0M16J916ZP (строка 29: граница части 1 этапа 3).

    Каждый названный метод обязан существовать в голове main репозитория
    задачи под этим квалифицированным именем (`guard.
    qualified_test_methods`); нет файла, нет метода или git молчит — мягкий
    отказ с именем метода либо причиной. Затем каждая пара «было → стало»
    сверяется с кодом метода и его помощников первого уровня там же
    (`guard.behavior_change_refusals`, SPEC 01M4NZ5KT0PX0RYWTSTN1XEFS5,
    требование 5): смена вида, не литерал, контейнер, «было» не из кода —
    тот же мягкий отказ. Текст записи — строки раздела как
    есть, по одной на метод: узел неослабления разбирает их тем же
    `guard.parse_behavior_change_line`."""
    if t["is_canary"] or not repo_context.is_artel(t):
        return "", ""
    items, errors = guard.behavior_change_items(spec_text)
    if errors:
        return "", "; ".join(errors)
    if not items:
        return "", ""
    repo = workspace.task_repo(task_id)
    head = _main_head_for_declaration(repo)
    if not head:
        return "", (f"раздел «{guard.BEHAVIOR_CHANGE_SECTION}»: git не ответил "
                    f"на голову {config.MAIN_BRANCH} репозитория задачи "
                    f"({repo}) — сверить названные методы не с чем")
    missing, sources = [], {}
    for item in items:
        text, why = gitcmd.show(head, item.path, repo=repo)
        if text is None:
            missing.append(f"{item.address} — файла нет в "
                           f"{config.MAIN_BRANCH} ({why})")
        elif item.name not in guard.qualified_test_methods(text):
            missing.append(f"{item.address} — метода нет в "
                           f"{config.MAIN_BRANCH}")
        sources[item.path] = text
    if missing:
        return "", (f"раздел «{guard.BEHAVIOR_CHANGE_SECTION}» называет "
                    f"методы, которых нет в голове {config.MAIN_BRANCH} "
                    f"{head[:12]}: {'; '.join(missing)}")
    # Пары сверяются с кодом той же головы main (SPEC
    # 01M4NZ5KT0PX0RYWTSTN1XEFS5, требование 5): помощники из других модулей
    # `tests/` читаются оттуда же. Непрочитанный модуль помощника — «модуля
    # нет», его литералов не видно, и пара получает отказ, а не проход.
    modules = guard.TestModules(
        lambda path: sources[path] if path in sources
        else gitcmd.show(head, path, repo=repo)[0])
    refusals = []
    for item in items:
        literals = guard.method_literal_keys(sources[item.path], item.path,
                                             item.name, modules) or set()
        refusals += guard.behavior_change_refusals(item, literals)
    if refusals:
        return "", (f"раздел «{guard.BEHAVIOR_CHANGE_SECTION}» не сверился с "
                    f"головой {config.MAIN_BRANCH} {head[:12]}: "
                    f"{'; '.join(refusals)}")
    return "\n".join(item.line for item in items), ""


def _replaced_tests_declaration(conn, task_id: str, t, spec_text: str) -> tuple:
    """(деталь записи «утверждены заменяемые тесты» или `None` — записи
    нет, причина отказа approve) по разделу SPEC «Заменяемые тесты» (SPEC
    01M5GXZK2WTZ89AXQ7QY2RJD9R, требование 2). Канареечная задача — ни
    сверки, ни записи. Раздела нет или он пуст: записи нет, а если у задачи
    уже есть утверждение — пустая деталь (отзыв).

    Непустой раздел сверяется по порядку: форма (`guard.
    replaced_test_items`, те же тексты, что у CLI); решение профиля задачи
    без отказа и в границе гейта исходов (`in_outcome_bounds`, решение
    `skip` — вне границы); компонент каждого идентификатора — компонент
    профиля; путь — под масками `tests` компонента и есть в голове main
    репозитория задачи; матрица неослабления SPEC называет каждый
    идентификатор (`mandate.matrix_refusals`, `test_ids`)."""
    from .advance_gates import mandate
    from .advance_gates.acceptance import in_outcome_bounds
    if t["is_canary"]:
        return None, ""
    section = guard.REPLACED_TESTS_SECTION
    items, errors = guard.replaced_test_items(spec_text)
    if errors:
        return None, "; ".join(errors)
    if not items:
        approved_before = any(r["action"] == mandate.REPLACED_TESTS_ACTION
                              for r in store.task_steps(conn, task_id))
        return ("" if approved_before else None), ""
    decision = project_profile.for_task(conn, task_id)
    if decision.refusal:
        return None, (f"раздел «{section}» не сверить — решение профиля тестов "
                      f"проекта: отказ: {decision.refusal}")
    profile = decision.profile
    if profile is None or not in_outcome_bounds(profile):
        return None, (f"раздел «{section}» действует только у компонента с "
                      f"отчётом; у проекта {decision.target} — раздел "
                      f"«{guard.BEHAVIOR_CHANGE_SECTION}» или мандат Оператора")
    misplaced = []
    for item in items:
        component, path, _name, _n = project_profile.parse_test_id(item.test_id)
        if component != profile.component:
            misplaced.append(f"{item.test_id} — компонента «{component}» нет "
                             f"в профиле задачи (компонент профиля — "
                             f"«{profile.component}»)")
        elif not any(project_profile.mask_matches(mask, path)
                     for mask in profile.tests):
            misplaced.append(f"{item.test_id} — путь {path} вне масок tests "
                             f"компонента {profile.component} "
                             f"({', '.join(profile.tests) or 'масок нет'})")
    if misplaced:
        return None, f"раздел «{section}»: {'; '.join(misplaced)}"
    repo = workspace.task_repo(task_id)
    head = _main_head_for_declaration(repo)
    if not head:
        return None, (f"раздел «{section}»: git не ответил на голову "
                      f"{config.MAIN_BRANCH} репозитория задачи ({repo}) — "
                      f"сверить названные файлы не с чем")
    missing = []
    for item in items:
        path = project_profile.parse_test_id(item.test_id)[1]
        text, why = gitcmd.show(head, path, repo=repo)
        if text is None:
            missing.append(f"{item.test_id} — файла {path} нет в "
                           f"{config.MAIN_BRANCH} ({why})")
    if missing:
        return None, (f"раздел «{section}» называет файлы, которых нет в "
                      f"голове {config.MAIN_BRANCH} {head[:12]}: "
                      f"{'; '.join(missing)}")
    found = mandate.matrix_refusals(spec_text, [], conn=conn, task_id=task_id,
                                    test_ids=[item.test_id for item in items])
    if found:
        return None, f"раздел «{section}»: матрица неослабления: {'; '.join(found)}"
    return "\n".join(item.line for item in items), ""


def _spec_zone_profile(conn, task_id: str, canary: bool = False) -> dict | None:
    target = store.task_target(conn, task_id)
    ctx = repo_context.resolve(target)
    if ctx is None:
        return None
    return dict(target=target, canary=canary,
                protected_paths=list(repo_context.protected_paths(ctx)),
                route_available=False)


def _spec_protected_zones_refusal(conn, task_id: str, meta: dict) -> str:
    """Совместимый вход проверки зон по meta через общее решение A2."""
    from . import plan_route

    zones = guard.zone_items(meta.get("zones"))
    if not zones:
        return ""
    profile = _spec_zone_profile(conn, task_id)
    text = "---\nzones: " + ", ".join(sorted(zones)) + "\n---\n"
    decision = plan_route.spec_zone_decision(text, profile, {})
    if profile is None:
        target = store.task_target(conn, task_id)
        return f"{repo_context.unresolved_reason(target)} — {decision['refusal']}"
    return decision["refusal"] or ""


def _spec_source_snapshot(task_id: str, branch: str, foreign: bool):
    """Снимок выбранного SPEC: проверка и запись входа получают одни байты."""
    from .advance_gates.spec_audit import SpecSnapshot

    try:
        if foreign:
            data, _ = artifact_branch.show_bytes(task_id, branch,
                                                 f"tasks/{task_id}/SPEC.md")
        else:
            data = (config.TASKS / task_id / "SPEC.md").read_bytes()
        if data is None:
            return None
        snapshot = SpecSnapshot(data)
        snapshot.text  # Проверяем декодирование до допуска и любых эффектов.
        return snapshot
    except (OSError, UnicodeDecodeError):
        return None


def _spec_source_text(task_id: str, branch: str, foreign: bool,
                      name: str = "SPEC.md") -> str | None:
    """Один выбранный источник, без fallback и самостоятельного отказа."""
    if foreign:
        text, _reason = artifact_branch.show(task_id, branch,
                                             f"tasks/{task_id}/{name}")
        return text
    try:
        return (config.TASKS / task_id / name).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _spec_entry_refuses(conn, task_id: str, t, stage: str,
                        spec_text: str | None, branch: str, foreign: bool,
                        role: str | None = None) -> bool:
    """Общий рубеж новых входов и одобрения SPEC перед эффектами команды.

    Здесь собираются входы чистого решения и пишется единственное событие.
    D2 проверяет тот же текст только после допуска A2.
    """
    from . import plan_route, spec_green_check
    from .advance_gates import refusal_classes

    profile = _spec_zone_profile(conn, task_id, bool(t["is_canary"]))
    command = ("advance" if stage in ("analyst_submit", "operator_submit")
               else "spec-audit" if stage == "manual_audit" else "approve")
    meta = yamlmini.frontmatter(spec_text or "") or {}
    next_state = "spec_audit"
    if stage == "operator_submit":
        next_state = "spec_gate"
    elif stage == "spec_approve":
        next_state = ("in_dev" if meta.get("skip_tests") or not guard.requires_ac_markup(meta)
                      else "tests_writing")
    context = dict(command=command, state=t["state"], next_state=next_state,
                   role=role, tz_text=_spec_source_text(task_id, branch, foreign, "TZ.md"))
    decision = plan_route.spec_zone_decision(spec_text, profile, context)
    if decision["refusal"] is None:
        decision = spec_green_check.check(spec_text)
        if decision["refusal"] is None:
            return False
        decision["owner"] = (refusal_classes.ROLE_FIXES
                             if stage == "analyst_submit"
                             else refusal_classes.OPERATOR_FIXES)
        event = plan_route.spec_zone_refusal_event(decision, stage, spec_text)
        if stage in ("analyst_submit", "operator_submit"):
            event["action"] = (
                refusal_classes.SPEC_GREEN_FORMAT_REFUSAL_ACTION
                if stage == "analyst_submit"
                else refusal_classes.SPEC_GREEN_OPERATOR_REFUSAL_ACTION)
    else:
        event = plan_route.spec_zone_refusal_event(decision, stage, spec_text)
    store.journal(conn, task_id, event["actor"], event["action"],
                  json.dumps(event["detail"], ensure_ascii=False))
    print(f"[{task_id}] {event['action']}: {decision['refusal']}")
    return True


def _scenarios_declaration(conn, task_id: str, t, spec_text: str
                           ) -> tuple[str | None, str | None]:
    """(текст записи объявления сценариев, причина отказа approve) — решение
    `scenario_limit.approve_declaration`; здесь только чтение входов.
    Запись проекта читается только у задачи пульта, не канарейки."""
    from . import targets
    from .advance_gates import scenario_limit
    target = store.task_target(conn, task_id)
    is_canary = bool(t["is_canary"])
    is_pult = repo_context.is_artel(target)
    entry = None
    if is_pult and not is_canary:
        try:
            entry = targets.target(target)
        except targets.TargetsError as exc:
            print(f"[{task_id}] объявление сценариев не записано: запись "
                  f"проекта не прочитана — {exc}; предел сценариев для "
                  f"задачи не действует")
    return scenario_limit.approve_declaration(is_canary, is_pult, entry,
                                              spec_text)


def _approve_spec_gate(conn, task_id: str, t, state: str, sid: str,
                       accept_audit_fail: str | None = None,
                       as_epic_goal: str | None = None,
                       note_text: str | None = None,
                       legitimize_sha: bool = False) -> None:
    # Последний вердикт аудита SPEC `fail` (SPEC 01M4MQAGRWMWR0GFDM9086P3TD,
    # требование 16) проходит гейт только явным флагом Оператора — раньше
    # всех прочих сверок: без флага решать здесь нечего. Вердикт — из
    # журнала, не из файла (требование 14).
    from .advance_gates import spec_audit
    audit_fail = spec_audit.last_verdict(conn, task_id) == "fail"
    if audit_fail and not accept_audit_fail:
        if legitimize_sha:
            fixation.legitimize(conn, task_id)
        reason = (f"последний вердикт аудита SPEC — fail; принять его "
                  f"решением Оператора: artel.py approve {task_id} "
                  f'{spec_audit.ACCEPT_FAIL_FLAG} "<основание>"')
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        print(f"[{task_id}] approve отклонён: {reason}")
        return
    # tests_writing до кода (SPEC T023, требование 1): пропускается
    # только явным skip_tests либо SPEC версии ниже 2 (без AC-разметки,
    # весь беклог T001–T022 — требование 7); иначе тесты пишутся
    # раньше, чем задачу увидит разработчик.
    #
    # Рабочее дерево точно на чужой ветке-источнике `tasks/<id>/`
    # (SPEC T031, AC-1; T094 требование 10 — ветка-источник теперь
    # артефактная ветка пульта для внешнего target, `artifact_source.
    # resolve`) — SPEC.md читается с НЕЁ (не молчаливый дефолт
    # «schema_version 1 без AC-разметки», журнал T030 ~17:35
    # 25.08.2026); иначе прежний путь через диск, не тронутый T031.
    # Ошибка чтения становится отказом общего рубежа A2 ниже: отдельная
    # запись старого отказа дала бы два события для одной попытки.
    branch, foreign = artifact_source.resolve(conn, task_id)
    actual_spec_text = _spec_source_text(task_id, branch, foreign)
    meta = yamlmini.frontmatter(actual_spec_text or "") or {}
    # Дисковый текст нужен A2 целиком. Остальные гейты сохраняют прежнюю
    # область применения: проверки путей/деления включены для ветки.
    spec_text = (actual_spec_text or "") if foreign else ""
    # Сверка путей SPEC с зонами (01M2XJKQNFTWHYAY4KBBQ1NVY7, требования
    # 5-6) — ДО записи `tasks.zones` ниже: путь из «## Контекст»/
    # «## Требования»/«## Критерии приёмки», не покрытый `zones:` и не
    # названный в «## Не входит»/«## Материалы», — именованный отказ тем
    # же текстом, что у `new --tz`; задача остаётся на spec_gate, колонка
    # zones не переписывается. Мягкий `return` — тем же способом, что узел
    # `_read_branch_text_or_refuse` выше в этой же функции.
    unclassified = guard.spec_unclassified_paths(spec_text, meta)
    if unclassified:
        if legitimize_sha:
            fixation.legitimize(conn, task_id)
        reason = guard.unclassified_paths_refusal(unclassified)
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        print(f"[{task_id}] approve отклонён: {reason}")
        return
    if _spec_entry_refuses(conn, task_id, t, "spec_approve",
                           actual_spec_text, branch, foreign):
        return
    if legitimize_sha:
        fixation.legitimize(conn, task_id)
    # Зависимости мержа (SPEC 01M44EP0D47F498TEE08MNGBYT, требование 2) —
    # проверка по БД тем же мягким отказом, что сверка путей выше: задача
    # остаётся на spec_gate, ни zones, ни merge_after не пишутся.
    merge_deps, reason = merge_after.spec_gate_value(conn, task_id, meta)
    # Сверка с заявленным Оператором (SPEC 01M45D29BQJE8FJYJA4JQWSYFZ,
    # требования 5-6) — с колонкой ДО её перезаписи ниже. Раздел
    # обоснования на дисковом пути читается отдельно: `spec_text` там пуст,
    # а подставить в него текст значило бы включить сверку путей и деление
    # там, где их сегодня нет.
    added: list[str] = []
    if not reason:
        added, reason = merge_after.spec_gate_declared_refusal(
            conn, task_id, t, meta, merge_deps,
            spec_text if foreign else _disk_spec_text(task_id))
    if reason:
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        print(f"[{task_id}] approve отклонён: {reason}")
        return
    # Раздел «Меняемое поведение» (SPEC 01M45FJD46BX45VHC36S4VS9QN,
    # требование 3) — тем же мягким отказом: каждый названный метод обязан
    # существовать в голове main репозитория задачи.
    declaration_text = spec_text if foreign else _disk_spec_text(task_id)
    declared, reason = _behavior_change_declaration(task_id, t,
                                                    declaration_text)
    # Раздел «Заменяемые тесты» (SPEC 01M5GXZK2WTZ89AXQ7QY2RJD9R, требование
    # 2) — сразу после сверки «Меняемое поведение» и до записи обеих:
    # отклонённый approve не оставляет ни одной.
    replaced = None
    if not reason:
        replaced, reason = _replaced_tests_declaration(conn, task_id, t,
                                                       declaration_text)
    # Раздел «Долгоживущие сценарии» (SPEC 01M937CTE780M4NFB842NJQCYV,
    # требование 5) — после «Заменяемых тестов» и до заявки на деление;
    # запись пишется ниже, вместе с остальными объявлениями.
    scenarios_declared = None
    if not reason:
        scenarios_declared, reason = _scenarios_declaration(
            conn, task_id, t, declaration_text)
    # Заявка на деление (SPEC 01M5TB6VDVV6AM8DWPGVQE8CDW, требования 5, 6,
    # 9): порядок и рамка частей проверяются здесь, последним из отказов и
    # до первой записи ниже — отказанное деление не оставляет ни zones, ни
    # merge_after, ни потолка, ни записей о разделах SPEC и о принятии
    # вердикта аудита.
    subsections = guard.parse_division_subsections(spec_text)
    if subsections and not reason:
        division_order, division_frames, division_parts, reason = (
            _division_check(conn, task_id, t, subsections))
    if reason:
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        print(f"[{task_id}] approve отклонён: {reason}")
        return
    if declared:
        # Отложенный импорт — тем же приёмом, что `review` зовёт узел:
        # `test_integrity` тянет соседей гейтов, импортирующих `fsm`.
        from .advance_gates import test_integrity
        store.journal(conn, task_id, "operator",
                      test_integrity.DECLARED_CHANGE_ACTION, declared)
        print(f"[{task_id}] {test_integrity.DECLARED_CHANGE_ACTION}:\n"
              f"{declared}")
    if replaced is not None:
        from .advance_gates import mandate
        store.journal(conn, task_id, "operator",
                      mandate.REPLACED_TESTS_ACTION, replaced)
        print(f"[{task_id}] {mandate.REPLACED_TESTS_ACTION}:\n{replaced}")
    if scenarios_declared is not None:
        from .advance_gates import scenario_limit
        store.journal(conn, task_id, "operator",
                      scenario_limit.DECLARED_ACTION, scenarios_declared)
        print(f"[{task_id}] {scenario_limit.DECLARED_ACTION}:\n"
              f"{scenarios_declared}")
    if audit_fail:
        # После всех отказов гейта: запись о принятии остаётся только у
        # approve, который задачу с гейта действительно уводит.
        store.journal(conn, task_id, "operator", spec_audit.ACCEPTED_FAIL_ACTION,
                      f"approve {spec_audit.ACCEPT_FAIL_FLAG}\n"
                      f"основание: {accept_audit_fail}")
    # Значение zones (01M1NKVPD2A79PQ6K0JVV1B2Q1, AC-3) сохраняется тем
    # же моментом входа approve на spec_gate, что и budget/split_
    # assessment рядом — meta уже прочитана выше, поле отсутствует у
    # SPEC старых версий (`meta.get` даёт None, колонка тогда NULL).
    store.update_task(conn, task_id, zones=meta.get("zones"),
                      merge_after=merge_deps)
    merge_after.record_added(conn, task_id, added)
    # Перечитывание budget_usd на гейте SPEC (SPEC
    # 01M1SHJX22EMEP4AJ9FFJJ09DC, требования 4-5): Оператор мог поправить
    # SPEC прямо на гейте (сузить рамку и т.п.) уже ПОСЛЕ того, как
    # `spec_writing -> spec_gate` (`fsm_advance.spec_writing`) применил
    # значение, действовавшее на тот момент — approve обязан перечитать
    # `meta` (уже прочитана выше той же веткой foreign/диск) тем же
    # `apply_spec_budget`. Идемпотентность (потолок Оператора не
    # перебивается; совпадающее значение не журналируется дважды) уже
    # целиком несёт сама функция через `budget_source` — второй вызов
    # той же функции с той же `t` не требует отдельного кода.
    budget.apply_spec_budget(conn, t, meta)
    _print_spec_gate_calibration_hint(conn, task_id, t["budget_usd"] or 0.0,
                                      meta, spec_text)
    # Заявка на деление (01M1SHJZCE0Y4DXAAWQ2W585A7, требования 2-3):
    # форму секции «## Деление» guard проверил на переходе
    # `spec_writing -> spec_gate` (`fsm_advance.spec_writing`), порядок и
    # рамку частей — `_division_check` выше. Ветвь срабатывает
    # ТОЛЬКО из состояния spec_gate (мы уже внутри этого обработчика) —
    # повторный approve того же родителя приходит уже из killed и здесь
    # не оказывается вовсе (диспетчер `_cmd_approve` ниже).
    if subsections:
        _spawn_division_subtasks(conn, task_id, t, state, subsections,
                                 division_order, division_frames,
                                 as_epic_goal, division_parts)
        return
    skip_reason = meta.get("skip_tests")
    if skip_reason or not guard.requires_ac_markup(meta):
        detail = (f"тесты пропущены (skip_tests): {skip_reason}"
                  if skip_reason else
                  f"SPEC schema_version "
                  f"{meta.get('schema_version', 1)} — без AC-разметки, "
                  f"tests_writing недоступна")
        store.set_state(conn, task_id, "in_dev", "operator",
                        expected_state=state, detail=detail)
        _maybe_ensure_draft_mr(conn, task_id)
        print("  дальше: " + cycle_hint.launch_text(
            conn, task_id, "run", "(запуск разработчика)"))
    else:
        # Импорт внутри функции: `advance_gates.acceptance` импортирует fsm
        # на уровне модуля, модульный импорт отсюда дал бы цикл.
        from .advance_gates.tests_writing import SPEC_GATE_PASSED_DETAIL
        store.set_state(conn, task_id, "tests_writing", "operator",
                        expected_state=state, detail=SPEC_GATE_PASSED_DETAIL)
        # Указание — только после выигранного перехода: проигранный
        # `set_state` (CasConflict, DocsRefIncident) записи не оставляет.
        if note_text is not None:
            store.journal(conn, task_id, "operator", SPEC_GATE_NOTE_ACTION,
                          note_text)
            print(f"[{task_id}] {SPEC_GATE_NOTE_ACTION}: записано")
        print("  дальше: " + cycle_hint.launch_text(
            conn, task_id, "run", "(запуск test_author)"))


def _acceptance_full_suite_ok(conn, task_id: str, t,
                              accept_red: str | None,
                              fresh_suite: bool = False,
                              first_kind: str = "absent") -> bool:
    """Прогон полного набора tests/ в worktree ветки задачи на `approve`
    из `acceptance` (SPEC 01M3FQ3JVC3DGGM33XCX8TC7ME, требования 6-8);
    `True` — приёмку можно проводить дальше.

    До этой задачи `approve` не гонял набор вовсе, хотя запись «приёмка:
    что проверит approve» его обещала: 26.09 после красного автогейта
    `approve` прошёл без повтора набора, и зелёность доказал только
    ручной прогон сессии.

    Недостоверный второй снимок и утрата подтверждённой своей копии/ветки
    удерживают приёмку. Штатные отсутствие и иная ветка без утраты своей
    сохраняют именованный пропуск. Флаг accept_red эти отказы не снимает.

    Не-зелёный набор без флага — отказ приёмки (задача остаётся в
    `acceptance`) тем же каналом `approve отклонён`, что и остальные
    отказы этой команды: запись журнала + печать, без `sys.exit` —
    lease снимает общая обвязка `lease.run_locked`, а Оператору нужен
    текст с именами упавших тестов, а не трейс.

    `accept_red` — осознанное принятие красноты, не относящейся к задаче
    (например красный main 22-26.09): приёмка проходит, а в журнал
    уходят основание Оператора, имена упавших тестов и итоговая строка
    pytest — что именно приняли и на каком основании (требование 8).
    """
    second = workspace.acceptance_copy_snapshot(task_id, t["branch"])
    decision = workspace.acceptance_copy_decision(first_kind, second["kind"], second["reason"])
    if decision["action"] == "refuse":
        reason = decision["reason"]
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        print(f"[{task_id}] approve отклонён: {reason}")
        return False
    wt_root = workspace.path(task_id) if decision["action"] == "suite" else None
    if wt_root is None:
        detail = (f"worktree задачи не заведён или стоит не на ветке "
                  f"{t['branch']} — прогон полного набора tests/ пропущен")
        store.journal(conn, task_id, "operator",
                      ACCEPTANCE_SUITE_SKIPPED_ACTION, detail)
        print(f"[{task_id}] {ACCEPTANCE_SUITE_SKIPPED_ACTION}: {detail}")
        return True
    # Голова ветки с наложенными приложениями PLAN (SPEC
    # 01M46C776SZEMYPBQGPNJN1TXY) — тот же узел, что у автогейта: иначе
    # одна планка проходила бы автогейт и не проходила approve. Отказ
    # наложения или git — отказ приёмки, `--accept-red` его не снимает:
    # принимается краснота прогона, а прогона не было.
    with appendix_tree.suite_tree(conn, task_id, wt_root,
                                  branch=t["branch"]) as tree:
        if tree.root is None:
            reason = tree.refusal
            store.journal(conn, task_id, "operator", "approve отклонён",
                          reason)
            print(f"[{task_id}] approve отклонён: {reason}")
            print(f"  почини приложения PLAN и повтори: artel.py approve "
                  f"{task_id}")
            return False
        run = acceptance.acceptance_suite(
            conn, tree.root, task_id, t["branch"],
            workspace.task_repo(task_id), actor="operator", fresh=fresh_suite)
    run_detail = tree.mark(run.detail)
    if run.green:
        store.journal(conn, task_id, "operator", ACCEPTANCE_SUITE_GREEN_ACTION,
                      run_detail)
        print(f"[{task_id}] {ACCEPTANCE_SUITE_GREEN_ACTION}: "
              f"{tree.mark(run.digest)}")
        return True
    if run.outcome == acceptance.FULL_SUITE_NOT_STARTED:
        # Замок полных прогонов машины не освободился (SPEC
        # 01M46D5T8SZ9D6S34TZFX8S46V): прогона не было, и `--accept-red`
        # его не снимает — тем же доводом, что отказ наложения выше.
        reason = f"полный набор tests/ не проверен — {run_detail}"
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        print(f"[{task_id}] approve отклонён: {reason}")
        if not acceptance.acceptance_publication_applies(conn, task_id, "operator"):
            print(f"  повтори, когда машина освободится: artel.py approve "
                  f"{task_id}")
        return False
    if accept_red:
        detail = f"основание: {accept_red}\n{run_detail}"
        store.journal(conn, task_id, "operator", ACCEPTANCE_RED_ACCEPTED_ACTION,
                      detail)
        print(f"[{task_id}] {ACCEPTANCE_RED_ACCEPTED_ACTION}: {detail}")
        return True
    reason = f"полный набор tests/ не пройден — {run_detail}"
    store.journal(conn, task_id, "operator", "approve отклонён", reason)
    print(f"[{task_id}] approve отклонён: {reason}")
    print(f"  почини набор и повтори: artel.py approve {task_id}")
    print(f"  либо прими красноту осознанно: artel.py approve {task_id} "
          f'--accept-red "<основание>"')
    return False


def _approve_acceptance(conn, task_id: str, t, state: str, sid: str,
                        accept_red: str | None = None,
                        fresh_suite: bool = False) -> None:
    # Отметки manual-критериев планки (SPEC 01M8Y1F3H4E1WSP8RGMMP0NA8V,
    # требование 3) — первым, до подтяжки main: без заявления Оператора об
    # исполнении ручной проверки приёмку не начинать; флаги её не снимают.
    # Импорт внутри функции: модуль тянет автогейт, а тот — гейты,
    # импортирующие fsm.
    from . import manual_check
    if manual_check.approve_refuses(conn, task_id, t):
        return
    first = workspace.acceptance_copy_snapshot(task_id, t["branch"])
    decision = workspace.acceptance_copy_decision(first["kind"], None, first["reason"])
    if decision["action"] == "refuse":
        reason = decision["reason"]
        store.journal(conn, task_id, "operator", "approve отклонён", reason)
        print(f"[{task_id}] approve отклонён: {reason}")
        return
    # Сверка свежести ветки до гейта (SPEC T051, требования 1, 4):
    # тот же узел, что и на входе в review — approve не выносит на
    # merge_gate срез, который мог устареть, пока задача ждала приёмки.
    if _pull_main_or_escalate(conn, task_id, t, state) in (
            "escalated", "refused"):
        return
    # Сверка перечня долгоживущих файлов (SPEC 01M3N3Z1ZHTGMSQZ4SNRYNJ2SJ,
    # требование 7) — после подтяжки, до полного набора. Импорт внутри
    # функции: модуль гейтов сам импортирует fsm (см. `_cmd_advance`).
    from .advance_gates.acceptance import _long_lived_manifest_refuses
    if _long_lived_manifest_refuses(conn, task_id):
        return
    # Полный набор tests/ — ПОСЛЕ подтяжки main (SPEC
    # 01M3FQ3JVC3DGGM33XCX8TC7ME, требование 6): гонять его до неё значило
    # бы проверять срез, которого на merge_gate уже не будет.
    if not _acceptance_full_suite_ok(conn, task_id, t, accept_red, fresh_suite,
                                      first_kind=first["kind"]):
        return
    store.set_state(conn, task_id, "merge_gate", "operator",
                    expected_state=state, detail="приёмка пройдена")
    # Снимок объёма (tasks/01M1KS8K9RXWHX2PW3ZKB0P903, требование 6,
    # ANSWER-1/ANSWER-2): побочный эффект входа в merge_gate, не
    # условие перехода — сбой git здесь не держит гейт.
    _snapshot_split_assessment(conn, task_id, t)
    # Undraft Draft MR (SPEC T079, требование 2, AC-2): побочный
    # эффект входа в merge_gate, не условие перехода — отказ адаптера
    # не держит гейт (github_adapter.undraft_mr сама не бросает).
    github_adapter.undraft_mr(conn, task_id, store.get_task(conn, task_id))
    # Sha, зафиксированный ЭТИМ переходом (SPEC «approve: полный sha в
    # подсказках», требование 1) — готовая к копированию команда,
    # вместо голого `<id>`, которое Оператору иначе пришлось бы
    # достраивать по памяти (инцидент 02.09, мерж T101).
    sha_hint = fixation.approve_sha_hint(task_id, store.task_target(conn, task_id))
    from . import models
    print(f"  дальше: artel.py approve {task_id}{sha_hint}  (выполнит merge)"
          f"{models.task_set_hint(t)}")


def _approve_merge_gate(conn, task_id: str, t, state: str, sid: str,
                        fixes_main: str | None = None,
                        fresh_suite: bool = False,
                        during_canary: str | None = None) -> None:
    # Отметки manual-критериев (SPEC 01M8Y1F3H4E1WSP8RGMMP0NA8V, требование
    # 3) — первым, до зависимостей мержа: задача, принятая до выпуска
    # проверки или сменившая голову после приёмки, без отметки не мержится.
    from . import manual_check
    if manual_check.approve_refuses(conn, task_id, t):
        return
    # Мьютекс merge-окна (SPEC T053, требования 1-3): один держатель
    # на весь пульт, не на задачу — вторая сессия, вызвавшая approve
    # из merge_gate, пока мьютекс занят, получает немедленный
    # именованный отказ (`sys.exit`, тем же стилем, что и отказ lease
    # выше) вместо ожидания. С SPEC T087 мьютекс не удерживается на
    # время ожидания CI после подтяжки (требование 2) — тело гейта и
    # его внешний цикл — orchestrator/fsm_merge_gate.py (SPEC T091):
    # берёт/отпускает мьютекс сама вокруг каждого захода в тело гейта,
    # а не единым `merge_lock.run_window` на весь вызов.
    #
    # Зависимости мержа (SPEC 01M44EP0D47F498TEE08MNGBYT, требование 4) —
    # до мьютекса и до очереди: задача, которой рано в main, не занимает
    # окно и не встаёт в FIFO.
    if merge_after.merge_gate_refuses(conn, task_id, t):
        return
    from . import fsm_merge_gate
    # Основание `--during-canary` — только когда передано: заглушки цикла в
    # существующих тестах держат прежнюю сигнатуру.
    extra = {} if during_canary is None else {"during_canary": during_canary}
    fsm_merge_gate._cmd_approve_merge_gate_cycle(
        conn, task_id, sid, t, state, fixes_main=fixes_main,
        fresh_suite=fresh_suite, **extra)


def unanswered_role_step_escalation(conn, task_id: str) -> str | None:
    """Detail последней записи «state -> escalated», если после неё в
    журнале есть метка «нужен шаг роли» (`ROLE_STEP_REQUIRED_MARKERS`) и
    нет записи о создании ANSWER; иначе `None` (SPEC
    01M44ENW1B73Z80PR73HP1C9CG, требования 2, 7).

    Смотрится только хвост журнала после последней эскалации: метка или
    ANSWER прошлой, уже снятой эскалации к текущей не относятся. Записи
    «state -> escalated» нет вовсе — сверять не с чем, `None`.

    ANSWER-n.md, попавший в документы задачи мимо `answer`/`zones-extend`
    (ручной коммит — путь до SPEC 01M287TPG0HAVXS8CHBCY679WN), записи
    журнала не оставляет; его выдаёт счёт: файлов ANSWER больше, чем
    записей о создании ANSWER до последней эскалации, — новый ответ есть."""
    rows = store.task_steps(conn, task_id)
    last = None
    for i, row in enumerate(rows):
        if row["action"] == "state -> escalated":
            last = i
    if last is None:
        return None
    tail = rows[last + 1:]
    if not any(row["action"] in ROLE_STEP_REQUIRED_MARKERS for row in tail):
        return None
    if any(_is_answer_created(row) for row in tail):
        return None
    files = _answer_file_count(conn, task_id, config.TASKS / task_id)
    if files is not None and files > sum(1 for row in rows[:last]
                                         if _is_answer_created(row)):
        return None
    return rows[last]["detail"] or ""


def _is_answer_created(row) -> bool:
    return (row["action"] or "").startswith(ANSWER_CREATED_ACTION_PREFIX)


def _approve_escalated(conn, task_id: str, t, state: str, sid: str,
                       no_answer: str | None = None,
                       legitimize_sha: bool = False,
                       review_grant: dict | None = None) -> None:
    # Ответ Оператора (SPEC T075, AC-3): эскалация со структурированным
    # вопросом роли (QUESTIONS.md/spec_writing, `AC-n: escalate`/
    # tests_writing, REVIEW.md `status: escalate`/review) зафиксировала
    # `answer_baseline` — число ANSWER-*.md на момент эскалации — в
    # том же месте кода, что и сам факт эскалации (не позже,
    # содержательным разбором артефактов здесь: `escalated_from`
    # неоднозначен между классами, докстрин AC-5 приёмочных тестов).
    # `None` — эскалация класса «лимит»/инцидент, ответа не требует,
    # как и до этой задачи.
    baseline = t["answer_baseline"]
    if baseline is not None:
        tdir = config.TASKS / task_id
        count = _answer_file_count(conn, task_id, tdir)
        if count is None or count <= baseline:
            if legitimize_sha:
                fixation.legitimize(conn, task_id)
            expected = f"tasks/{task_id}/ANSWER-{baseline + 1}.md"
            detail = (f"approve отклонён: не хватает {expected} — "
                      f"ответь Оператором (artel.py answer {task_id} "
                      f"<файл-с-ответом>) перед возвратом из эскалации")
            store.journal(conn, task_id, "fsm",
                          "approve отклонён: нет ANSWER", detail)
            print(f"[{task_id}] {detail}")
            return
    # Эскалация «нужен шаг роли» (конфликт подтяжки, вопрос в артефакте
    # роли) `answer_baseline` не пишет, но её возврат ведёт к шагу роли —
    # снятая без ответа, она отправляет роль работать без подготовленного
    # ответа (прецедент 02.10.2026, SPEC 01M44ENW1B73Z80PR73HP1C9CG).
    # Снятие без ответа — только явным флагом и видно в журнале. Сверка
    # baseline выше флагом не обходится (требование 4).
    escalation = unanswered_role_step_escalation(conn, task_id)
    if escalation is not None:
        if not no_answer:
            if legitimize_sha:
                fixation.legitimize(conn, task_id)
            detail = (f"approve отклонён: ANSWER после эскалации нет — "
                      f"ответь роли: artel.py answer {task_id} "
                      f"<файл-с-ответом>; снять эскалацию без ответа: "
                      f'artel.py approve {task_id} {NO_ANSWER_FLAG} '
                      f'"<основание>"')
            store.journal(conn, task_id, "fsm",
                          APPROVE_NO_ANSWER_REFUSED_ACTION, detail)
            print(f"[{task_id}] {detail}")
            return
    if t["escalated_from"] == "spec_audit":
        branch, foreign = artifact_source.resolve(conn, task_id)
        snapshot = _spec_source_snapshot(task_id, branch, foreign)
        spec_text = snapshot.text if snapshot is not None else None
        if _spec_entry_refuses(conn, task_id, t, "audit_return",
                               spec_text, branch, foreign):
            return
    if legitimize_sha:
        fixation.legitimize(conn, task_id)
    if escalation is not None:
        store.journal(conn, task_id, "operator",
                      ESCALATION_CLEARED_WITHOUT_ANSWER_ACTION,
                      f"{escalation}\nоснование: {no_answer}")
    # Батч QUESTIONS.md отвечен и возвращается аналитику — признак до смены
    # состояния (SPEC 01M4R4JKC28J80Z82TZA62RF2J, требование 1): иначе
    # `spec_writing` эскалирует тот же файл снова, а удалить его роль не
    # может. Сюда доходит только approve, прошедший сверку числа ANSWER.
    if t["escalated_from"] == "spec_writing" and baseline is not None:
        _mark_questions_answered(conn, task_id)
    # Куда возвращать — знает только тот, кто эскалировал: провал агента
    # (cmd_run) пишет в escalated_from состояние своего шага, потому что
    # чинить надо этот шаг, а не начинать разработку заново. Эскалации по
    # вердикту ревьювера и по исчерпанным лимитам его не пишут и, как
    # раньше, уходят в in_dev: там работа и продолжается.
    back = t["escalated_from"] or "in_dev"
    # Эскалация «чужой коммит» (SPEC 01M6AB4VE2R0Q2V5D4MMJGNGH7, требование
    # 5; ANSWER-1 п. 6): голова ветки на сервере на момент этого `approve`
    # становится принятой.
    from . import mr_sync
    mr_sync.accept_server_head(conn, task_id)
    attempt = store.review_checkpoint_facts(conn, task_id)["attempt"]
    resume_attempt = bool(review_grant is None and back == "in_dev" and attempt
                          and attempt["stage"] == "developer" and attempt.get("pending_result"))
    if review_grant is None and not resume_attempt:
        store.update_task(conn, task_id, escalated_from=None, answer_baseline=None)
    store.set_state(conn, task_id, back, "operator",
                    expected_state=state, detail="эскалация разрешена, продолжаем",
                    **({"review_grant": review_grant} if review_grant else
                       {"review_resume": True} if resume_attempt else {}))
    if back == "in_dev":
        _maybe_ensure_draft_mr(conn, task_id)
    if back == "spec_audit":
        # Возврат в аудит — новый вход: SPEC мог поменяться за эскалацию, и
        # вердикт сверяется с версией, взятой на аудит сейчас.
        from .advance_gates import spec_audit
        spec_audit.record_entry(conn, task_id, snapshot=snapshot)
    print("  дальше: " + cycle_hint.launch_text(conn, task_id, "run"))


def _cmd_approve(conn, task_id: str, sha: str | None, sid: str,
                accept_red: str | None = None,
                fixes_main: str | None = None,
                no_answer: str | None = None,
                 fresh_suite: bool = False,
                 accept_audit_fail: str | None = None,
                 during_canary: str | None = None,
                 as_epic_goal: str | None = None,
                 note_text: str | None = None,
                 review_once: str | None = None) -> None:
    # Неподдержанный проект (SPEC 01M5W27CY7K7NR9347NKD8F0NX, требование
    # 5) — первым действием под lease, до таблицы состояний: в любом
    # состоянии, иначе гейт мержа влил бы ветку в `base` проекта с гейтом
    # людей проекта сам.
    from . import runner
    runner.refuse_unsupported_project(conn, task_id, "approve")
    grant = None
    if review_once is None:
        store.refuse_review_checkpoint(conn, task_id, "approve")
    else:
        grant = store.review_checkpoint_authorization(conn, task_id, sha, review_once)
    t = store.get_task(conn, task_id)
    state = t["state"]
    if state == AWAITING_HUMAN:
        sys.exit(f"[{task_id}] approve отклонён: {AWAITING_HUMAN_HINT}")
    # Повтор предварительной проверки `--as-epic` уже под lease: эпик мог
    # появиться у задачи между проверкой и lease.
    if as_epic_goal is not None and (state != "spec_gate" or t["epic_id"]):
        sys.exit(f"[{task_id}] approve отклонён: {_as_epic_state_refusal(t)}")
    # Повтор проверок `--note` под lease (SPEC 01M6KWKZ8GKZZFABDG8QC9RDJF,
    # требования 1, 3): состояние и SPEC могли смениться между проверкой и
    # lease — отказ без записей, как до lease.
    if note_text is not None:
        if state != "spec_gate":
            sys.exit(f"[{task_id}] approve отклонён: "
                     f"{_spec_gate_note_state_refusal(t)}")
        reason = _spec_gate_note_path_refusal(conn, task_id)
        if reason:
            sys.exit(f"[{task_id}] approve отклонён: флаг "
                     f"{SPEC_GATE_NOTE_FLAG}: {reason}")
    if no_answer and state != "escalated":
        sys.exit(f"[{task_id}] approve отклонён: флаг {NO_ANSWER_FLAG} "
                 f"допустим только в состоянии escalated, задача в {state}")
    if during_canary is not None and state != "merge_gate":
        sys.exit(f"[{task_id}] approve отклонён: флаг {DURING_CANARY_FLAG} "
                 f"допустим только в состоянии merge_gate, задача в {state}")
    if accept_audit_fail and state != "spec_gate":
        from .advance_gates import spec_audit
        sys.exit(f"[{task_id}] approve отклонён: флаг "
                 f"{spec_audit.ACCEPT_FAIL_FLAG} допустим только в состоянии "
                 f"spec_gate, задача в {state}")
    if state in APPROVE_NEEDS_SHA and not confirm_fixation(conn, task_id, sha):
        return
    # Явный sha, совпавший с живой головой, — решение Оператора: голову,
    # ушедшую мимо пульта, переход ниже фиксирует, а не объявляет
    # инцидентом (SPEC 01M41AB597B330P2RCXCMVRZPE, требование 6).
    postpone_fixation = (state == "spec_gate" or
                         (state == "escalated" and t["escalated_from"] == "spec_audit"))
    if state in APPROVE_NEEDS_SHA and sha is not None and not postpone_fixation:
        fixation.legitimize(conn, task_id)
    # Таблица «состояние -> обработчик» (SPEC требование 3): каждый
    # обработчик — прежнее тело своей ветки `if state == ...` (переход
    # без изменения поведения); ветка «иначе» ниже несёт прежний текст
    # отказа. Тем же приёмом, что и `_cmd_advance` (SPEC T091).
    #
    # `accept_red` касается ровно одного состояния (SPEC
    # 01M3FQ3JVC3DGGM33XCX8TC7ME, требование 8) — связывается с ним
    # `partial`, а не шестым параметром во всех четырёх обработчиках:
    # сигнатура «(conn, task_id, t, state, sid)» остаётся общей для
    # таблицы. Тем же приёмом `fixes_main` (SPEC
    # 01M3SF7DPFGEZ7VYEGGXGTX49E, AC-5) — только для `merge_gate`,
    # `no_answer` (SPEC 01M44ENW1B73Z80PR73HP1C9CG) — только для `escalated`,
    # `accept_audit_fail` (SPEC 01M4MQAGRWMWR0GFDM9086P3TD) — для `spec_gate`.
    # `note_text` (SPEC 01M6KWKZ8GKZZFABDG8QC9RDJF) — тоже для `spec_gate`,
    # и только при флаге: без него `partial` прежний.
    spec_gate_kwargs = ({} if note_text is None
                        else {"note_text": note_text})
    escalated_kwargs = {} if grant is None else {"review_grant": grant}
    if sha is not None:
        # Сверка SHA уже прошла; принятие новой головы ждёт разрешения A2,
        # чтобы отказ зон не оставлял изменения фиксации и второго события.
        spec_gate_kwargs["legitimize_sha"] = True
        if postpone_fixation and state == "escalated":
            escalated_kwargs["legitimize_sha"] = True
    handler = {
        "spec_gate": partial(_approve_spec_gate,
                             accept_audit_fail=accept_audit_fail,
                             as_epic_goal=as_epic_goal, **spec_gate_kwargs),
        "acceptance": partial(_approve_acceptance, accept_red=accept_red,
                              fresh_suite=fresh_suite),
        "merge_gate": partial(_approve_merge_gate, fixes_main=fixes_main,
                              fresh_suite=fresh_suite,
                              during_canary=during_canary),
        "escalated": partial(_approve_escalated, no_answer=no_answer,
                             **escalated_kwargs),
    }.get(state)
    if handler is None:
        print(f"[{task_id}] в состоянии {state} нечего подтверждать")
        return
    handler(conn, task_id, t, state, sid)


def cmd_reject(task_id: str, reason: str, session_id: str | None = None, *,
               decision_file: str | None = None) -> None:
    """Берёт lease задачи перед работой (SPEC T044, требование 2).

    Префикс -> полный id (SPEC T094, требование 3, AC-3) резолвится в
    `lease.run_task_command`, до lease/CAS — иначе `reject` с префиксом на
    `merge_gate` кидал необработанный `CasConflict` сквозь
    `lease.run_locked` (REVIEW T094 итерация 1, замечание 1).

    `decision_file` — файл решения `reject <id> --decision <файл>` (SPEC
    01M6KB0SJHDA4D4GNEM7PGZ40P, требование 1). Без него тело зовётся
    прежним вызовом без именованных аргументов: его закрепляет обвязка
    lease (`tests/test_lease_run_task_command.py`)."""
    lease.run_task_command(
        task_id, session_id,
        lambda conn, tid: (_cmd_reject(conn, tid, reason)
                           if decision_file is None else
                           _cmd_reject(conn, tid, reason,
                                       decision_file=decision_file)))


SPEC_GATE_TEXT_WARNING = ("решение без сверки следствий — для сессии "
                          "Оператора обязательна форма --decision")
DECISION_ONLY_ON_SPEC_GATE = "--decision применим только на spec_gate"
DECISION_HEADER_REFUSAL = "файл решения подаётся ключом --decision"
# Сколько знаков причины возврата текстом печатает перечень прежних
# решений (SPEC 01M6KB0SJHDA4D4GNEM7PGZ40P, требование 5).
PRIOR_REASON_CHARS = 120


def spec_gate_prior_decisions(conn, task_id: str) -> list[tuple[str, str]]:
    """Прежние решения задачи на гейте SPEC по порядку: (номер, текст).

    k — порядковый номер записи среди возвратов `brief._spec_gate_reasons`
    (тот же источник, что «№k» в брифе аудитора); запись, поданная файлом
    решения и проходящая разбор формы, даёт номера «k.n» и текст поля
    «Текст» каждого решения, прочая — номер «k» и первые
    `PRIOR_REASON_CHARS` знаков причины. Переносы строк свёрнуты.

    `brief` — по месту: верхний импорт замыкает круг через `gitcmd`."""
    from . import brief, spec_gate_decision
    found = []
    for k, reason in enumerate(brief._spec_gate_reasons(conn, task_id), 1):
        decisions = spec_gate_decision.numbered(reason)
        if decisions is None:
            found.append((str(k), " ".join(reason.split())[:PRIOR_REASON_CHARS]))
        else:
            found += [(f"{k}.{n}", " ".join(text.split()))
                      for n, text in decisions]
    return found


def spec_gate_prior_block(conn, task_id: str) -> str:
    """Перечень прежних решений строками «№<номер>: <текст>» для отказа
    `reject --decision` и подсказки остановки `auto`; пустая строка —
    прежних возвратов нет."""
    found = spec_gate_prior_decisions(conn, task_id)
    if not found:
        return ""
    return ("прежние решения задачи (на них ссылается поле «Прежние "
            "решения»):\n" + "\n".join(f"  №{number}: {text}"
                                       for number, text in found))


def _answer_texts(conn, task_id: str) -> list[str] | None:
    """Тексты всех ANSWER-n.md задачи из ссылки документов; `None` — git не
    ответил или файл не прочитан (мандат тогда не сверить)."""
    branch, _ = artifact_source.resolve(conn, task_id)
    paths = artifact_branch.ls_tree(task_id, branch, f"tasks/{task_id}")
    if paths is None:
        return None
    texts = []
    for rel in paths:
        name = Path(rel).name
        if not (name.startswith("ANSWER-") and name.endswith(".md")):
            continue
        text, _reason = artifact_branch.show(task_id, branch, rel)
        if text is None:
            return None
        texts.append(text)
    return texts


def _read_decision_file(task_id: str, decision_file: str) -> str:
    try:
        return Path(decision_file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        sys.exit(f"[{task_id}] reject --decision отклонён: файл решения "
                 f"{decision_file} не прочитан ({exc}); состояние не "
                 f"изменилось")


def _decision_refusal(conn, task_id: str, text: str) -> str | None:
    """Почему файл решения не принят (требования 2, 3, 6, 7); `None` —
    принят. Ссылки и мандат сверяются после разбора формы всего файла."""
    from . import spec_gate_decision as decision
    try:
        decisions = decision.parse(text)
    except decision.DecisionError as exc:
        return str(exc)
    numbers = [number for number, _ in spec_gate_prior_decisions(conn, task_id)]
    for d in decisions:
        name = f"Решение {d['number']}"
        problem = decision.prior_refusal(d["fields"][decision.FIELD_PRIOR],
                                         numbers)
        if problem is not None:
            return f"{name}, поле «{decision.FIELD_PRIOR}»: {problem}"
        problem = decision.mandate_refusal(
            d["fields"][decision.FIELD_TESTS], lambda: _answer_texts(conn, task_id))
        if problem is not None:
            return f"{name}, поле «{decision.FIELD_TESTS}»: {problem}"
    return None


def _spec_gate_reject_text(conn, task_id: str, reason: str,
                           decision_file: str | None) -> str:
    """Текст возврата с гейта SPEC для журнала (SPEC
    01M6KB0SJHDA4D4GNEM7PGZ40P, требования 2-9): файл решения целиком либо
    причина прежней формы с предупреждением. Отказ — `sys.exit`, состояние
    не меняется."""
    from . import spec_gate_decision
    if decision_file is None:
        if spec_gate_decision.starts_with_header(reason):
            sys.exit(f"[{task_id}] reject отклонён: "
                     f"{DECISION_HEADER_REFUSAL} — "
                     f"reject {task_id} --decision <файл>; состояние не "
                     f"изменилось")
        print(f"[{task_id}] {SPEC_GATE_TEXT_WARNING}")
        return reason
    text = _read_decision_file(task_id, decision_file)
    problem = _decision_refusal(conn, task_id, text)
    if problem is not None:
        block = spec_gate_prior_block(conn, task_id)
        sys.exit(f"[{task_id}] reject --decision отклонён: {problem}; "
                 f"состояние не изменилось"
                 + (f"\n{block}" if block else ""))
    return text


def _cmd_reject(conn, task_id: str, reason: str, *,
                decision_file: str | None = None) -> None:
    t = store.get_task(conn, task_id)
    state = t["state"]
    # Раньше проверки `awaiting_human` (требование 10): ключ вне гейта SPEC
    # называется своим отказом в любом состоянии.
    if decision_file is not None and state != "spec_gate":
        sys.exit(f"[{task_id}] reject отклонён: {DECISION_ONLY_ON_SPEC_GATE} "
                 f"(сейчас {state})")
    if state == AWAITING_HUMAN:
        sys.exit(f"[{task_id}] reject отклонён: {AWAITING_HUMAN_HINT}")
    if state == "merge_gate":
        # Возврат из merge_gate (SPEC T052, требование 1, AC-1): один
        # переход в in_dev с причиной Оператора в журнале — не гейт
        # приёмки, accept_rejects её лимитом не считает (AC-7: счётчики
        # итераций других циклов возвратом из merge_gate не трогаются).
        store.set_state(conn, task_id, "in_dev", "operator",
                        expected_state=state,
                        detail=f"возврат из merge_gate: {reason}", review_return=True)
        _maybe_ensure_draft_mr(conn, task_id)
        return
    if state == "verifying":
        # Возврат из verifying (SPEC T079, требование 8, AC-10): тем же
        # приёмом, каким T052 расширила reject на merge_gate — один
        # переход в in_dev, без роста review_iters/accept_rejects.
        # Единственный ручной выход из verifying при красном CI —
        # симметрия инварианта 19 (требование 7): красный CI сам по себе
        # задачу не возвращает, только reject Оператора или потолок
        # ожидания (AC-9).
        store.set_state(conn, task_id, "in_dev", "operator",
                        expected_state=state,
                        detail=f"возврат из verifying: {reason}", review_return=True)
        _maybe_ensure_draft_mr(conn, task_id)
        return
    if state == "spec_gate":
        # Возврат с гейта SPEC (SPEC 01M2YWRB9HWW99R57HWGP2M7MQ,
        # требования 1-4): тем же приёмом, каким T052/T079 расширили
        # reject на merge_gate/verifying — один переход в состояние роли
        # с причиной Оператора в журнале, без роста review_iters/
        # accept_rejects (требование 2: гейт SPEC не расходует ни лимит
        # итераций ревью, ни лимит отказов приёмки — это чужие циклы).
        #
        # `tasks.zones` и `budget_usd` ОТКЛОНЁННОГО SPEC здесь не
        # пишутся (требование 3) — их читает и применяет только
        # `_approve_spec_gate`: принятыми остаются значения последней
        # редакции, которую Оператор действительно принял.
        #
        # Пустая причина — отказ команды (требование 4): без текста
        # аналитику нечего читать в разделе «Причина возврата» его брифа
        # (`brief._return_context`), а запись возврата уже стала бы
        # анкером гейта переделки `auto._role_step_since_state_entry` —
        # задача получила бы обязательный шаг роли без единого слова о
        # том, что в SPEC не так. Отказ — тем же механизмом sys.exit,
        # что и именованный отказ неприменимого состояния ниже.
        # Соседние состояния этой проверки НЕ получают (SPEC «Не
        # входит»): там причина не обязательна и сегодня.
        if decision_file is None and not reason.strip():
            sys.exit(f"[{task_id}] reject на spec_gate требует причины: "
                     f"reject {task_id} \"<причина>\" (сейчас {state})")
        reason = _spec_gate_reject_text(conn, task_id, reason, decision_file)
        # Draft MR тут не заводится: узел `_maybe_ensure_draft_mr` —
        # побочный эффект входа именно в in_dev (SPEC T079, требование 1).
        store.set_state(conn, task_id, "spec_writing", "operator",
                        expected_state=state,
                        detail=f"возврат из spec_gate: {reason}")
        print("  дальше: " + cycle_hint.launch_text(
            conn, task_id, "auto", "(аналитик перепишет SPEC)"))
        return
    if state != "acceptance":
        sys.exit(f"[{task_id}] reject применим только в acceptance, "
                 f"spec_gate, merge_gate или verifying (сейчас {state})")
    rejects = t["accept_rejects"] + 1
    if rejects > config.LIMIT_ACCEPT_REJECTS:
        store.set_state(conn, task_id, "escalated", "fsm",
                        expected_state=state,
                        detail=f"лимит отказов приёмки исчерпан: {reason}", review_return=True)
    else:
        store.set_state(conn, task_id, "in_dev", "operator",
                        expected_state=state,
                        detail=f"приёмка отклонена: {reason}", review_return=True,
                        review_fields={"accept_rejects": rejects})
        _maybe_ensure_draft_mr(conn, task_id)


def cmd_spec_audit(task_id: str, session_id: str | None = None) -> None:
    """`spec-audit <id>` — повторный аудит SPEC командой Оператора (SPEC
    01M4MQAGRWMWR0GFDM9086P3TD, требование 17): задача с гейта SPEC уходит
    в `spec_audit` тем же входом, что из `spec_writing` (потолок из SPEC,
    запись входа), в том числе задача без ТЗ. Счётчик возвратов по `fail`
    команда не сбрасывает. Берёт lease задачи, как прочие команды
    Оператора."""
    lease.run_task_command(task_id, session_id, _cmd_spec_audit)


def _cmd_spec_audit(conn, task_id: str) -> None:
    from .advance_gates import spec_audit
    t = store.get_task(conn, task_id)
    state = t["state"]
    if state != "spec_gate":
        sys.exit(f"[{task_id}] spec-audit применим только на spec_gate "
                 f"(сейчас {state})")
    branch, foreign = artifact_source.resolve(conn, task_id)
    snapshot = _spec_source_snapshot(task_id, branch, foreign)
    spec_text = snapshot.text if snapshot is not None else None
    if _spec_entry_refuses(conn, task_id, t, "manual_audit",
                           spec_text, branch, foreign):
        return
    budget.apply_spec_budget(conn, t, yamlmini.frontmatter(spec_text) or {})
    store.set_state(conn, task_id, spec_audit.STATE, "operator",
                    expected_state=state,
                    detail="повторный аудит SPEC командой Оператора")
    spec_audit.record_entry(conn, task_id, snapshot=snapshot)
    print("  дальше: " + cycle_hint.launch_text(
        conn, task_id, "auto", "(аудитор проверит SPEC)"))


#: Состояния, в которых Оператор меняет набор моделей задачи командой
#: `set-models` (SPEC 01M3YCHS4F08VTV6XX10VF92H3, требование 9): гейты
#: Оператора и эскалация — ни один шаг роли в этот момент не идёт. Пятый
#: случай — пометка `pause` в любом состоянии (`pause.is_paused`).
SET_MODELS_STATES = ("spec_gate", "acceptance", "merge_gate", "escalated")


def cmd_set_models(task_id: str, set_name: str | None) -> None:
    """`set-models <id> <набор>` — смена набора моделей задачи в работе;
    `set_name is None` (`--default`) — снятие набора: следующие шаги идут
    на боевых моделях (SPEC 01M3YCHS4F08VTV6XX10VF92H3, требование 9).

    Новый набор проходит ту же проверку допуска, что `new --set`
    (`models.admitted_set_members`); отказ — без смены набора. Имя и
    состав пишутся в строку задачи одной записью (`store.update_task`), смена — записью журнала
    с прежним и новым набором.

    Lease не берётся: команда разрешена у задачи на паузе, где уже
    идущий шаг держит lease до своего конца (`pause` его не прерывает), а
    правка — одна строка БД, которую шаг читает на своём старте. Идущий
    шаг доходит на прежней модели, следующий — на новой.
    """
    from . import models, pause
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    t = store.get_task(conn, task_id)
    if t["state"] not in SET_MODELS_STATES and not pause.is_paused(t):
        sys.exit(f"[{task_id}] set-models отклонён: задача в состоянии "
                 f"{t['state']}; набор моделей меняется только в "
                 f"состояниях {', '.join(SET_MODELS_STATES)} либо у "
                 f"задачи на паузе (artel.py pause {task_id})")
    previous = models.task_set_name(t) or "без набора"
    if set_name is None:
        store.update_task(conn, task_id, model_set=None,
                          model_set_members=None)
        detail = (f"{previous} → без набора: следующие шаги ролей — на "
                  f"боевых моделях")
        store.journal(conn, task_id, "operator", "набор моделей снят", detail)
        print(f"[{task_id}] набор моделей снят ({detail})")
        return
    try:
        members = models.admitted_set_members(conn, set_name)
    except models.ModelsError as exc:
        sys.exit(f"[{task_id}] set-models отклонён: {exc} — набор задачи "
                 f"не изменён ({previous})")
    store.update_task(conn, task_id, model_set=set_name,
                      model_set_members=json.dumps(members,
                                                   ensure_ascii=False))
    detail = f"{previous} → {set_name}: {models.members_text(members)}"
    store.journal(conn, task_id, "operator", "набор моделей сменён", detail)
    print(f"[{task_id}] набор моделей сменён ({detail})")
