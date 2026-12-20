"""WIP-чекпоинты рабочего дерева задачи: таймаут шага (SPEC T041),
аварийное завершение (SPEC T074), `pause --now` (SPEC T074) и автокоммит
артефактов успешного шага (SPEC T059). Перенесено из orchestrator/runner.py
без изменения поведения (T091, декомпозиция диспетчеров fsm/runner).
"""
import hashlib
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scripts import guard

from . import (config, fixation, gitcmd, project_profile, repo_context, store,
               targets, workspace, yamlmini, zone_lock)

# Критерий допустимости файла первого уровня `acceptance_tests/` (SPEC
# 01M1SAA01YRRTWAVADT2F81RRQ, AC-1): планка приёмки несёт только эти
# имена/расширения непосредственно в `acceptance_tests/` — вложенные
# подкаталоги (кроме `__pycache__`, отфильтрованного раньше `.gitignore`,
# см. `ignored` в `_commit_external_step_artifacts`) и прочие файлы —
# посторонние, инцидент 05.09 (`acceptance_tests/docs/codebase-map.md` из
# `scripts/codebase_map.py`, запущенного с cwd внутри каталога планки).
# Вспомогательные модули планки `_*.py` (`_sandbox.py`, `_util.py`, …) —
# легитимны: регрессия №18 (06.09) — `_util.py` тест-автора P1a был
# вычищен как посторонний, планка стала неисполнимой. hotfix Оператора.
#
# Критерий сам — `guard.is_extraneous_acceptance_test_file` (SPEC
# 01M290PVYG2VJK6442H5BAX9MA, AC-5): раньше здесь жила независимая копия
# той же регулярки, байт-в-байт совпадающая, но не вызов функции —
# подмена `guard.is_extraneous_acceptance_test_file` в тестах (например,
# на время миграции правила) не долетала бы досюда.
_ACCEPTANCE_TESTS_DIR = "acceptance_tests/"

# Действие и префикс детали журнала «посторонние файлы в каталоге планки»
# (SPEC 01M2ARQRDV4YY9TVPHXN2E7136, требование 3) — вынесены константами:
# гейт `fsm_advance.tests_writing` (AC-8) сверяет ПОСЛЕДНЮЮ запись журнала
# визита состояния с этим же действием и извлекает список отброшенных
# файлов из detail по этому же префиксу, не заводя независимую копию
# текста (тот же приём, что уже несёт `STRAY_WORKTREE_FILES_ACTION` ниже).
STRAY_ACCEPTANCE_FILES_ACTION = "посторонние файлы в каталоге планки"
STRAY_ACCEPTANCE_FILES_DETAIL_PREFIX = "в каталоге планки посторонние файлы: "


def _is_stray_acceptance_test_file(task_rel: str, rule=None) -> bool:
    """`task_rel` — путь относительно `tasks/<id>/` (например
    `acceptance_tests/docs/codebase-map.md` или `PLAN.md`). `True` — файл
    внутри `acceptance_tests/`, не входящий в разрешённый набор первого
    уровня; файлы вне `acceptance_tests/` этим правилом не задеты вовсе.
    `rule` — правило планки проекта задачи (SPEC
    01M59KMPG2ZMK10V556VZVQD65, требование 6)."""
    if not task_rel.startswith(_ACCEPTANCE_TESTS_DIR):
        return False
    inner = task_rel[len(_ACCEPTANCE_TESTS_DIR):]
    return guard.is_extraneous_acceptance_test_file(inner, rule)


def _plank_rule(conn, task_id: str):
    """Правило планки проекта задачи; при отказе построения — умолчание
    (оно строже) и запись причины в журнал (SPEC
    01M59KMPG2ZMK10V556VZVQD65, требование 2) — один раз на визит
    `tests_writing` и только в нём (SPEC 01M5AQH8M2DKBV30NBY86J34A7,
    требование 8): планку правит только test_author, а запись на каждом
    чекпоинте каждой роли была шумом журнала."""
    rule = project_profile.plank_rule(store.task_target(conn, task_id))
    if rule.refusal and _plank_default_unjournaled_in_visit(conn, task_id):
        project_profile.journal_plank_default(conn, task_id, "orchestrator",
                                              rule)
    return rule


def _plank_default_unjournaled_in_visit(conn, task_id: str) -> bool:
    """Задача в `tests_writing`, и записи о взятом умолчании правила планки
    после последней «state -> tests_writing» ещё нет (нет такой записи
    перехода — весь журнал считается одним визитом)."""
    if store.task_state(conn, task_id) != "tests_writing":
        return False
    visit = []
    for row in store.task_steps(conn, task_id):
        if row["action"] == "state -> tests_writing":
            visit = []
        else:
            visit.append(row["action"])
    return project_profile.PLANK_RULE_DEFAULT_ACTION not in visit


# RETRO.md первого уровня `tasks/<id>/` — легитимный наравне с
# `guard.TASK_ROOT_ALLOWED_MD` (SPEC 01M290PVYG2VJK6442H5BAX9MA, AC-5):
# сам список guard его не несёт (белый список планки — зона задачи
# 01M28NX43E, не меняется), поэтому исключение — здесь, поверх вызова
# guard, не правкой самого списка.
def _is_extraneous_task_root_file(rel: str) -> bool:
    if rel == "RETRO.md":
        return False
    return guard.is_extraneous_task_root_file(rel)


# Записка шага `NOTE-<роль>.md` (SPEC 01M4RZBPG6EXM74MTBPTEGW2D4, требования
# 3-5): в ссылку документов попадает только записка роли этого шага, и только
# написанная им. Предел хранения — отдельно от потолка брифа
# (`brief.STEP_NOTE_MAX_BYTES`): записка крупнее не сохраняется вовсе.
STEP_NOTE_STORE_MAX_BYTES = 65536
STEP_NOTE_SAVED_ACTION = "записка шага сохранена"
STEP_NOTE_FOREIGN_ACTION = "чужая записка отброшена"
STEP_NOTE_TOO_BIG_ACTION = "записка слишком велика"
STEP_NOTE_CODE_COPY_ACTION = ("записка из рабочей копии кода отброшена: автор "
                              "не определён")
_STEP_NOTE_AUTHORS = {guard.step_note_name(role): role
                      for role in guard.STEP_NOTE_ROLES}
_STEP_NOTE_SAVED_DETAIL_RE = re.compile(
    r"^(?P<role>[a-z_]+): (?P<size>\d+) байт, sha256=(?P<sha256>[0-9a-f]{64})$")


def step_note_saved_detail(role: str, content: bytes) -> str:
    """Деталь записи «записка шага сохранена»: роль, размер в байтах и
    sha256 байтов записки. Бриф доверяет тексту записки только по этому
    sha256 и берёт автора и порядок записок только из разбора детали
    (`parse_step_note_saved`), не из текста записки."""
    return (f"{role}: {len(content)} байт, "
            f"sha256={hashlib.sha256(content).hexdigest()}")


def parse_step_note_saved(detail: str | None) -> dict | None:
    """`{"role", "size", "sha256"}` из детали записи «записка шага
    сохранена»; `None` — деталь не той формы или роль вне
    `guard.STEP_NOTE_ROLES`."""
    found = _STEP_NOTE_SAVED_DETAIL_RE.match(detail or "")
    if found is None or found["role"] not in guard.STEP_NOTE_ROLES:
        return None
    return {"role": found["role"], "size": int(found["size"]),
            "sha256": found["sha256"]}


def _step_note_author(task_id: str, rel: str) -> str | None:
    """Роль-автор записки по пути от корня ссылки (`tasks/<id>/NOTE-<роль>.md`
    первого уровня); `None` — путь не записка шага."""
    prefix = f"tasks/{task_id}/"
    if not rel.startswith(prefix):
        return None
    return _STEP_NOTE_AUTHORS.get(rel[len(prefix):])


def _note_written_by_step(task_id: str, rel: str, content: bytes,
                          baseline_sha: str) -> bool:
    """Записка «написана шагом»: её нет в выкладке начала шага или байты
    расходятся с выкладкой; при пустой фиксации выкладки — с головой ссылки
    (требование 3, AC-8). Сравнение — по sha объекта git, побайтно, без
    декодирования. git не ответил — считается написанной: принять чужую
    неизменённую выкладку за свою нельзя, а отброшенная чужая записка в
    ссылке остаётся прежней."""
    from . import artifact_branch
    rev = baseline_sha or artifact_branch.branch_name(task_id)
    res = artifact_branch.git(task_id, "rev-parse", "--verify", "-q",
                              f"{rev}:{rel}")
    if res is None or res.returncode != 0:
        return True
    blob = hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()
    return res.stdout.strip() != blob


def _filter_step_notes(conn, task_id: str, files: dict[str, bytes],
                       role: str | None, baseline_sha: str
                       ) -> dict[str, bytes]:
    """Записки шага в `files` (требования 3-4): на старте шага (`role is
    None`) роль неизвестна — отбрасывается любая; в конце шага неизменённая
    выкладка остаётся без журнала (её дальше решает конфликт-гвард),
    написанная шагом чужая и своя сверх `STEP_NOTE_STORE_MAX_BYTES` —
    отбрасываются с записью журнала. Остальные файлы шага не задеты."""
    kept: dict[str, bytes] = {}
    from_code_copy, foreign = [], []
    for rel, content in files.items():
        author = _step_note_author(task_id, rel)
        name = rel.rsplit("/", 1)[-1]
        if author is None:
            kept[rel] = content
        elif role is None:
            from_code_copy.append(name)
        elif not _note_written_by_step(task_id, rel, content, baseline_sha):
            kept[rel] = content
        elif author != role:
            foreign.append(name)
        elif len(content) > STEP_NOTE_STORE_MAX_BYTES:
            store.journal(conn, task_id, "orchestrator", STEP_NOTE_TOO_BIG_ACTION,
                          f"{name}: роль {role}, {len(content)} байт > "
                          f"{STEP_NOTE_STORE_MAX_BYTES}")
        else:
            kept[rel] = content
    if from_code_copy:
        store.journal(conn, task_id, "orchestrator", STEP_NOTE_CODE_COPY_ACTION,
                      ", ".join(sorted(from_code_copy)))
    if foreign:
        store.journal(conn, task_id, "orchestrator", STEP_NOTE_FOREIGN_ACTION,
                      f"{', '.join(sorted(foreign))} — написана шагом роли {role}")
    return kept


# Типы артефактов, для которых допустимо удаление правилом «последний
# коммит пути на артефактной ветке — автокоммит ЭТОЙ ЖЕ роли» ниже
# (REVIEW.md 01M1KT0792125J9ZNJNZJ86E9Q итерация 1, замечание R1-F1):
# единственный задокументированный и протестированный сценарий, где
# роль сама убирает СВОЙ файл — QUESTIONS.md после ответа Оператора
# (skills/spec-authoring.md). Frontmatter `type` — сигнал из СОДЕРЖИМОГО
# файла (валидируется guard'ом), не побочный продукт механики коммита,
# как «текст сообщения совпал»: тот сигнал один и тот же и для этого
# сценария, и для реального ПОВТОРНОГО шага ТОЙ ЖЕ роли в ТОМ ЖЕ
# состоянии без намерения что-то удалить (auto-цикл `in_dev`, пока
# PLAN.md не `ready`; `reject` из `acceptance`, возвращающий в `in_dev`
# без смены роли) — там ничто не гарантирует, что роль перепишет файл,
# который хочет сохранить (`orchestrator/brief.py::developer_brief` не
# кладёт содержимое прежнего PLAN.md в промпт, `task_dir` пуст на
# каждом шаге). PLAN.md/REVIEW.md/SPEC.md (`type: plan/review/spec`)
# никогда не кандидаты на удаление этим путём, даже если формально
# совпал автор последнего коммита.
_DELETABLE_ARTIFACT_TYPES = frozenset({"questions"})


def _wip_checkpoint(conn, task_id: str, role: str, message: str, action: str,
                    discard_action: str, discard_detail: str,
                    timeout: bool) -> str:
    """Общая обвязка трёх WIP-чекпоинтов роли — таймаута
    (`commit_timeout_checkpoint`), аварийного завершения
    (`commit_abnormal_checkpoint`) и `pause --now`
    (`commit_pause_now_checkpoint`) — введена рефакторингом R7 (роадмап
    §3, фаза R, CR-2026-09-13-2 ★): три тела различались только текстом
    сообщения коммита/журнала и флагом `timeout`, сама
    последовательность действий (мандат `developer` → `_commit_worktree_
    change` → журнал/`record_fixation`, либо откат вне мандата
    `_discard_out_of_mandate_changes` → `_commit_external_step_artifacts`)
    была построчно одинакова. Логика и её обоснование — целиком в
    докстрингах трёх вызывающих публичных функций (сохранены без
    изменений); здесь — только параметры, которыми они отличаются:

    - `message` — сообщение WIP-коммита кодовой ветки (мандат `developer`),
      уже собранное вызывающей функцией (единственная, у кого текст
      требует дополнительных данных сверх `task_id`/`role`, —
      `commit_abnormal_checkpoint` с параметром `cause`);
    - `action` — текст действия журнала при успешном коммите (мандат
      `developer`);
    - `discard_action` — текст действия журнала при откате WIP вне
      мандата (прочие роли);
    - `discard_detail` — короткая фраза-причина, вставляемая в текст
      детали отката вне мандата (`"после таймаута шага"`,
      `"после аварийного завершения шага"`, `"pause --now"`);
    - `timeout` — флаг, передаваемый в `_commit_external_step_artifacts`
      (`True` только для `commit_timeout_checkpoint`).
    """
    # С этапа 2 ADR-0021 у задачи любого проекта своя рабочая копия на
    # ветке задачи в клоне проекта (`workspace.path`): чекпоинт кода —
    # там же, для внешнего проекта тоже (SPEC 01M42PENCS26D0656X8FR7DFA7,
    # требование 2). До этапа общий `workspace/` внешнего проекта ветки
    # задачи не нёс, и коммитить в нём пульт не мог. Рабочей копии нет
    # (проект без клона, задача без заведённой копии) — пропуск без
    # единого вызова git, как прежде для внешнего проекта.
    target = store.task_target(conn, task_id)
    wt = workspace.path(task_id, target)
    detail = ""
    if not wt.is_dir():
        pass
    elif role == "developer":
        committed, sha, stray, _error, _mandated = _commit_worktree_change(
            conn, task_id, wt, message, exclude=f"tasks/{task_id}",
            own_long_lived=True)
        if stray:
            restore_out_of_bounds_deletions(conn, task_id, role, wt)
        if committed:
            detail = f"{message} (sha {sha})" if sha else message
            store.journal(conn, task_id, "orchestrator", action, detail)
            _record_step_fixation(conn, task_id)
    elif role == "test_author":
        restore_out_of_bounds_deletions(conn, task_id, role, wt)
        detail = _test_author_checkpoint(conn, task_id, role, wt, message,
                                         action, discard_action, discard_detail)
    else:
        restore_out_of_bounds_deletions(conn, task_id, role, wt)
        discarded = _discard_out_of_mandate_changes(wt, task_id)
        if discarded:
            journal_detail = (f"{task_id}: WIP вне мандата роли {role} "
                              f"{discard_detail} откачен — {discarded}")
            store.journal(conn, task_id, "orchestrator", discard_action,
                          journal_detail)

    _commit_external_step_artifacts(conn, task_id, role, target,
                                    timeout=timeout)
    return detail


def commit_timeout_checkpoint(conn, task_id: str, role: str) -> str:
    """WIP-чекпоинт ветки задачи при таймауте шага — без участия Оператора.

    Таймаут обрывает шаг агента посреди работы (SPEC T041, «Контекст»):
    до этой задачи незакоммиченный WIP оставался в рабочем дереве, и
    сверка целостности на следующем `run` (`fixation.check_integrity`)
    честно встречала грязную копию и уводила задачу в `escalated` —
    рестарт решался только руками Оператора (прецеденты T022, T037).
    Здесь ровно то же действие, что раньше делал Оператор вручную,
    автоматически: `git add -A` + `git commit` поверх текущего рабочего
    дерева (оно и есть ветка задачи — роль создаёт и выписывает её
    первым действием миссии, до всякого таймаута).

    Мандат роли (SPEC 01M1NBWTSXEJB24PXR417YF1VA, ANSWER-1): `developer`
    — единственная роль, чей WIP попадает в кодовую ветку, и только по
    путям вне `tasks/<id>/` (та часть переносится в артефактную ветку
    ниже, для ЛЮБОЙ роли, независимо от мандата кода). `analyst`/
    `test_author`/`reviewer` не коммитят в кодовую ветку ничего — их
    WIP вне `tasks/<id>/` откатывается (`_discard_out_of_mandate_changes`)
    с записью в журнал; инцидент-источник — hotfix
    01M1KT0792125J9ZNJNZJ86E9Q (REVIEW.md R2-F1): WIP-заглушка
    реализации `test_author` попала в кодовую ветку безусловным
    `git add -A` без разбора роли. Возвращаемое значение — как и раньше,
    только про КОДОВУЮ ветку (пусто для не-`developer`, AC-2): перенос
    `tasks/<id>/` в артефактную ветку — отдельный, не отражаемый в этом
    `detail` побочный эффект (тот же довод, что раньше был у пустого
    коммита — «нечего коммитить в кодовую ветку»).

    Коммитит, только если реально есть что коммитить (AC-4 — пустой
    коммит не заводится); ничего не коммитит и не журналит при отказе
    git на любом из шагов, а не только при «нечего коммитить» — тихий
    отказ здесь не хуже, чем при таймауте: `check_integrity` следующего
    `run` увидит либо прежнее чистое состояние, либо ту же грязную
    копию, что и до этой задачи, без нового способа сломаться.

    Идентичность коммита — служебная (`fixation.FIXATION_AUTHOR_*`), тем
    же приёмом, что у коммитов ссылки документов (`artifact_branch.
    commit_files`): это действие оркестратора, а не роли и не Оператора,
    поэтому не берёт ни git-конфиг Оператора, ни авторство
    роли. Все git-операции — через `gitcmd`, не через прямой
    `subprocess`/`git` (SPEC требование 7).

    Коммит легитимно сдвигает HEAD ветки задачи мимо `store.set_state` —
    без повторной фиксации (`store.record_fixation`) следующий
    `fixation.check_integrity` увидел бы этот сдвиг как расхождение sha
    с зафиксированным на входе шага и увёл бы рестарт в инцидент
    целостности, ровно то, от чего чекпоинт должен избавить (AC-2).
    `check_integrity`/`fix()` при этом не меняются — фиксация читает их
    как обычно, просто с уже сдвинутым sha.

    Только догфуд (`target == config.DEFAULT_TARGET`, PLAN «Риски»,
    REVIEW.md T041 итерации 1, замечание major). С SPEC T045 (`runner.
    role_cwd`) догфуд-роль работает в СОБСТВЕННОМ worktree задачи
    (`workspace.path`), не в `config.ROOT`, — операции идут через
    `gitcmd.in_repo(workspace.path(task_id), ...)`, тем же приёмом, что
    `fixation._fix_dogfood` уже применяет к сверке чистоты worktree
    (SPEC T048). Коммитить в `config.ROOT` было бы неверно вдвойне — либо
    подхватило бы чужое незакоммиченное состояние главной копии под
    сообщением этой задачи, либо ничего не нашло бы, оставив настоящий
    WIP worktree'а нетронутым (класс-дефект T041×T045, докстринг
    исправлен в T048 — до этой правки функция ошибочно била по ROOT).
    Для внешнего target `check_integrity` смотрит не в workspace, а в
    голову ссылки документов `refs/artifacts/<id>` (`fixation.read`,
    ADR-0021 п.3) — свой workspace ADR-0003 §4 вообще не коммитит
    (тот же довод, что `fsm._dirty_refuses`), поэтому чекпоинт workspace'а
    не решал бы исходную проблему AC-1/AC-2 для внешнего target. Пока
    `targets.yaml` объявляет только догфуд (ADR-0003 3д, «особый случай
    до A7»), эта ветка не задета вживую; расширение на внешний target —
    отдельная задача поверх многотаргетной архитектуры фиксации, не
    точечная правка этой функции.

    Git-обвязка (`add -A` → `diff --cached --quiet` → `commit`) —
    `_commit_worktree_change`, общая с `commit_step_artifacts` (SPEC
    T059): обе функции отличаются только сообщением коммита, текстом
    действия журнала и условием вызова (таймаут здесь, `rc == 0` там).

    Тело — общий приватный помощник `_wip_checkpoint` (рефакторинг R7,
    роадмап §3, фаза R): дословно та же последовательность действий, что
    и раньше, с параметрами этой функции.
    """
    message = f"{task_id}: WIP-чекпоинт после таймаута шага {role}"
    return _wip_checkpoint(
        conn, task_id, role, message,
        action="WIP-чекпоинт после таймаута шага",
        discard_action="WIP-чекпоинт после таймаута шага — откат вне мандата",
        discard_detail="после таймаута шага",
        timeout=True)


TEST_AUTHOR_NOT_COMMITTED_ACTION = "долгоживущие тесты не закоммичены пультом"


def _test_author_own_paths(conn, task_id: str, wt: Path,
                           profile) -> set[str] | None:
    """Пути worktree, которые test_author вправе закоммитить в кодовую
    ветку (SPEC 01M3N3Z1ZHTGMSQZ4SNRYNJ2SJ, требование 1; ADR-0020, п. 7):
    изменённые на этом шаге файлы `tests/test_<префикс задачи>_<имя>.py`
    (Р1), которых нет в базе ветки (`gitcmd.diff_base`), — новые, а пока
    задача в `tests_writing`, ещё и правка/удаление уже закоммиченных своих.
    Вне `tests_writing` — пустое множество: такие файлы после выхода
    фиксирует перечень сумм, и откат здесь — тот же, что для любой роли без
    мандата кода.

    Переименование своё только целиком: и источник, и назначение — свои
    пути. Переименование файла базы в имя с префиксом — нарушение, его
    откатывает `_discard_out_of_mandate_changes` (источник возвращается).

    `None` — git не ответил на статус, базу ветки или её дерево: тогда
    чекпоинт не трогает worktree вовсе (та же тихая деградация, что у
    остального модуля), а не откатывает свою работу роли вслепую.

    Каталог и шаблон своих файлов — из профиля проекта задачи `profile`
    (SPEC 01M551W0TFCT2XRQ71XFXJDKB9, требование 2); `None` — профиля нет
    (проект без `test_profile`): своих файлов нет, умолчания артели не
    подставляются.

    У задачи артели свой ещё и файл модуля из её зон (ADR-0033 пп.7–8; SPEC
    01M8SE352G4BYM2TDH4GHYYN86, требование 3), изменённый или новый в
    worktree, если `guard.appended_test_functions` от байтов базы ветки и
    worktree не даёт ошибок и добавляет хотя бы одну функцию: база — база
    ветки, а не голова, поэтому своя функция, закоммиченная прошлым шагом,
    остаётся добавленной. Прочая правка файла модуля откатывается тем же
    откатом вне мандата."""
    if profile is None:
        return set()
    t = store.get_task(conn, task_id)
    if t["state"] != "tests_writing":
        return set()
    status = gitcmd.in_repo(wt, "status", "--porcelain=v1",
                            "--untracked-files=all")
    if status.returncode != 0:
        return None
    modules = (guard.module_test_files(_declared_zones(t))
               if repo_context.is_artel(store.task_target(conn, task_id))
               else [])
    candidates: set[str] = set()
    changed_modules: list[str] = []
    for line in status.stdout.splitlines():
        rel = line[3:]
        paths = rel.split(" -> ", 1) if line[:1] == "R" and " -> " in rel else [rel]
        if all(profile.is_long_lived(task_id, p) for p in paths):
            candidates.update(paths)
        elif len(paths) == 1 and rel in modules and (wt / rel).is_file():
            changed_modules.append(rel)
    if not candidates and not changed_modules:
        return set()
    repo = workspace.task_repo(task_id)
    base = gitcmd.diff_base(t["branch"], repo=repo)
    if base is None:
        return None
    in_base = gitcmd.ls_tree_files(base, profile.long_lived_dir, repo=repo)
    if in_base is None:
        return None
    own = candidates - set(in_base)
    for rel in changed_modules:
        base_data, ok = base_file_bytes(repo, base, rel)
        if not ok:
            return None
        added, errors = guard.appended_test_functions(
            rel, base_data, (wt / rel).read_bytes())
        if added and not errors:
            own.add(rel)
    return own


def base_file_bytes(repo: Path, base: str, rel: str) -> tuple[bytes | None, bool]:
    """(байты файла `rel` в дереве ревизии `base`, git ответил): `(None,
    True)` — файла там нет; `(None, False)` — git не ответил. Вход правила
    `guard.appended_test_functions` для чекпоинта, артефакта шага и
    предпроверки — байты блоба без декодирования."""
    listed = gitcmd.ls_tree_files(base, rel, repo=repo)
    if listed is None:
        return None, False
    if rel not in listed:
        return None, True
    res = gitcmd.carpentry(repo, ["show", f"{base}:{rel}"], None, text=False)
    if res is None or res.returncode != 0:
        return None, False
    return res.stdout, True


def _test_author_checkpoint(conn, task_id: str, role: str, wt: Path,
                            message: str, action: str, discard_action: str,
                            discard_detail: str) -> str:
    """Мандат test_author на чекпоинте шага (SPEC 01M3N3Z1ZHTGMSQZ4SNRYNJ2SJ,
    требование 1): свои долгоживущие файлы (`_test_author_own_paths`)
    коммитятся в кодовую ветку тем же `_commit_worktree_change`, что у
    developer, всё прочее вне `tasks/<id>/` откатывается с записью в журнал,
    как у любой роли без мандата кода. Откат — ДО коммита: после него
    worktree вне `tasks/<id>/` несёт только свои файлы, и `add -A` не
    подхватит чужого. Возврат — detail коммита кодовой ветки (пусто —
    коммита не было).

    Оба выхода без коммита при непустой работе роли — git не ответил на
    отбор своих путей либо не принял коммит — пишут
    `TEST_AUTHOR_NOT_COMMITTED_ACTION` (SPEC 01M3NMHHAMTFN2BNKBN209E15M,
    дефект А): файл, оставшийся только в рабочей копии, выход из
    `tests_writing` не видит, и отказ «AC-n: нет теста» без этой записи
    не объясним по журналу.

    Каталог и шаблон своих файлов — профиль проекта задачи (SPEC
    01M551W0TFCT2XRQ71XFXJDKB9, требования 2, 5): отказ профиля — тот же
    выход, что молчание git (запись с причиной, worktree не тронут);
    проект без профиля — своих файлов нет, вся правка вне `tasks/<id>/`
    откатывается."""
    decision = project_profile.for_task(conn, task_id)
    if decision.refusal:
        store.journal(conn, task_id, "orchestrator",
                      TEST_AUTHOR_NOT_COMMITTED_ACTION,
                      f"{task_id}: свои долгоживущие файлы роли {role} "
                      f"{discard_detail} не отобраны — {decision.refusal}; "
                      f"worktree не тронут")
        return ""
    own = _test_author_own_paths(conn, task_id, wt, decision.profile)
    if own is None:
        store.journal(conn, task_id, "orchestrator",
                      TEST_AUTHOR_NOT_COMMITTED_ACTION,
                      f"{task_id}: свои файлы "
                      f"{decision.profile.long_lived_dir}/ роли {role} "
                      f"{discard_detail} не отобраны — git не ответил на "
                      f"статус worktree, базу ветки или её дерево; worktree "
                      f"не тронут")
        return ""
    discarded = _discard_out_of_mandate_changes(wt, task_id, keep=own)
    if discarded:
        store.journal(conn, task_id, "orchestrator", discard_action,
                      f"{task_id}: WIP вне мандата роли {role} "
                      f"{discard_detail} откачен — {discarded}")
    if not own:
        return ""
    # Свои отобранные файлы — зона роли в фильтре коммита пульта (SPEC
    # 01M551W0TFCT2XRQ71XFXJDKB9, требование 3): у артели их и так покрывает
    # `tests/` из `config.COMMON_ZONES`, у внешнего проекта каталог профиля
    # может лежать вне зон задачи.
    committed, sha, _stray, error, _mandated = _commit_worktree_change(
        conn, task_id, wt, message, exclude=f"tasks/{task_id}",
        own_zones=sorted(own))
    if not committed:
        # Без операции и текста git запись не объяснима по журналу (SPEC
        # 01M3VFYP4RXBY0BG8D3A0B18HD, требование 4).
        cause = error or "git не принял коммит"
        store.journal(conn, task_id, "orchestrator",
                      TEST_AUTHOR_NOT_COMMITTED_ACTION,
                      f"{task_id}: {', '.join(sorted(own))} роли {role} "
                      f"{discard_detail} не закоммичены в кодовую ветку — "
                      f"{cause}; файлы остались в worktree")
        return ""
    detail = f"{message} (sha {sha})" if sha else message
    store.journal(conn, task_id, "orchestrator", action, detail)
    _record_step_fixation(conn, task_id)
    return detail


# Действие журнала восстановления удалённых файлов (SPEC
# 01M41R4YAM4NGEQXW1FWH7T22M, требование 4) — одно на все роли: по нему
# Оператор находит случай независимо от того, чей это был шаг.
RESTORED_DELETIONS_ACTION = "удалённые вне путей роли файлы восстановлены"

# Сколько путей называет запись журнала: случай 03.10.2026 — 3192 файла,
# запись читают глазами.
_RESTORED_PATHS_SHOWN = 5

# Пути на один вызов `git checkout`: тысячи путей одной командной строкой
# упираются в предел длины argv.
_RESTORE_CHUNK = 200


def _deleted_tracked_paths(wt: Path) -> list[str] | None:
    """Пути HEAD, удалённые в worktree или в индексе (`git status -z`):
    `D` в любой колонке, кроме добавленного и тут же удалённого (`AD` — в
    HEAD его нет), и источник переименования. `None` — git не ответил."""
    res = gitcmd.in_repo(wt, "status", "--porcelain=v1", "-z",
                         "--untracked-files=no")
    if res is None or res.returncode != 0:
        return None
    entries = res.stdout.split("\0")
    deleted = []
    i = 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if len(entry) < 4:
            continue
        code, rel = entry[:2], entry[3:]
        if code[0] in "RC":
            # В `-z` у переименования/копии источник — следующей записью.
            src = entries[i] if i < len(entries) else ""
            i += 1
            if code[0] == "R" and src:
                deleted.append(src)
            continue
        if code[0] == "D" or (code[1] == "D" and code[0] != "A"):
            deleted.append(rel)
    return deleted


def _role_may_delete(task_id: str, role: str, rel: str,
                     zones: list[str], profile=None) -> bool:
    """Путь, удаление которого шагом роли не восстанавливается: свой
    каталог задачи — любой роли; зоны задачи с общими (`_zone_paths`) —
    developer (задача без заявленных зон фильтра не имеет, тот же довод,
    что у `_stray_staged_paths`); свои долгоживущие файлы по профилю
    проекта `profile` — test_author (их судьбу решает
    `_test_author_checkpoint`; SPEC 01M551W0TFCT2XRQ71XFXJDKB9,
    требование 2) и developer (SPEC 01M56GWRJ5NVSR39VNT6QQC7NV,
    требование 3). Профиля нет — своих долгоживущих файлов нет."""
    if zone_lock._paths_overlap(rel, task_dir_zone(task_id)):
        return True
    if role == "developer":
        # Свой долгоживущий файл задачи — зона developer наравне с
        # заявленными (SPEC 01M56GWRJ5NVSR39VNT6QQC7NV, требование 3).
        return (not zones
                or any(zone_lock._paths_overlap(rel, z) for z in zones)
                or (profile is not None and profile.is_long_lived(task_id, rel)))
    if role == "test_author":
        return profile is not None and profile.is_long_lived(task_id, rel)
    return False


def restore_out_of_bounds_deletions(conn, task_id: str, role: str,
                                    wt: Path) -> list[str]:
    """Восстанавливает из HEAD отслеживаемые файлы, удалённые шагом роли
    вне путей, которые ей разрешено менять (SPEC 01M41R4YAM4NGEQXW1FWH7T22M,
    требование 4): 03.10.2026 роли пять раз убирали за собой весь
    отслеживаемый каталог задач рабочей копии, а чекпоинт developer
    коммитит незакоммиченное за роль — массовое удаление ушло бы в ветку.

    Прочим ролям — ДО отката вне мандата: восстановленное не попадает в
    запись отката. developer — ПОСЛЕ `_commit_worktree_change` и только
    когда тот снял со стейджа пути вне зон (`stray`): удаление вне зон
    приходит именно так и в коммит пульта уже не попало, а шаг с чистым
    деревом не платит лишним вызовом git. Удаления внутри разрешённых
    путей (`_role_may_delete`) не трогаются — их судят гейт зон и гейт
    сохранности тестов.

    Журнал — одна запись `RESTORED_DELETIONS_ACTION` на шаг: число
    восстановленных файлов и первые из их путей. Отказ git на статусе —
    тихая деградация, как у остального модуля; отказ на восстановлении —
    в той же записи, с текстом git. Возврат — восстановленные пути."""
    deleted = _deleted_tracked_paths(wt)
    if not deleted:
        return []
    zones = _zone_paths(conn, task_id) if role == "developer" else []
    decision = (project_profile.for_task(conn, task_id)
                if role in ("developer", "test_author") else None)
    profile = decision.profile if decision is not None else None
    doomed = [rel for rel in deleted
              if not _role_may_delete(task_id, role, rel, zones, profile)]
    if zones:
        # Удаление developer по мандату Оператора — правка в пределах
        # разрешённого ему, как удаление в зонах (SPEC
        # 01M446WN0V7JW4NSYQFKTBJ05C, требование 1).
        mandated = _mandate_covered(task_id, doomed)
        doomed = [rel for rel in doomed if rel not in mandated]
    if not doomed:
        return []
    restored, errors = [], []
    for start in range(0, len(doomed), _RESTORE_CHUNK):
        chunk = doomed[start:start + _RESTORE_CHUNK]
        res = gitcmd.in_repo(wt, "--literal-pathspecs", "checkout", "HEAD",
                             "--", *chunk)
        if res is not None and res.returncode == 0:
            restored.extend(chunk)
        else:
            output = "" if res is None else " ".join(
                ((res.stderr or "") + " " + (res.stdout or "")).split())
            errors.append(output or "git не ответил")
    shown = ", ".join(restored[:_RESTORED_PATHS_SHOWN])
    more = len(restored) - _RESTORED_PATHS_SHOWN
    detail = (f"{task_id}: шаг роли {role} удалил отслеживаемые файлы вне "
              f"разрешённых ей путей — восстановлено из HEAD: {len(restored)}"
              + (f"; первые: {shown}" if shown else "")
              + (f" и ещё {more}" if more > 0 else ""))
    if errors:
        detail += (f"; не восстановлено {len(doomed) - len(restored)} — git "
                   f"checkout: {'; '.join(errors)}")
    detail += _multi_refusal_note(decision)
    store.journal(conn, task_id, "orchestrator", RESTORED_DELETIONS_ACTION,
                  detail)
    return restored


def _discard_out_of_mandate_changes(wt: Path, task_id: str,
                                    keep: set[str] = frozenset()) -> str:
    """Откатывает WIP вне `tasks/<id>/` для роли без мандата кода (SPEC
    AC-2/AC-3): трекенные пути — `git checkout --` (буквальный механизм,
    названный критерием приёмки), новые нетрекенные файлы — удаление с
    диска (`checkout --` не властен над путём без истории в git).

    Переименование (`git status` код `R`, REVIEW.md итерация 3, R1-F1) —
    путь НАЗНАЧЕНИЯ обрабатывается как новый: у него, как и у `A`/`?`,
    нет истории в HEAD под этим именем, поэтому `checkout --` для него
    заведомо провалился бы (что раньше и происходило молча) — он
    убирается с диска напрямую. Путь ИСТОЧНИК при этом уже физически
    пропал (`git mv` переместил файл на диске) и восстанавливается
    отдельно, независимо от того, что источник может лежать внутри
    `tasks/<id>/` (частый случай — переименование файла артефактов роли
    наружу): без этого восстановления сам каталог задачи терял бы файл,
    не отражая это ни в каком коммите (порча `tasks/<id>/`, вскрыта
    независимым воспроизведением R1-F1 в этой итерации).

    Возвращает строку для журнала («путь, путь (N строк)») — пустую,
    если вне `tasks/<id>/` ничего не менялось. Число строк — сумма
    add+del `git diff HEAD --numstat` по каждому трекенному пути и длина
    файла (в строках) для каждого нового (включая назначение
    переименования) — тот же смысл «сколько отброшено», что и обычный
    `diff --stat`, посчитанный руками там, где самого коммита для
    `--stat` ещё нет. Восстановленный источник переименования в счётчик
    не входит — он не отброшен, а сохранён.

    Тихая деградация при отказе git на самом статусе — та же мысль, что
    у `_commit_worktree_change`: не откатывать по частям, если даже
    список путей прочитать не удалось.

    `keep` — пути мандата test_author (`_test_author_own_paths`), которые
    не откатываются; переименование остаётся нетронутым, только если в
    `keep` и назначение, и источник.
    """
    task_prefix = f"tasks/{task_id}/"
    status = gitcmd.in_repo(wt, "status", "--porcelain=v1",
                            "--untracked-files=all")
    if status.returncode != 0:
        return ""
    changed = []
    for line in status.stdout.splitlines():
        if not line:
            continue
        code, rel = line[:2], line[3:]
        rename_src = None
        if code[:1] == "R" and " -> " in rel:
            # Переименование: `rel` дальше несёт путь НАЗНАЧЕНИЯ (тот, что
            # фильтруется/откатывается ниже), `rename_src` — путь ИСТОЧНИК,
            # восстанавливаемый отдельно после разбора назначения.
            rename_src, rel = rel.split(" -> ", 1)
        if rel in keep and (rename_src is None or rename_src in keep):
            continue
        if not rel.startswith(task_prefix):
            changed.append((code, rel, rename_src))
    if not changed:
        return ""

    total_lines = 0
    paths = []
    for code, rel, rename_src in changed:
        path = wt / rel
        # Первый символ статуса `A`/`?`/`R` — путь не в HEAD под этим
        # именем: `A`/`?` — застейджен ролью до чекпоинта либо просто
        # новый нетрекенный; `R` — путь назначения переименования, тоже
        # без истории под этим именем. Все три убираются с диска
        # напрямую, а не восстанавливаются из HEAD (`checkout --` не
        # властен над путём без истории).
        new_path = code[:1] in ("A", "?", "R")
        if new_path:
            if path.is_file():
                try:
                    total_lines += len(
                        path.read_text(encoding="utf-8").splitlines())
                except (OSError, UnicodeDecodeError):
                    pass
        else:
            numstat = gitcmd.in_repo(wt, "diff", "HEAD", "--numstat", "--", rel)
            if numstat.returncode == 0 and numstat.stdout.strip():
                parts = numstat.stdout.strip().split("\t")
                for n in parts[:2]:
                    if n.isdigit():
                        total_lines += int(n)
        gitcmd.in_repo(wt, "reset", "-q", "--", rel)
        if new_path:
            if path.exists():
                path.unlink()
        else:
            gitcmd.in_repo(wt, "checkout", "--", rel)
        if rename_src is not None:
            # Источник переименования ЕСТЬ в HEAD (в отличие от
            # назначения) — `reset` возвращает его запись индекса к HEAD
            # (`git mv` застейджил его как удаление), `checkout`
            # восстанавливает содержимое на диске, откуда его физически
            # убрал `git mv`.
            gitcmd.in_repo(wt, "reset", "-q", "--", rename_src)
            gitcmd.in_repo(wt, "checkout", "--", rename_src)
        paths.append(rel)

    return f"{', '.join(paths)} ({total_lines} строк)"


def commit_abnormal_checkpoint(conn, task_id: str, role: str, cause: str) -> str:
    """WIP-чекпоинт при аварийном завершении шага: rc != 0 или обрыв
    stdout-пайпа без таймаута (SPEC T074, требование 3 — расширение
    правила T041 «чекпоинт только на таймауте»: до этой задачи оба
    случая оставляли WIP как есть — rc != 0 сознательно (T041, «не
    входит»), обрыв пайпа с rc=0 попадал под безусловный успешный
    `commit_step_artifacts` и получал сообщение обычного автокоммита,
    неотличимое от штатного успеха шага (см. `tasks/T074/acceptance_tests/
    test_ac9_checkpoint_on_abnormal_step_end.py`, докстринг модуля).

    Сообщение и действие журнала несут слово «чекпоинт» (та же природа,
    что `commit_timeout_checkpoint`) плюс `cause` — короткая пометка
    причины («rc=1», «обрыв потока»), которую вызыватель формирует под
    свой сценарий; `commit_timeout_checkpoint` не тронут — таймаут
    остаётся отдельной веткой со своим прежним сообщением.

    Мандат роли и перенос `tasks/<id>/` в артефактную ветку — дословно
    `commit_timeout_checkpoint` (SPEC 01M1NKTF173WV5CPDZ1C3WW69K,
    REVIEW.md итерация 2, R1-F1 — переоткрыт: правка `commit_timeout_
    checkpoint` для мандата `developer`/отката вне мандата, полученная
    подтяжкой main, не была применена сюда, и материализованный
    `runner.role_cwd` артефакт любой роли, включая роли без мандата
    кода, безусловно коммитился в кодовую ветку на аварийном
    завершении шага — тот же класс, что итерация 1 уже закрывала для
    всех трёх WIP-чекпоинтов). `developer` — код вне `tasks/<id>/`
    (`exclude`), остальные роли — откат WIP вне `tasks/<id>/`
    (`_discard_out_of_mandate_changes`); `tasks/<id>/`, материализованный
    или изменённый на этом шаге, переносится в артефактную ветку
    `_commit_external_step_artifacts` для ЛЮБОЙ роли, а не рукой этой
    функции — единственный путь, каким `tasks/<id>/` попадает в git
    (требование 3).

    Остальное поведение — дословно `commit_timeout_checkpoint`: только
    догфуд, коммитит, только если есть что коммитить, тихая деградация
    без git, общая обвязка `_commit_worktree_change` (SPEC T059), повторная
    фиксация (`store.record_fixation`) — тот же довод, что там.

    Тело — общий приватный помощник `_wip_checkpoint` (рефакторинг R7,
    роадмап §3, фаза R): дословно та же последовательность действий, что
    и раньше, с параметрами этой функции.
    """
    message = (f"{task_id}: WIP-чекпоинт после аварийного завершения шага "
              f"{role} ({cause})")
    return _wip_checkpoint(
        conn, task_id, role, message,
        action="WIP-чекпоинт после аварийного завершения шага",
        discard_action=("WIP-чекпоинт после аварийного завершения шага — "
                        "откат вне мандата"),
        discard_detail="после аварийного завершения шага",
        timeout=False)


def commit_pause_now_checkpoint(conn, task_id: str, role: str) -> str:
    """WIP-чекпоинт при `pause --now` бегущего шага (SPEC T074,
    требования 1 и 3): вызывается `orchestrator.pause.cmd_pause_now`
    ПОСЛЕ того, как процесс шага уже прерван — оркестратор чекпоинтит
    дерево worktree задачи так же, как при таймауте (T041/T059), но из
    ДРУГОГО процесса (того, что выполняет саму `pause --now`), не из
    того, что запускало шаг.

    Сообщение коммита несёт литерал «pause --now» (SPEC, требование 1:
    «пометка причины «pause --now»», AC-3) — им же, а не отдельным
    словом «чекпоинт» в отрыве от причины, ищет пометку приёмочный тест
    (`tasks/T074/acceptance_tests/
    test_ac2_ac3_ac4_ac5_interrupt_sequence.py`).

    Мандат роли и перенос `tasks/<id>/` в артефактную ветку — дословно
    `commit_timeout_checkpoint` (SPEC 01M1NKTF173WV5CPDZ1C3WW69K,
    REVIEW.md итерация 2, R1-F1 — переоткрыт: та же правка, применённая
    к `commit_timeout_checkpoint` подтяжкой main, сюда не долетела —
    материализованный `runner.role_cwd` артефакт любой роли, включая
    роли без мандата кода, безусловно коммитился в кодовую ветку на
    `pause --now`). `developer` — код вне `tasks/<id>/` (`exclude`),
    остальные роли — откат WIP вне `tasks/<id>/`
    (`_discard_out_of_mandate_changes`); `tasks/<id>/` переносится в
    артефактную ветку `_commit_external_step_artifacts` для ЛЮБОЙ роли.

    Остальное — общая обвязка `_commit_worktree_change` (только догфуд,
    коммитит только при реальном diff, тихая деградация без git,
    `store.record_fixation` — та же фиксация, что не даёт следующему
    `fixation.check_integrity` увидеть сдвиг HEAD как инцидент, AC-14).

    Тело — общий приватный помощник `_wip_checkpoint` (рефакторинг R7,
    роадмап §3, фаза R): дословно та же последовательность действий, что
    и раньше, с параметрами этой функции.
    """
    message = f"{task_id}: WIP-чекпоинт pause --now (шаг {role} прерван)"
    return _wip_checkpoint(
        conn, task_id, role, message,
        action="WIP-чекпоинт pause --now",
        discard_action="WIP-чекпоинт pause --now — откат вне мандата",
        discard_detail="pause --now",
        timeout=False)


def _commit_summary(wt: Path, sha: str) -> str:
    """«путь, путь (N строк)» ФАКТИЧЕСКИ закоммиченного `sha` — считает
    `git show --numstat` УЖЕ ПОСЛЕ того, как `_commit_worktree_change`
    применила `exclude` и зонный фильтр (SPEC 01M290PVYG2VJK6442H5BAX9MA,
    R1-F1): предыдущая версия (`_staged_change_summary`) снимала слепок
    индекса ДО зонного фильтра и называла посторонний файл, снятый со
    стейджа и не попавший в коммит, «закоммиченным» — расхождение с
    соседней записью журнала `STRAY_WORKTREE_FILES_ACTION` о том же
    файле. Считать по уже сделанному коммиту, а не по предварительному
    индексу, устраняет расхождение по построению: `sha` называет ровно
    те пути, что реально вошли в дерево коммита.

    Число строк — сумма добавленных и удалённых по `git show --numstat`
    (для нового файла показывает его длину как «добавлено», для правки
    трекенного — обычный add+del). Пустая строка — git не ответил (та
    же тихая деградация, что у `_commit_worktree_change`)."""
    numstat = gitcmd.in_repo(wt, "show", "--numstat", "--format=", sha)
    if numstat.returncode != 0:
        return ""
    paths = []
    total_lines = 0
    for line in numstat.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        added_n, deleted_n, path = parts
        for n in (added_n, deleted_n):
            if n.isdigit():
                total_lines += int(n)
        paths.append(path)
    if not paths:
        return ""
    return f"{', '.join(paths)} ({total_lines} строк)"


def commit_success_checkpoint(conn, task_id: str, role: str) -> str:
    """WIP-коммит кода пультом за роль `developer` на обычном успешном
    (`rc=0`, без таймаута/провала/обрыва потока — эти три случая уже
    покрыты `commit_timeout_checkpoint`/`commit_abnormal_checkpoint`)
    завершении шага, если рабочее дерево осталось грязным вне
    `tasks/<id>/` (SPEC 01M283NC4JJXK7QS68Y9ET8TBK, требования 1-3):
    до этой задачи роль полагалась на то, что закоммитит сама, и при
    невыполнении следующий переход `in_dev -> verifying` отказывал по
    грязной копии с вводящим в заблуждение текстом «PLAN.md не
    закоммичен» (SPEC «Контекст»).

    Мандат — строго `developer` (AC-5), и, В ОТЛИЧИЕ от трёх аварийных
    WIP-чекпоинтов, роль без мандата кода не получает здесь НИ отката
    (`_discard_out_of_mandate_changes`), НИ коммита — немедленный
    `return ""`. Причина: «прежнее поведение» для обычного успешного
    пути (что и требует сохранить AC-5) — это ПОЛНОЕ отсутствие эффекта,
    ни один из трёх аварийных чекпоинтов сегодня не вызывается вне
    таймаута/`rc!=0`/обрыва потока, значит откатывать здесь нечего
    имитировать — до этой задачи тут не было и отката.

    Сообщение коммита и действие журнала — буквальные строки SPEC
    (AC-2/AC-3), не текст соседних WIP-чекпоинтов (та же оговорка, что
    у `commit_abnormal_checkpoint` про `cause`, только здесь текст
    целиком фиксирован, без параметра). `detail` — вывод `_commit_summary`
    ПОСЛЕ коммита (список файлов + число строк, AC-3) плюс `sha`, тем же
    приёмом, что у остальных WIP-чекпоинтов; считается по уже сделанному
    коммиту, а не по индексу до зонного фильтра — иначе посторонний файл,
    снятый со стейджа `_commit_worktree_change`, попал бы в `detail` как
    закоммиченный (SPEC 01M290PVYG2VJK6442H5BAX9MA, R1-F1).

    Любой проект (с этапа 2 ADR-0021 рабочая копия задачи — на её ветке
    в клоне проекта), коммитит, только если реально есть что коммитить
    (`_commit_worktree_change` сам отказывает на пустом diff), тихая
    деградация без git — дословно `commit_timeout_checkpoint`.

    test_author (SPEC 01M3N3Z1ZHTGMSQZ4SNRYNJ2SJ, требование 1) — свой
    мандат и на этом пути: долгоживущие файлы `tests/` с префиксом задачи
    коммитятся, прочее вне `tasks/<id>/` откатывается с записью в журнал
    (`_test_author_checkpoint`) — иначе шаг, завершённый штатно, оставлял
    бы свои файлы незакоммиченными, а чужую правку — на диске.

    Исключение из «никакого эффекта» для прочих ролей — удалённые
    отслеживаемые файлы вне разрешённых роли путей восстанавливаются у
    ЛЮБОЙ роли (`restore_out_of_bounds_deletions`, SPEC
    01M41R4YAM4NGEQXW1FWH7T22M, требование 4): 03.10.2026 роли уборкой
    удаляли весь отслеживаемый каталог задач рабочей копии.
    """
    # Рабочая копия задачи любого проекта (этап 2 ADR-0021, требование 2):
    # тот же довод и тот же пропуск без рабочей копии, что у `_wip_checkpoint`.
    wt = workspace.path(task_id, store.task_target(conn, task_id))
    if not wt.is_dir():
        return ""
    if role != "developer":
        restore_out_of_bounds_deletions(conn, task_id, role, wt)
    if role not in ("developer", "test_author"):
        return ""
    if role == "test_author":
        return _test_author_checkpoint(
            conn, task_id, role, wt,
            f"{task_id}: долгоживущие тесты закоммичены пультом за роль "
            "test_author — шаг завершён",
            action="долгоживущие тесты закоммичены пультом за роль",
            discard_action="чекпоинт шага test_author — откат вне мандата",
            discard_detail="по завершении шага")
    exclude = f"tasks/{task_id}"
    message = (f"{task_id}: код закоммичен пультом за роль developer — "
              "шаг завершён с незакоммиченным кодом")
    committed, sha, stray, _error, mandated = _commit_worktree_change(
        conn, task_id, wt, message, exclude=exclude, own_long_lived=True)
    if stray:
        restore_out_of_bounds_deletions(conn, task_id, role, wt)
    if not committed:
        return ""
    summary = _commit_summary(wt, sha)
    detail = f"{summary} (sha {sha})" if sha else summary
    # Пути по мандату Оператора — отдельно от путей зон (SPEC
    # 01M446WN0V7JW4NSYQFKTBJ05C, требование 5): по записи видно, какие
    # файлы вошли в коммит именно по мандату.
    if mandated:
        detail += f"; по мандату Оператора вне зон: {', '.join(mandated)}"
    store.journal(conn, task_id, "orchestrator", "код закоммичен пультом за роль",
                  detail)
    _record_step_fixation(conn, task_id)
    return detail


def commit_step_artifacts(conn, task_id: str, role: str) -> str:
    """Автокоммит незакоммиченных артефактов роли по завершении успешного
    шага (rc=0), до advance-логики (SPEC T059, требования 1-3).

    Класс «роль завершила шаг rc=0, но не закоммитила артефакт»
    повторился 10 раз (REVIEW.md T041, T044, T045, T048, T051, T052) —
    каждый раз отказ `advance`, инцидент целостности и спасение
    Оператором вручную (`git add && git commit`); спасённый Оператором
    артефакт при этом был неотличим от роль-произведённого —
    `author_role` лгал о происхождении (наблюдение ревьювера T052). Эта
    функция делает то же самое действие сама, служебным коммитом
    оркестраторского авторства (`fixation.FIXATION_AUTHOR_*`), а не
    подделкой авторства роли: журнал несёт `actor=orchestrator`, тем же
    правом, каким оркестратор уже коммитит фиксацию и WIP-чекпоинт
    таймаута.

    Коммитит, только если реально есть что коммитить: роль уже
    закоммитила свои изменения сама → `_commit_worktree_change` не
    находит застейдженного диффа, пустой коммит не заводится и запись в
    журнал не пишется (требование 2). Молча отказывает при отказе git
    на любом из шагов — та же деградация без git, что у
    `commit_timeout_checkpoint` (требование 6).

    Единая логика для ЛЮБОГО target (A7, требование 2 — снятие особого
    случая догфуда): роль-разработчик/ревьювер/test_author пишет
    `tasks/<id>/` в СВОЙ рабочий каталог (`runner.role_cwd`) — она не
    знает об артефактной ветке пульта. `_commit_external_step_artifacts`
    перекладывает то, что роль там написала, в артефактную ветку пульта
    и убирает эти файлы из рабочего каталога — без этого шага первый же
    реальный шаг роли нарушал бы требование 8 (было исправлено этой же
    задачей SPEC T094, REVIEW.md итерация 1, замечание 2: до правки
    функция безусловно пропускала любой target, кроме self, — код
    роли-разработчика оставался лежать в клоне целевого, ничем не
    перенесённый). До A7 self/догфуд нёс собственную ветвь
    (`_commit_worktree_change` в её git-worktree, `workspace.path`) —
    убрана целиком вместе с однобраншевым флоу заведения задачи
    (`catalog._new_dogfood`, тоже убран этой задачей).
    """
    target = store.task_target(conn, task_id)
    return _commit_external_step_artifacts(conn, task_id, role, target)


def _collect_step_artifact_files(workspace_root: Path, task_dir: Path,
                                 existing: list[str]
                                 ) -> tuple[dict[str, bytes], list[str]] | None:
    """Фаза 1/5 `_commit_external_step_artifacts` (рефакторинг R7, роадмап
    §3, фаза R, CR-2026-09-13-2 ★): сбор файлов `task_dir` с диска и
    фильтр по `.gitignore` пульта. Возвращает `(files, existing)` —
    `existing` профильтрован тем же списком игнорируемых путей, что и
    `files` (SPEC 01M1KVG3KSCY47HWXWF5HM0E76, требования 1-2): пути,
    игнорируемые `.gitignore`, никогда не участвуют в автокоммите — ни на
    добавление из рабочего каталога, ни на удаление уже зафиксированной
    ранее записи, симметрично для обоих направлений требования 2 (AC-3).
    `None` — git не ответил на сверку `.gitignore` (та же тихая
    деградация без git, что и у остального модуля, требование 6): не
    коммитить вслепую без гарантии фильтрации, не откатываться на
    безусловный `rglob("*")`.

    Читает файлы БАЙТАМИ, не текстом (REVIEW.md T094 итерация 2,
    замечание 1 — major): раньше `read_text(encoding="utf-8")` молча
    пропускал (`continue`) любой не-UTF8/бинарный файл, а последующий
    `shutil.rmtree` удалял его с диска без следа, даже если он так и не
    попал в артефактную ветку — асимметрия с self-путём
    (`_commit_worktree_change`, настоящий `git add -A`, коммитит любые
    байты). `artifact_branch.write_commit` принимает `bytes` наравне со
    `str` — потери не осталось для ни одного файла, читаемого с диска.

    Источник — `workspace_root` (для self/артели — worktree КОДОВОЙ
    ветки задачи `workspace.path(task_id)`, не
    `config.PROJECTS/<target>/workspace`: пересмотр планки решением
    Оператора 03.09, вариант A второй эскалации задачи A7, канал
    ADR-0012, коммит `9a984c3` — `role_cwd` для self возвращает именно
    этот worktree, T045, и источник автокоммита обязан совпасть с ним
    же, иначе роль пишет в один каталог, а автокоммит ищет в другом),
    разрешённый вызывающей функцией.
    """
    raw_files = {}
    for path in sorted(task_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(workspace_root).as_posix()
        try:
            raw_files[rel] = path.read_bytes()
        except OSError:
            continue
    # `.gitignore` клона проекта задачи (ADR-0021 п.1): каталог задачи
    # назван её id.
    ignored = gitcmd.check_ignore(set(raw_files) | set(existing),
                                  repo=workspace.task_repo(task_dir.name))
    if ignored is None:
        return None
    files = {rel: content for rel, content in raw_files.items()
             if rel not in ignored}
    existing = [rel for rel in existing if rel not in ignored]
    return files, existing


def _journal_stray_step_artifacts(conn, task_id: str, files: dict[str, bytes],
                                  role: str | None, baseline_sha: str = ""
                                  ) -> dict[str, bytes]:
    """Фаза 2/5 `_commit_external_step_artifacts` (рефакторинг R7): журнал
    посторонних файлов планки приёмки и корня `tasks/<id>/`, исключение
    обоих из `files` ДО конфликт-гварда и коммита. Возвращает
    отфильтрованный `files`.

    Посторонние файлы `acceptance_tests/` (SPEC 01M1SAA01YRRTWAVADT2F81RRQ,
    требование 1, AC-1/AC-2) — критерий `_is_stray_acceptance_test_file`
    (тот же список, что называет SPEC: `test_*.py`, `_sandbox.py`,
    `markers.py`, `__init__.py`, `*.md`/`*.txt` первого уровня) — инцидент
    05.09, `scripts/codebase_map.py` с cwd внутри каталога планки оставлял
    `acceptance_tests/docs/codebase-map.md` на диске, и он безусловно
    доезжал до артефактной ветки, откуда красил `guard --all` попыткой
    разбора его как артефакта. Одна запись журнала на весь список
    посторонних файлов шага, не по записи на файл (требование 2, AC-2) —
    цикл только собирает `stray`, сам вызов `store.journal` вне цикла.

    Посторонние файлы первого уровня `tasks/<id>/` (SPEC
    01M1TNN4TMWAQSQ9Y1PW37J5H0, требование 2, AC-4/AC-5/AC-6) — тот же
    приём, но критерий (`_is_extraneous_task_root_file`, тонкая обёртка
    над `guard.is_extraneous_task_root_file`) не независимая копия, а
    вызов `scripts.guard` (единый источник истины с `guard --all`,
    требование 2, AC-5 задачи 01M290PVYG2VJK6442H5BAX9MA — с исключением
    `RETRO.md`, которого сам список guard не несёт): инцидент 06.09,
    рабочие файлы роли (копии карты кодовой базы) в корне `tasks/<id>/`
    доехали до артефактной ветки и main без единой проверки.

    Записки шага (SPEC 01M4RZBPG6EXM74MTBPTEGW2D4, требования 3-4) —
    `_filter_step_notes` после фильтра посторонних файлов: `role` — роль
    шага, `None` на старте шага (`harvest_code_copy_docs`); `baseline_sha` —
    выкладка начала шага, против которой решается «написана шагом».
    """
    task_prefix = f"tasks/{task_id}/"
    # Запись о взятом умолчании — до записи о посторонних файлах: гейт
    # выхода из `tests_writing` сверяет ПОСЛЕДНЮЮ запись визита с ней.
    rule = _plank_rule(conn, task_id)
    stray = sorted(
        rel[len(task_prefix):] for rel in files
        if _is_stray_acceptance_test_file(rel[len(task_prefix):], rule))
    if stray:
        files = {rel: content for rel, content in files.items()
                 if rel[len(task_prefix):] not in stray}
        store.journal(
            conn, task_id, "orchestrator",
            STRAY_ACCEPTANCE_FILES_ACTION,
            f"{STRAY_ACCEPTANCE_FILES_DETAIL_PREFIX}{', '.join(stray)}")

    task_root_stray = sorted(
        rel[len(task_prefix):] for rel in files
        if _is_extraneous_task_root_file(rel[len(task_prefix):]))
    if task_root_stray:
        files = {rel: content for rel, content in files.items()
                 if rel[len(task_prefix):] not in task_root_stray}
        store.journal(
            conn, task_id, "orchestrator",
            "посторонние файлы в каталоге задачи",
            f"в каталоге задачи посторонние файлы: {', '.join(task_root_stray)}")
    return _filter_step_notes(conn, task_id, files, role, baseline_sha)


def _apply_artifact_conflict_guard(conn, task_id: str, files: dict[str, bytes],
                                   existing: list[str], baseline_sha: str,
                                   branch: str) -> dict[str, bytes]:
    """Фаза 3/5 `_commit_external_step_artifacts` (рефакторинг R7):
    конфликт-гвард против `baseline_sha` (SPEC 01M1NKTF173WV5CPDZ1C3WW69K,
    требование 4, AC-6/AC-7). Файл, который на этом шаге НЕ поменялся на
    диске относительно версии, материализованной `runner.role_cwd` на
    СТАРТЕ шага (`tasks.materialized_artifact_sha` — `baseline_sha`), но
    который в артефактной ветке (`branch`) изменился ПОСЛЕ этого старта
    (правка Оператора на гейте между стартом и концом шага, инцидент
    04.09) — исключается из `files`, заводит alert `kind=incident`, и не
    рассматривается на удаление фазой 4 (правка Оператора — не сигнал
    «роль его убрала»). Файл, который роль реально поменяла (диск
    разошёлся с baseline), — конфликта не ловит, коммитится как обычно:
    конфликт по одному файлу не блокирует перенос остальных (AC-7).
    Пустой `baseline_sha` (материализации не было) — гвард не применяется
    вовсе, `files` возвращается как есть.
    """
    from . import alerts
    if not baseline_sha:
        return files
    conflicted = []
    for rel in sorted(set(files) & set(existing)):
        baseline = _artifact_comparison_bytes(task_id, baseline_sha, rel)
        if baseline is None:
            continue  # файл появился на этом шаге — конфликтовать не с чем
        content = files[rel]
        disk = content if isinstance(content, bytes) else content.encode("utf-8")
        if disk != baseline:
            continue  # роль сама поменяла файл — не конфликт, её правка идёт дальше
        current = _artifact_comparison_bytes(task_id, branch, rel)
        if current is not None and current != baseline:
            conflicted.append(rel)
    for rel in conflicted:
        del files[rel]
        alerts.raise_alert(
            conn, task_id, "incident", "checkpoint",
            f"конфликт артефактов: правка в ветке новее рабочего "
            f"каталога — {rel}")
    return files


def _step_artifact_deletion_candidates(conn, task_id: str, role: str, t,
                                       files: dict[str, bytes],
                                       existing: list[str], branch: str,
                                       own_commit_marker: str) -> list[str]:
    """Фаза 4/5 `_commit_external_step_artifacts` (рефакторинг R7):
    кандидаты на удаление среди путей `existing`, отсутствующих в `files`
    после фаз 1-3 (SPEC 01M1KT0792125J9ZNJNZJ86E9Q, требование 4/AC-6).

    Кандидат на удаление — путь, ПОСЛЕДНИЙ коммит которого на
    артефактной ветке `branch` — автокоммит ЭТОЙ ЖЕ роли (по префиксу
    `own_commit_marker`, уникальному для пары task_id/role) — но сам по
    себе этот сигнал совпадает и с реальным ПОВТОРНЫМ шагом ТОЙ ЖЕ роли
    В ТОМ ЖЕ состоянии, где роль файл просто не тронула, не отказалась
    от него (REVIEW.md итерация 1, замечание R1-F1: auto-цикл `in_dev`,
    пока PLAN.md не `ready`; `reject` из `acceptance` — оба возвращают
    роль в `in_dev` с пустым `task_dir`, ничем не гарантируя, что она
    перепишет файл, который хочет сохранить). Второе условие сужает
    кандидата до реально документированного случая: frontmatter `type`
    файла обязан быть в `_DELETABLE_ARTIFACT_TYPES` (сейчас — только
    `questions`, пример — QUESTIONS.md analyst, правило скила
    spec-authoring — «удали QUESTIONS.md» перед новым SPEC.md). Путь,
    последний раз тронутый ДРУГИМ автором (другая роль, PASSPORT.md
    переходов, ANSWER Оператора), или чей `type` не в списке (PLAN.md,
    REVIEW.md, SPEC.md) — никогда не кандидат на удаление здесь,
    независимо от локального отсутствия.

    Сверка `own_commit_marker` — ПРЕФИКСОМ, не точным текстом сообщения
    (SPEC 01M1NBWTSXEJB24PXR417YF1VA, AC-4/AC-5): свой автокоммит любой
    из двух формулировок (обычной и с пометкой «WIP после таймаута»)
    остаётся распознаваемым как «последний коммит пути — автокоммит этой
    же роли», иначе чередование обычных шагов и обрывов по таймауту той
    же роли ломало бы удаление уже на второй итерации.

    Исключение — удаление файлов `acceptance_tests/` ДО фиксации лока
    (SPEC 01M1NKTF173WV5CPDZ1C3WW69K, требование 7/AC-13/AC-14/AC-15):
    planка приёмки ещё не зафиксирована, значит она ещё не «чужая», её
    меняет сам test_author — тесты `acceptance_tests/*.py` не несут
    frontmatter вовсе (`_DELETABLE_ARTIFACT_TYPES` их никогда не увидит),
    но до фиксации лока планка ещё правится самим test_author'ом — её
    удаление им же обязано доехать до ветки тем же коммитом, без
    повторной попытки (канарейка v2). После лока (AC-14)
    `tests_locked_sha` уже не пуст — эта ветка не срабатывает, прежнее
    правило (только `type: questions`) остаётся в силе.
    """
    from . import artifact_branch
    removed = []
    for rel in sorted(set(existing) - set(files)):
        subject = artifact_branch.git(task_id, "log", "-1", "--format=%s",
                                      branch, "--", rel)
        if not (subject is not None and subject.returncode == 0
                and subject.stdout.strip().startswith(own_commit_marker)):
            continue
        content, _ = artifact_branch.show(task_id, branch, rel)
        meta = yamlmini.frontmatter(content) if content is not None else None
        deletable = meta is not None and meta.get("type") in _DELETABLE_ARTIFACT_TYPES
        if not deletable and role == "test_author" and t["state"] == "tests_writing" \
                and not t["tests_locked_sha"] \
                and rel.startswith(f"tasks/{task_id}/acceptance_tests/"):
            deletable = True
        if deletable:
            removed.append(rel)
    return removed


def _same_as_ref(task_id: str, files: dict[str, bytes]) -> bool:
    """Каждый файл `files` совпадает байтами с тем же путём головы ссылки
    документов задачи. Нечитаемый путь (нет в ссылке, git не ответил) или
    нетекстовое содержимое — расхождение: коммит решает узел записи."""
    from . import artifact_branch
    branch = artifact_branch.branch_name(task_id)
    for rel, content in files.items():
        data = _artifact_comparison_bytes(task_id, branch, rel)
        if data is None or data != content:
            return False
    return True


def _docs_ref_drift(conn, task_id: str, what: str) -> bool:
    """`True` — голова ссылки документов разошлась с `tasks.fixed_sha`
    (`fixation.ref_drift`, общий узел сверки записей пульта) и запись
    чекпоинта `what` не выполняется; запись журнала уже сделана.

    Каждая запись пульта в ссылку перефиксирует её сама; расхождение к
    концу шага — запись мимо пульта, то есть ролью (ADR-0021 п.7,
    ANSWER-1 задачи 01M409YKM3QE5KVRGV0G94F5ZC). Автокоммит и чекпоинты
    шага такую голову не перефиксируют: иначе подмена стала бы
    зафиксированным состоянием, а сверка на старте следующего шага её бы
    не увидела. Голова не прочитана — тоже без перефиксации: прежняя
    фиксация остаётся, сверка на старте шага откажет fail-closed."""
    drift = fixation.ref_drift(conn, task_id)
    if drift is None:
        return False
    fixation.journal_drift(conn, task_id, drift, "orchestrator", what)
    return True


DOCS_REF_MOVED_ACTION = fixation.DOCS_REF_INCIDENT_ACTION
CODE_COPY_DOCS_DROPPED_ACTION = "документы задачи убраны из рабочей копии кода"


def _take_code_copy_docs(conn, task_id: str, code_root: Path, stray: Path,
                         existing: list[str]) -> dict[str, bytes]:
    """Файлы `tasks/<id>/` рабочей копии кода `code_root` (`stray`) — в
    память, сам каталог — прочь с диска (ADR-0021, этап 1, AC-2) с записью
    журнала. Пути — от корня ссылки (`tasks/<id>/…`), `.gitignore` пульта
    отфильтрован тем же сбором, что и у каталога документов. Git не ответил
    на сверку `.gitignore` — каталог всё равно убирается, в ссылку из него
    ничего не идёт (та же тихая деградация без git, что и у остального
    модуля)."""
    from . import acceptance
    if not stray.is_dir():
        return {}
    names = sorted(p.relative_to(stray).as_posix()
                   for p in stray.rglob("*") if p.is_file())
    collected = _collect_step_artifact_files(code_root, stray, existing)
    acceptance.drop_from_code_copy(task_id, code_root)
    if names:
        store.journal(conn, task_id, "orchestrator",
                      CODE_COPY_DOCS_DROPPED_ACTION,
                      f"{stray}: {', '.join(names)}"
                      + ("" if collected is not None
                         else " (git не ответил, в ссылку не перенесены)"))
    return collected[0] if collected is not None else {}


CODE_COPY_DOCS_AT_START_MESSAGE = "документы из рабочей копии кода на старте шага"


def harvest_code_copy_docs(conn, task_id: str, target: str
                           ) -> dict[str, bytes]:
    """`tasks/<id>/` рабочей копии кода на СТАРТЕ шага — в ссылку документов
    тем же узлом, что и автокоммит в конце шага (фильтр посторонних файлов,
    конфликт-гвард против выкладки прошлого шага, коммит только при
    изменении), и прочь с диска (ADR-0021, этап 1, AC-2). Без этого
    выкладка на старте (`runner.role_cwd`) убирала бы каталог раньше, чем
    сбор в конце шага его увидит: файл, оставленный там между шагами
    (прежнее правило путей HOME роли, прерванный шаг на старом коде),
    терялся бы молча.

    Возвращает файлы, прошедшие фильтры (`{tasks/<id>/…: bytes}`):
    `runner.role_cwd` кладёт их в каталог документов, если выкладка из
    ссылки не состоялась (git не ответил, ссылки нет, ссылка сдвинута мимо
    пульта) — иначе они снова пропали бы до запуска роли."""
    from . import artifact_branch
    code_root = workspace.path(task_id, target)
    stray = code_root / "tasks" / task_id
    if not stray.is_dir():
        return {}
    branch = artifact_branch.branch_name(task_id)
    existing = artifact_branch.ls_tree(task_id, branch, f"tasks/{task_id}") or []
    files = _take_code_copy_docs(conn, task_id, code_root, stray, existing)
    # Роль шага здесь неизвестна: записка уходит в ссылку только
    # автокоммитом шага своей роли (SPEC 01M4RZBPG6EXM74MTBPTEGW2D4,
    # требование 4).
    files = _journal_stray_step_artifacts(conn, task_id, files, None)
    if not files:
        return {}
    if _docs_ref_drift(conn, task_id, "документы рабочей копии кода не "
                                      "перенесены в ссылку на старте шага"):
        return files
    baseline_sha = store.get_task(conn, task_id)["materialized_artifact_sha"] or ""
    files = _apply_artifact_conflict_guard(conn, task_id, files, existing,
                                           baseline_sha, branch)
    _commit_step_artifacts_to_branch(
        conn, task_id, files, [],
        f"{task_id}: {CODE_COPY_DOCS_AT_START_MESSAGE} (автокоммит оркестратора)",
        stray)
    return files


def _merge_code_copy_docs(conn, task_id: str, files: dict[str, bytes],
                          stray_files: dict[str, bytes],
                          baseline_sha: str, existing: list[str],
                          docs_dir_present: bool) -> dict[str, bytes]:
    """`files` каталога документов плюс `stray_files` рабочей копии кода.
    Совпавший путь берётся из рабочей копии кода, если файл каталога
    документов роль не трогала (байты как в выкладке `baseline_sha`); если
    роль правила оба — главный каталог документов, расхождение пишется в
    журнал.

    Путь ссылки (`existing`), которого нет в каталоге документов, роль там
    удалила или переименовала: его копия в рабочей копии кода (копию
    планки для прогона велит делать миссия шага) — устаревшая, не новый
    документ, и в ссылку не возвращается (REVIEW итерации 1, R1-F2). Без
    каталога документов удаления не было — берётся всё из рабочей копии
    кода."""
    merged = dict(files)
    kept = []
    deleted = []
    known = set(existing)
    for rel, content in stray_files.items():
        own = files.get(rel)
        if own is None and docs_dir_present and rel in known:
            deleted.append(rel)
            continue
        if own is not None and own != content \
                and not _same_as_commit(task_id, baseline_sha, rel, own):
            kept.append(rel)
            continue
        merged[rel] = content
    if kept:
        store.journal(conn, task_id, "orchestrator",
                      CODE_COPY_DOCS_DROPPED_ACTION,
                      "правлены и в каталоге документов, и в рабочей копии "
                      f"кода — взята версия каталога документов: "
                      f"{', '.join(sorted(kept))}")
    if deleted:
        store.journal(conn, task_id, "orchestrator",
                      CODE_COPY_DOCS_DROPPED_ACTION,
                      "удалены ролью в каталоге документов — копия в "
                      f"рабочей копии кода в ссылку не возвращена: "
                      f"{', '.join(sorted(deleted))}")
    return merged


def _artifact_comparison_bytes(task_id: str, rev: str, rel: str) -> bytes | None:
    """SPEC сравнивается без потерь; остальные документы — как прежде."""
    from . import artifact_branch
    if rel == f"tasks/{task_id}/SPEC.md":
        data, _ = artifact_branch.show_bytes(task_id, rev, rel)
        return data
    text, _ = artifact_branch.show(task_id, rev, rel)
    return text.encode("utf-8") if text is not None else None


def _same_as_commit(task_id: str, sha: str, rel: str, content: bytes) -> bool:
    """`content` совпадает байтами с путём `rel` коммита `sha` ссылки
    документов задачи; нет `sha`, нет пути или git не ответил — `False`."""
    if not sha:
        return False
    data = _artifact_comparison_bytes(task_id, sha, rel)
    return data is not None and data == content


def _record_step_fixation(conn, task_id: str) -> None:
    """`store.record_fixation` чекпоинта шага — кроме случая, когда голова
    ссылки документов разошлась с фиксацией (`_docs_ref_drift`): тогда
    фиксация остаётся прежней, расхождение увидит сверка на старте
    следующего шага."""
    if _docs_ref_drift(conn, task_id, "фиксация чекпоинта шага не обновлена"):
        return
    store.record_fixation(conn, task_id)


def _commit_step_artifacts_to_branch(conn, task_id: str, files: dict[str, bytes],
                                     removed: list[str], message: str,
                                     task_dir: Path) -> str:
    """Фаза 5/5 `_commit_external_step_artifacts` (рефакторинг R7): коммит
    `files`/`removed` в артефактную ветку пульта
    (`orchestrator/artifact_branch.py`, тот же приём, что уже несёт
    `catalog._new_external_artifact_branch`), очистка `task_dir` в рабочем
    каталоге роли и push. Пустой результат обеих фаз 1-4 (`not files and
    not removed`) — нечего коммитить, тот же довод, что и у догфудной
    ветки. Отказ `artifact_branch.commit_files` (`not commit_sha`) — та же
    тихая деградация без git, что и у остального модуля.

    Каталог роли (`task_dir`) очищается ПОСЛЕ успешного коммита —
    следующий шаг роли не увидит чужого прошлого содержимого как своё
    незакоммиченное, а кодовая ветка не подхватит `tasks/<id>/` ни одним
    будущим коммитом роли (SPEC T094, требование 8: «кодовая ветка
    task/* свободна от артефактов задачи»).

    Отправку ссылки документов в origin делает сам узел записи
    (`artifact_branch.commit_files`, ADR-0021 п.3): отказ журналируется
    классифицированной причиной и досылается на следующем переходе.
    """
    from . import artifact_branch
    if not files and not removed:
        return ""
    # Коммит только при изменении (ADR-0021, этап 1): выкладка каталога
    # документов, не тронутая ролью, не заводит пустой коммит и не
    # перефиксирует ссылку.
    if not removed and _same_as_ref(task_id, files):
        shutil.rmtree(task_dir, ignore_errors=True)
        return ""
    commit_sha = artifact_branch.commit_files(task_id, files, message,
                                              remove=removed)
    if not commit_sha:
        return ""
    shutil.rmtree(task_dir, ignore_errors=True)
    detail = f"{message} (артефактная ветка, sha {commit_sha})"
    if removed:
        detail += f"; удалено: {', '.join(removed)}"
    store.journal(conn, task_id, "orchestrator",
                  "автокоммит артефактов шага (артефактная ветка)", detail)
    store.record_fixation(conn, task_id)
    return detail


def _commit_external_step_artifacts(conn, task_id: str, role: str,
                                    target: str, timeout: bool = False) -> str:
    """`commit_step_artifacts` для любого target (SPEC T094, требование
    8, AC-9): `tasks/<id>/`, написанный ролью в её рабочем каталоге,
    коммитится плотницки в артефактную ветку пульта и убирается ОТТУДА.

    Каталога нет или он пуст — роль ничего не написала на этом шаге
    (например, чисто код без правки артефакта) — не отказ, тот же довод,
    что и у догфудной ветки («нечего коммитить»).

    Разбита рефакторингом R7 (роадмап §3, фаза R, CR-2026-09-13-2 ★) на
    пять фаз с явными аргументами — подробности каждой фазы в её
    собственном докстринге:

    1. `_collect_step_artifact_files` — сбор файлов с фильтром `.gitignore`;
    2. `_journal_stray_step_artifacts` — журнал посторонних файлов планки
       и корня;
    3. `_apply_artifact_conflict_guard` — конфликт-гвард против baseline;
    4. `_step_artifact_deletion_candidates` — кандидаты на удаление по
       `own_commit_marker`;
    5. `_commit_step_artifacts_to_branch` — коммит в артефактную ветку.

    `timeout=True` (SPEC 01M1NBWTSXEJB24PXR417YF1VA, AC-4/AC-5) —
    `commit_timeout_checkpoint` зовёт этой веткой: тот же перенос, что и
    при штатном завершении шага, но сообщение коммита артефактной ветки
    несёт пометку «WIP после таймаута», чтобы читатель истории отличил
    «роль успела сама» от «оркестратор подобрал WIP после обрыва».
    """
    from . import acceptance, artifact_branch
    code_root = workspace.path(task_id, target)
    stray = code_root / "tasks" / task_id
    workspace_root = artifact_branch.docs_root(target)
    task_dir = workspace_root / "tasks" / task_id
    branch = artifact_branch.branch_name(task_id)
    # Документы задачи в рабочей копии кода вне прогона не лежат (ADR-0021,
    # этап 1): `tasks/<id>/`, оставленный там ролью (прежнее правило путей
    # HOME роли, песочница теста), читается в память и убирается; в ссылку
    # он идёт вместе с каталогом документов ниже. Дерево ссылки без такого
    # каталога читается позже — после ранних возвратов, как и прежде.
    existing = None
    stray_files: dict[str, bytes] = {}
    if stray.is_dir():
        existing = artifact_branch.ls_tree(task_id, branch, f"tasks/{task_id}") or []
        stray_files = _take_code_copy_docs(conn, task_id, code_root, stray,
                                           existing)
    if not task_dir.is_dir() and not stray_files:
        return ""
    # Каталог документов не переносится и остаётся на диске: сверка на
    # старте следующего шага остановит задачу инцидентом целостности.
    if _docs_ref_drift(conn, task_id, f"автокоммит каталога документов "
                                      f"{task_dir} не выполнен"):
        return ""

    own_commit_marker = f"{task_id}: артефакты шага {role} (автокоммит оркестратора"
    message = (f"{own_commit_marker}, WIP после таймаута)" if timeout
              else f"{own_commit_marker})")
    if existing is None:
        existing = artifact_branch.ls_tree(task_id, branch, f"tasks/{task_id}") or []

    collected = _collect_step_artifact_files(workspace_root, task_dir, existing)
    if collected is None:
        return ""
    files, existing = collected
    t = store.get_task(conn, task_id)
    baseline_sha = t["materialized_artifact_sha"] or ""
    docs_dir_present = task_dir.is_dir()
    files = _merge_code_copy_docs(conn, task_id, files, stray_files,
                                  baseline_sha, existing, docs_dir_present)

    files = _journal_stray_step_artifacts(conn, task_id, files, role,
                                          baseline_sha)

    files = _apply_artifact_conflict_guard(conn, task_id, files, existing,
                                           baseline_sha, branch)

    # Без каталога документов отсутствие файла ссылки в `files` не значит,
    # что роль его удалила: рабочая копия кода несёт только написанное ролью.
    removed = (_step_artifact_deletion_candidates(
        conn, task_id, role, t, files, existing, branch, own_commit_marker)
        if docs_dir_present else [])

    # «Написана шагом» решается до коммита: при пустой выкладке сравнение
    # идёт с головой ссылки, а коммит её сдвинет.
    saved_notes = [content for rel, content in sorted(files.items())
                   if _step_note_author(task_id, rel) == role
                   and _note_written_by_step(task_id, rel, content, baseline_sha)]
    detail = _commit_step_artifacts_to_branch(conn, task_id, files, removed,
                                              message, task_dir)
    if detail:
        for content in saved_notes:
            store.journal(conn, task_id, "orchestrator", STEP_NOTE_SAVED_ACTION,
                          step_note_saved_detail(role, content))
    return detail


def commit_pull_checkpoint(conn, task_id: str, wt: Path) -> str:
    """WIP-чекпоинт worktree задачи перед `git merge` в `fsm._pull_main_or_
    escalate` (SPEC 01M1RA0R9AH9RBAHD4A2Z5SEWQ, требование 2, AC-2/AC-3/
    AC-5): незакоммиченный код вне `tasks/<id>/`, оставшийся после
    отбрасывания `docs/codebase-map.md` (вызывающий код делает это
    отдельным `checkout --` до вызова этой функции — иначе изменённая
    карта попала бы в этот коммит вместо того, чтобы быть отброшенной),
    коммитится тем же приёмом, что и остальные три WIP-чекпоинта
    (`_commit_worktree_change`).

    Мандат — безусловно `developer` (SPEC требование 2: «мандат кода в
    этом worktree всегда у developer — единственной роли, чей WIP
    попадает в кодовую ветку»): в отличие от `commit_timeout_checkpoint`/
    `commit_abnormal_checkpoint`/`commit_pause_now_checkpoint`, здесь нет
    параметра `role` и ветки отката для прочих ролей — подтяжка main
    (все три точки вызова: `in_dev -> review`, `acceptance -> merge_gate`,
    `merge_gate -> done`) идёт над worktree кодовой ветки задачи, куда
    только код `developer` и попадает.

    Не проверяет `store.task_target`/не разрешает `wt` сама — вызывающий
    код (`fsm._pull_main_or_escalate`) уже получил `wt` от `workspace.
    ensure` для КОНКРЕТНОГО target'а задачи, в отличие от остальных трёх
    чекпоинтов, которые сами решают, чей worktree им коммитить (только
    догфуд, PLAN «Риски» тех задач). Пустая строка — нечего коммитить или
    git не ответил (та же тихая деградация, что и у остальных
    WIP-чекпоинтов).

    Посторонний файл вне зон задачи (SPEC 01M290PVYG2VJK6442H5BAX9MA,
    AC-1/AC-3) отменяет коммит ЦЕЛИКОМ, не только сам посторонний путь —
    `_commit_worktree_change(..., refuse_on_stray=True)`: вызывающий код
    (`orchestrator/pull.py::_clean_worktree_before_merge`) обязан отказать
    всей подтяжке, не просто исключить файл, как остальные три
    WIP-чекпоинта. Возврат всё равно `str` (пустая строка и на «нечего
    коммитить», и на этот отказ) — контракт зафиксирован существующими
    `tests/test_timeout_checkpoint.py::CommitPullCheckpointTest`; сам факт
    отказа и список посторонних путей вызывающий код читает по СВЕЖЕЙ
    записи журнала `STRAY_WORKTREE_FILES_ACTION` (тот же приём отсечки,
    что `auto._run_paused_refusal`), не по возврату этой функции.
    """
    message = f"{task_id}: WIP-чекпоинт перед подтяжкой main"
    committed, sha, _stray, _error, _mandated = _commit_worktree_change(
        conn, task_id, wt, message, exclude=f"tasks/{task_id}",
        refuse_on_stray=True, own_long_lived=True)
    if not committed:
        return ""
    detail = f"{message} (sha {sha})" if sha else message
    store.journal(conn, task_id, "orchestrator",
                  "WIP-чекпоинт перед подтяжкой main", detail)
    _record_step_fixation(conn, task_id)
    return detail


# Действие журнала «посторонние файлы в worktree» (SPEC
# 01M290PVYG2VJK6442H5BAX9MA, AC-2): единая запись на шаг, не по записи
# на файл — `_commit_worktree_change` пишет её сама, все четыре
# WIP-чекпоинта делят один и тот же текст. Публичное имя — `pull.py`
# читает его же, отличая отказ AC-3 от прочих исходов журнала (её
# собственный контракт возврата не меняется, см. `commit_pull_checkpoint`).
STRAY_WORKTREE_FILES_ACTION = "посторонние файлы в worktree"


def task_dir_zone(task_id: str) -> str:
    """Собственный каталог задачи `tasks/<task_id>/` — зона, общая для
    WIP-чекпоинтов (`_zone_paths` ниже) и довеска неотслеживаемых файлов
    гейта зон (`fsm_advance._zones_gate`, SPEC
    01M2B6JNFD381MZT70CVB5NJQC, требование 1): материализованная планка
    приёмки (`acceptance.materialize_from_branch`) остаётся в worktree
    неотслеживаемой между стартом и концом подтяжки главной ветки — без
    единого источника этого правила оба места самостоятельно решали бы,
    что такое «свой каталог задачи», и могли бы разойтись."""
    return f"tasks/{task_id}/"


def _zone_paths(conn, task_id: str) -> list[str]:
    """Зоны, в пределах которых WIP-чекпоинт вправе коммитить путь
    worktree (SPEC 01M290PVYG2VJK6442H5BAX9MA, AC-1): объявленные `zones`
    + `zones_extension` задачи, `config.COMMON_ZONES` и собственный
    каталог `tasks/<id>/` (`task_dir_zone`). Мандат Оператора на пути вне
    зон сюда не вливается — его поверх применяет `_mandate_covered`.

    Задача, ни разу не заявившая зону (`zones` и `zones_extension` оба
    пусты — SPEC старой версии до `guard.requires_zones`, либо тестовая
    фикстура мимо гейта SPEC) — пустой список: `_stray_staged_paths`
    в этом случае не применяет фильтр вовсе, тем же доводом, что уже
    несёт `fsm_advance._zones_gate` («задача без заявленной зоны вовсе —
    гейт не звонится») — иначе любой путь старой задачи, ничего не
    заявившей, стал бы посторонним."""
    declared = _declared_zones(store.get_task(conn, task_id))
    if not declared:
        return []
    return declared + list(config.COMMON_ZONES) + [task_dir_zone(task_id)]


def _declared_zones(t) -> list[str]:
    """Заявленные зоны строки задачи: `zones` и `zones_extension`."""
    raw = ",".join(p for p in (t["zones"], t["zones_extension"]) if p)
    return [p.strip() for p in raw.split(",") if p.strip()]


def _stray_staged_paths(wt: Path, zones: list[str]) -> list[str] | None:
    """Застейдженные пути (`git diff --cached --name-only`), не покрытые
    ни одной зоной `zones` — с учётом вложенности файл/каталог, тем же
    правилом, что `zone_lock._paths_overlap` (SPEC 01M290PVYG2VJK6442H5BAX9MA,
    AC-1). `zones` пуст — пустой список без единого вызова git: фильтр не
    применяется вовсе (см. `_zone_paths`). `None` — git не ответил на сам
    `diff --cached`.

    `--no-renames`: с распознаванием переименований `git mv` пути вне зон
    в путь зоны дал бы только имя назначения, и удаление источника ушло бы
    в коммит пульта мимо восстановления удалений вне зон (SPEC
    01M56GWRJ5NVSR39VNT6QQC7NV, требование 5). Без него источник —
    отдельный удалённый путь, посторонний наравне с прочими."""
    if not zones:
        return []
    res = gitcmd.in_repo(wt, "diff", "--cached", "--name-only", "--no-renames")
    if res is None or res.returncode != 0:
        return None
    stray = []
    for rel in res.stdout.splitlines():
        rel = rel.strip()
        if rel and not any(zone_lock._paths_overlap(rel, z) for z in zones):
            stray.append(rel)
    return stray


def _multi_refusal_note(decision) -> str:
    """Причина отказа `for_task` записи из нескольких компонентов для
    записи журнала чекпоинта (SPEC 01M5JGSAANR1NZYQD4FCSVE48Y, требование
    2): своих долгоживущих файлов нет — почему. У прочих записей и без
    отказа — пусто, запись прежняя."""
    if decision is None or not decision.refusal or \
            not project_profile.is_multi(decision.target):
        return ""
    return f"; профиль тестов задачи: {decision.refusal}"


def _own_long_lived(conn, task_id: str, paths: list[str]) -> list[str]:
    """Подсписок `paths` вне зон задачи — свои долгоживущие файлы задачи по
    профилю проекта (`Profile.is_long_lived`; SPEC
    01M56GWRJ5NVSR39VNT6QQC7NV, требования 1-2): тот же источник, что у
    гейта зон (`advance_gates.zones`), — иначе гейт признавал бы файл
    зоной, а коммит пульта снимал бы его со стейджа. Проект без профиля
    (`skip`) или с непрочитанным (`refusal`) — своих файлов нет, зоны не
    расширяются (требование 7). Пустой `paths` — без чтения профиля."""
    if not paths:
        return []
    profile = project_profile.for_task(conn, task_id).profile
    if profile is None:
        return []
    return [p for p in paths if profile.is_long_lived(task_id, p)]


def _mandate_covered(task_id: str, paths: list[str]) -> list[str]:
    """Подсписок `paths` вне зон задачи, покрытый мандатом Оператора
    «Расширение зон разрешено: …» (SPEC 01M446WN0V7JW4NSYQFKTBJ05C,
    требования 1-3): коммит пульта считает такой путь своим.

    Источник мандата — тот же узел, что у гейта зон (`zones.
    _answer_zones_mandate` на ссылке документов задачи, с его правилом
    исключения ANSWER, закоммиченного автокоммитом шага роли), а покрытие —
    его же формулой `_touches_zone`: своя копия разбора или своё правило
    вложенности развели бы гейт и коммит пульта первой же правкой — ровно
    расхождение, ради которого задача заведена. Отложенный импорт: `zones`
    сам импортирует этот модуль.

    Защищённый путь мандатом не покрывается: гейт зон отклоняет его
    безусловно, мандат на расширение зон — не мандат на правку
    защищённого пути. Пустой `paths` — без единого вызова git: шаг без
    путей вне зон не платит чтением ссылки документов. Git не ответил на
    чтение ссылки — мандата нет, прежнее поведение."""
    if not paths:
        return []
    from . import artifact_branch
    from .advance_gates import zones
    mandate = sorted(zones._answer_zones_mandate(
        artifact_branch.branch_name(task_id), task_id))
    if not mandate:
        return []
    return [p for p in paths if not config.is_protected_path(p)
            and zones._touches_zone(p, mandate)]


# Действие журнала «git отказал коммиту пульта» (SPEC
# 01M3VFYP4RXBY0BG8D3A0B18HD, требование 3): ненулевой код git на операции
# коммита пульта, кроме «нечего коммитить». Публичное имя — его же ищет
# `pult_commit_failed_paths`, по нему `fsm._dirty_refuses` отличает
# незакоммиченный результат шага от прочей грязи worktree.
PULT_COMMIT_GIT_FAILED_ACTION = "коммит пульта не принят git"

# Действия журнала успешного коммита кода пультом — после любого из них
# прежний отказ git (`PULT_COMMIT_GIT_FAILED_ACTION`) уже не о текущем
# результате шага.
_PULT_COMMIT_DONE_ACTIONS = (
    "код закоммичен пультом за роль",
    "долгоживущие тесты закоммичены пультом за роль",
    "WIP-чекпоинт после таймаута шага",
    "WIP-чекпоинт после аварийного завершения шага",
    "WIP-чекпоинт pause --now",
    "WIP-чекпоинт перед подтяжкой main",
)


def _journal_git_failure(conn, task_id: str, operation: str, res) -> str:
    """Запись `PULT_COMMIT_GIT_FAILED_ACTION` с именем операции git и его
    собственным текстом ошибки; возврат — та же фраза об отказе для
    вызывающего (test_author вставляет её в свою запись, требование 4)."""
    output = " ".join(((res.stderr or "") + " " + (res.stdout or "")).split())
    error = (f"git {operation} (rc={res.returncode}): "
             f"{output or 'git не вывел текста ошибки'}")
    store.journal(conn, task_id, "orchestrator", PULT_COMMIT_GIT_FAILED_ACTION,
                  f"{task_id}: {error}; изменения оставлены в worktree "
                  f"незакоммиченными, ничего не откачено")
    return error


def pult_commit_failed_paths(conn, task_id: str) -> list[str] | None:
    """Незакоммиченные пути результата шага после отказа git на коммите
    пульта (SPEC 01M3VFYP4RXBY0BG8D3A0B18HD, требование 3): пусто — отказа
    git не было, после него пульт уже закоммитил код, либо worktree по
    зонам задачи чист (роль докоммитила сама). `None` — git не ответил на
    статус worktree.

    Сверка только при свежей записи отказа: иначе грязь worktree вне
    зон (`STRAY_WORKTREE_FILES_ACTION` — пульт её сознательно не
    коммитит) или чужой WIP роли без мандата кода сделали бы любой
    переход отказом. Каталог `tasks/<id>/` и посторонние вне зон не в
    счёт — их пульт не коммитит в кодовую ветку и при успехе."""
    failed_at = done_at = 0
    for row in store.task_steps(conn, task_id):
        if row["action"] == PULT_COMMIT_GIT_FAILED_ACTION:
            failed_at = row["id"]
        elif row["action"] in _PULT_COMMIT_DONE_ACTIONS:
            done_at = row["id"]
    if failed_at <= done_at:
        return []
    wt = workspace.path(task_id)
    status = gitcmd.in_repo(wt, "status", "--porcelain=v1",
                            "--untracked-files=all")
    if status is None or status.returncode != 0:
        return None
    zones = _zone_paths(conn, task_id)
    own_dir = task_dir_zone(task_id)
    paths, outside = [], []
    for line in status.stdout.splitlines():
        rel = line[3:].split(" -> ")[-1].strip().strip('"')
        if not rel or zone_lock._paths_overlap(rel, own_dir):
            continue
        if zones and not any(zone_lock._paths_overlap(rel, z) for z in zones):
            outside.append(rel)
        paths.append(rel)
    # Путь по мандату Оператора и свой долгоживущий файл задачи пульт
    # коммитит наравне с путями зон — значит, и их незакоммиченность после
    # отказа git — результат шага.
    stray = (set(outside) - set(_mandate_covered(task_id, outside))
             - set(_own_long_lived(conn, task_id, outside)))
    return [p for p in paths if p not in stray]


# Шаблон первой строки коммитов пульта в кодовой ветке задачи (SPEC
# 01M6RN8EY72K25GZ60NSJVVEGG, требования 2-4): `{ref}` без ссылки системы
# `ref_required` — коммит по умолчанию и эта запись, шаг не останавливается.
COMMIT_MESSAGE_NOT_APPLIED_ACTION = "шаблон сообщения не применён"


def task_project_entry(conn, task_id: str) -> dict:
    """Плоская запись проекта задачи; `{}` — строки задачи в БД нет или
    запись не читается (деградация `gitcmd._project_entry`)."""
    if not store.task_exists(conn, task_id):
        return {}
    try:
        entry = targets.target(store.task_target(conn, task_id))
    except targets.TargetsError:
        return {}
    return entry if isinstance(entry, dict) else {}


def pult_subject(conn, task_id: str, text: str, *, journal: bool = True) -> str:
    """Первая строка коммита пульта в кодовой ветке задачи по
    `policy.commit_message_template`; `text` — служебный текст без префикса
    `<id>: `. Без поля, записи или строки задачи — прежняя `<id>: <text>`.
    `{ref}` — ключ первой ссылки системы `ref_required` (правило
    `pull.commit_title`); её нет — умолчание и, при `journal`, запись
    `COMMIT_MESSAGE_NOT_APPLIED_ACTION`."""
    default = f"{task_id}: {text}"
    entry = task_project_entry(conn, task_id)
    template = entry.get("commit_message_template")
    if not template:
        return default
    ref = ""
    if "{ref}" in template:
        system = entry.get(targets.REF_REQUIRED_FIELD)
        for ext in store.external_refs(conn, store.REF_KIND_TASK, task_id):
            if ext["system"] == system:
                ref = ext["key"]
                break
        if not ref:
            if journal:
                store.journal(conn, task_id, "orchestrator",
                              COMMIT_MESSAGE_NOT_APPLIED_ACTION,
                              f"нет ссылки системы {system}")
            return default
    # Строка задачи есть: без неё `task_project_entry` вернула `{}`.
    title = store.get_task(conn, task_id)["title"]
    return targets.render_template(template, {
        "id": task_id, "ref": ref, "title": title or task_id, "text": text})


def _templated_message(conn, task_id: str, message: str) -> str:
    """Сообщение чекпоинта `<id>: <текст>` с первой строкой по шаблону
    проекта задачи; сообщение иного вида — как есть."""
    prefix = f"{task_id}: "
    if not message.startswith(prefix):
        return message
    return pult_subject(conn, task_id, message[len(prefix):])


def _commit_worktree_change(conn, task_id: str, wt: Path, message: str,
                            exclude: str | None = None,
                            refuse_on_stray: bool = False,
                            own_zones=(), own_long_lived: bool = False
                            ) -> tuple[bool, str, list[str], str, list[str]]:
    """(закоммичено, sha, посторонние, отказ git, по мандату) — `add -A` +
    фильтр по зонам задачи + `commit` служебной идентичностью В ЗАДАННОМ
    worktree; `закоммичено=False` — нечего коммитить, git отказал на любом из
    шагов, либо (`refuse_on_stray=True`) найден посторонний путь.

    Отказ git (ненулевой код, кроме «нечего коммитить») не молчит (SPEC
    01M3VFYP4RXBY0BG8D3A0B18HD, требование 3): запись
    `PULT_COMMIT_GIT_FAILED_ACTION` с операцией и текстом git, та же фраза
    — четвёртым элементом возврата (пусто — отказа не было). Изменения
    остаются в worktree: ни отката, ни повторной попытки здесь нет.

    Общая обвязка всех четырёх WIP-чекпоинтов (SPEC
    01M290PVYG2VJK6442H5BAX9MA, AC-1) — `commit_timeout_checkpoint`/
    `commit_abnormal_checkpoint`/`commit_pause_now_checkpoint`/
    `commit_pull_checkpoint` отличаются только сообщением коммита,
    моментом вызова и `refuse_on_stray`; сама последовательность
    git-операций (и её деградация без git) — одна на четверых.

    `exclude` — путь (пример: `tasks/<id>`), исключаемый из коммита ПОСЛЕ
    `add -A` через `git reset` (SPEC 01M1NBWTSXEJB24PXR417YF1VA, AC-1):
    мандат `developer` — все пути worktree, кроме `tasks/<id>/` (та часть
    переносится в артефактную ветку отдельно, не через эту функцию).
    `None` (по умолчанию) — для остальных ролей мандата кода нет вовсе,
    эта функция для них не вызывается (см. `_discard_out_of_mandate_changes`).

    После `exclude` застейдженный дифф сверяется с `_zone_paths` (AC-1):
    посторонний путь пишет ОДНУ запись журнала `STRAY_WORKTREE_FILES_ACTION`
    на весь список (AC-2), общую для обоих режимов ниже. Путь вне зон,
    покрытый мандатом Оператора из ANSWER (`_mandate_covered`, SPEC
    01M446WN0V7JW4NSYQFKTBJ05C), посторонним не считается и коммитится —
    пятым элементом возврата (пусто — таких не было).

    `refuse_on_stray=False` (по умолчанию, три обычных WIP-чекпоинта) —
    посторонние пути снимаются со стейджа (`git reset -- <path>...`) и НЕ
    коммитятся, остальное коммитится как обычно.

    `refuse_on_stray=True` (только `commit_pull_checkpoint`, AC-3) — при
    непустом списке посторонних коммита не происходит ВООБЩЕ (весь стейдж
    снимается `git reset -q` без пути): вызывающий код обязан отказать
    переходу целиком, не просто исключить файл.

    `own_zones` — пути, которые фильтр считает зоной сверх `_zone_paths`:
    свои долгоживущие файлы test_author по профилю проекта (SPEC
    01M551W0TFCT2XRQ71XFXJDKB9, требование 3). Задача без заявленных зон
    фильтра не имеет и так — тогда они ничего не меняют.

    `own_long_lived=True` (чекпоинты developer) — путь вне зон, который
    профиль проекта признаёт своим долгоживущим файлом задачи
    (`_own_long_lived`), посторонним не считается (SPEC
    01M56GWRJ5NVSR39VNT6QQC7NV, требование 1).
    """
    added = gitcmd.in_repo(wt, "add", "-A")
    if added.returncode != 0:
        return False, "", [], _journal_git_failure(conn, task_id, "add",
                                                   added), []
    if exclude is not None:
        reset = gitcmd.in_repo(wt, "reset", "-q", "--", exclude)
        if reset.returncode != 0:
            return False, "", [], _journal_git_failure(conn, task_id, "reset",
                                                       reset), []
    zones = _zone_paths(conn, task_id)
    if zones:
        zones += list(own_zones)
    stray = _stray_staged_paths(wt, zones)
    if stray is None:
        return False, "", [], "", []
    note = ""
    if own_long_lived:
        own = set(_own_long_lived(conn, task_id, stray))
        stray = [p for p in stray if p not in own]
        if stray:
            note = _multi_refusal_note(project_profile.for_task(conn, task_id))
    mandated = _mandate_covered(task_id, stray)
    stray = [p for p in stray if p not in mandated]
    if stray:
        store.journal(conn, task_id, "orchestrator",
                      STRAY_WORKTREE_FILES_ACTION,
                      f"{STRAY_WORKTREE_FILES_ACTION}: {', '.join(stray)}"
                      f"{note}")
        if refuse_on_stray:
            gitcmd.in_repo(wt, "reset", "-q")
            return False, "", stray, "", mandated
        unstage = gitcmd.in_repo(wt, "reset", "-q", "--", *stray)
        if unstage.returncode != 0:
            return False, "", stray, _journal_git_failure(
                conn, task_id, "reset", unstage), mandated
    staged = gitcmd.in_repo(wt, "diff", "--cached", "--quiet")
    if staged.returncode != 1:  # 0 — нечего коммитить, иное — git не ответил
        return False, "", stray, "", mandated
    # Чекпоинт — коммит пульта (SPEC 01M5WDB7JY0VJGHVKCABA2QC5T, требования
    # 2-5): автор `commit_author` проекта, соавтор и трейлер в сообщении.
    project = store.task_target(conn, task_id)
    commit = gitcmd.in_repo(
        wt, *gitcmd.pult_identity_args(project, fixation.FIXATION_AUTHOR_NAME,
                                       fixation.FIXATION_AUTHOR_EMAIL),
        "commit", "-q", "-m",
        gitcmd.pult_message(_templated_message(conn, task_id, message), project))
    if commit.returncode != 0:
        return False, "", stray, _journal_git_failure(
            conn, task_id, "commit", commit), mandated
    sha = gitcmd.head_sha(wt)
    gitcmd.journal_pult_commit(conn, task_id, project, sha, "чекпоинт")
    return True, sha, stray, "", mandated


# Сторож главной копии пульта после шага роли (SPEC
# 01M4G8KPP8DVNBCPGCAPSVMAKZ, требования 2-5): 05.10 запущенный ролью
# генератор карты переписал `docs/codebase-map.md` главной копии, и она
# ~70 минут оставалась грязной незамеченной. Сторож только сообщает —
# ничего не откатывает и состояние задачи не трогает.
MAIN_COPY_WATCH_SOURCE = "main-copy-watch"
MAIN_COPY_WATCH_FAILED_ACTION = "сверка главной копии не выполнена"
# Сколько путей называет алерт; остальные — числом (статус главной копии
# с крупным неотслеживаемым деревом не должен раздувать таблицу алертов).
MAIN_COPY_WATCH_PATH_LIMIT = 20
# Действия журнала, которыми шаг роли открывается и закрывается — те же
# строки, что пишет `runner` (`_prepare_step`, `_finish_*`, SKIPPED
# `_spawn_and_wait`).
_STEP_START_ACTION = "agent run started"
_STEP_END_ACTIONS = ("agent run finished", "agent run FAILED",
                     "agent run TIMEOUT", "agent run SKIPPED")
_TS_FORMAT = "%Y-%m-%d %H:%M:%SZ"


@dataclass(frozen=True)
class MainCopyWatch:
    """Снимок главной копии на старте шага: id и время записи «agent run
    started» шага и строки `git status --porcelain`; `local_layer_digest` —
    sha256 локального слоя `.artel/targets.yaml` (None — файла нет или он
    не прочитан): файл вне git, и его правку `git status` не покажет
    (SPEC 01M5SCGSQN0AT0B07H7M9803RA, требование 9)."""
    start_id: int
    start_ts: str
    status: frozenset
    local_layer_digest: str | None = None


def _local_layer_digest() -> str | None:
    """sha256 файла локального слоя; None — файла нет или он не прочитан."""
    try:
        return hashlib.sha256(targets.local_path().read_bytes()).hexdigest()
    except OSError:
        return None


def _main_copy_status() -> frozenset | None:
    """Строки `git status --porcelain` главной копии; `None` — git не
    ответил.

    Своя точка вызова, не `gitcmd.git`: сверка — наблюдение пульта за
    собой, а не git-вызов шага, и не должна попадать в последовательность
    git-вызовов шага, которую подменяют и сверяют тесты `gitcmd.git`.
    Репозиторий назван явно (`-C`, ADR-0021 п.1, этап 2).
    """
    try:
        res = subprocess.run(
            ["git", "-C", str(config.ROOT), "status", "--porcelain"],
            env=gitcmd.pult_env(), capture_output=True, text=True)
    except (OSError, UnicodeDecodeError):
        return None
    if res is None or res.returncode != 0:
        return None
    return frozenset(line for line in res.stdout.splitlines() if line.strip())


def main_copy_watch_start(conn, task_id: str) -> MainCopyWatch | None:
    """Снимок главной копии до запуска агента; `None` — сверки после шага
    не будет (git не ответил или старт шага не записан в журнал)."""
    status = _main_copy_status()
    digest = _local_layer_digest()
    started = store.last_task_step_of(conn, task_id, (_STEP_START_ACTION,))
    if status is None or started is None:
        return None
    return MainCopyWatch(started["id"], started["ts"], status, digest)


def _overlapping_steps(conn, task_id: str,
                       watch: MainCopyWatch) -> list[tuple[str, str]]:
    """(задача, роль) шагов других задач, шедших в промежуток шага.

    Порядок — по `id` журнала, не по секундам `ts`: шаг, закрытый в ту же
    секунду, что открылся проверяемый, ему не сосед. Конец шага — первая
    позже его старта запись той же задачи из `_STEP_END_ACTIONS` либо её
    следующий старт; конца нет — шаг ещё идёт. Старты старше двух
    таймаутов шага до старта проверяемого не рассматриваются: таймаут
    снимает шаг раньше, и «started» умершего процесса без закрывающей
    записи иначе висел бы в каждом алерте.
    """
    cutoff = (datetime.strptime(watch.start_ts, _TS_FORMAT)
              .replace(tzinfo=timezone.utc)
              - timedelta(seconds=2 * config.AGENT_TIMEOUT_SEC)
              ).strftime(_TS_FORMAT)
    starts = [row for row in store.steps_of_action(conn, _STEP_START_ACTION)
              if row["ts"] >= cutoff and row["task_id"] != task_id]
    bounds: dict[str, list[int]] = {}
    for action in (_STEP_START_ACTION, *_STEP_END_ACTIONS):
        for row in store.steps_of_action(conn, action):
            if row["ts"] >= cutoff:
                bounds.setdefault(row["task_id"], []).append(row["id"])
    found = []
    for row in starts:
        end = min((i for i in bounds.get(row["task_id"], ()) if i > row["id"]),
                  default=None)
        pair = (row["task_id"], row["actor"])
        if (end is None or end > watch.start_id) and pair not in found:
            found.append(pair)
    return found


def watch_main_copy(conn, task_id: str, role: str,
                    watch: MainCopyWatch | None) -> bool:
    """Сверка главной копии после шага: True — поднят алерт.

    В алерт идут только строки статуса, которых не было в снимке на старте
    (требование 4). Текст не утверждает, кто внёс изменения (требование 3):
    параллельно шли шаги других задач, в главной копии работает и сессия
    Оператора. За именем роли в тексте всегда идёт «(» — роль не стоит в
    одном предложении с глаголом правки.
    """
    if watch is None:
        return False
    after = _main_copy_status()
    # Сумма слоя сверяется и тогда, когда git не ответил (ANSWER-1, п. 4).
    layer_changed = _local_layer_digest() != watch.local_layer_digest
    if after is None:
        store.journal(conn, task_id, "orchestrator",
                      MAIN_COPY_WATCH_FAILED_ACTION,
                      f"после шага {role}: git status главной копии "
                      f"{config.ROOT} не ответил")
        if not layer_changed:
            return False
        after = watch.status
    changed = {line[3:] for line in after - watch.status}
    if layer_changed:
        changed.add(config.TARGETS_LOCAL_REL)
    paths = sorted(changed)
    if not paths:
        return False
    named = ", ".join(paths[:MAIN_COPY_WATCH_PATH_LIMIT])
    if len(paths) > MAIN_COPY_WATCH_PATH_LIMIT:
        named += f" и ещё {len(paths) - MAIN_COPY_WATCH_PATH_LIMIT}"
    others = _overlapping_steps(conn, task_id, watch)
    others_text = (", ".join(f"{r} (задача {t})" for t, r in others)
                   if others else "нет")
    from . import alerts
    return alerts.raise_alert(
        conn, None, "warning", MAIN_COPY_WATCH_SOURCE,
        f"главная копия пульта: за время шага роли {role} (задача "
        f"{task_id}) появились изменения: {named}. Кто их внёс, не "
        f"установлено — шаги ролей других задач в пересекающийся "
        f"промежуток: {others_text}; в главной копии работает и сессия "
        f"Оператора. Ничего не откачено.")
