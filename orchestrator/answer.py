"""Команда `answer`: канал ответа Оператора на эскалацию (SPEC T075,
SPEC 01M1KT0792125J9ZNJNZJ86E9Q требование 2).

`artel.py answer <id> <файл-с-ответом>` читает текст ответа из файла
Оператора и коммитит `tasks/<id>/ANSWER-n.md` (`n` — порядковый номер,
следующий за уже существующими файлами того же префикса) в артефактную
ветку пульта (`artifact_branch.commit_files`) — плотницки, без чекаута
(ADR-0012/A7): туда же, откуда его читает возврат из эскалации
(`fsm._answer_file_count` через `artifact_source.resolve`), а не в
worktree кодовой ветки задачи, которую эта команда до A7 создавала как
побочный эффект. Кодовая ветка и рабочее дерево `answer` не трогает
вовсе (ANSWER-1.md Оператора этой задачи, вариант A вопроса 1: у любой
задачи после A7 артефактная ветка есть всегда, отдельного пути «прежнего
флоу» для `answer` не существует).

Идентичность коммита — служебная (`fixation.FIXATION_AUTHOR_*`, дефолт
`artifact_branch.commit_files`), тем же приёмом, что и автокоммит шага
(`checkpoint._commit_external_step_artifacts`, «образец» из SPEC
«Материалы»): плотницкая запись не завязана ни на чей git-конфиг, читать
identity вызывающей сессии здесь уже нечего.

Строки мандатов файла ответа разбирает и проверяет общий узел
`advance_gates/mandate.py` (SPEC 01M3GKJBXEBHB6ZA48J7VG8Z8W, требования
1-2) — тот же, что зовут гейт зон и гейт неослабления тестов: элемент, не
являющийся путём репозитория, отказывает ЗДЕСЬ, до коммита ANSWER, а не
молча не засчитывается гейтом через шаг роли (прецедент 26.09).

Отправку ссылки документов `refs/artifacts/<id>` в origin после коммита
ANSWER делает сам узел записи (`artifact_branch.commit_files`, ADR-0021
п.3). Коммит ANSWER перефиксирует документы задачи (`store.
record_fixation`): это запись пульта по команде Оператора, а не правка
мимо гейтов, и следующая сверка фиксации не должна видеть её
расхождением.
"""
import re
import socket
import sys
from pathlib import Path

from . import review_checkpoint

from . import (artifact_branch, artifact_source, cycle_hint, fixation, fsm,
               fsm_advance, gitcmd, lease, merge_after, runner, store,
               workspace, zone_lock)
from .advance_gates import mandate


def _next_answer_number(names) -> int:
    """Следующий свободный номер `ANSWER-n.md` по списку путей
    АРТЕФАКТНОЙ ветки задачи (`gitcmd.ls_tree_files`) — максимум
    существующих + 1, не счёт файлов: второй раунд эскалации после
    первого ответа обязан получить `ANSWER-2.md`, даже если бы
    `ANSWER-1.md` когда-то убрали."""
    existing = []
    for name in names:
        stem = Path(name).stem
        if not stem.startswith("ANSWER-"):
            continue
        suffix = stem[len("ANSWER-"):]
        if suffix.isdigit():
            existing.append(int(suffix))
    return max(existing, default=0) + 1


def _zones_mandate_marker_paths(raw: str) -> list[str]:
    """Пути строки маркера `fsm_advance._ZONES_MANDATE_MARKER` в тексте
    файла ответа Оператора («Расширение зон разрешено: <пути>») —
    пустой список, если маркера в тексте нет (SPEC, требование 1: маркер
    определяет ТОЛЬКО этот путь `answer`, без него — прежний отказ).

    Саму строку разбирает общий узел `mandate.elements` (SPEC
    01M3GKJBXEBHB6ZA48J7VG8Z8W, требование 1) — тот же, что зовут оба
    гейта; здесь остаётся только выбор первой строки маркера в тексте."""
    for line in raw.splitlines():
        found = mandate.elements(line, fsm_advance._ZONES_MANDATE_MARKER)
        if found is not None:
            return found
    return []


def _test_mandate_marker_elements(raw: str) -> list[str]:
    """Элементы ВСЕХ строк маркера `mandate.TEST_WEAKENING_MANDATE_MARKER`
    («Ослабление тестов разрешено: …») в тексте файла ответа, в порядке
    появления, без повторов; пустой список — маркера нет (SPEC
    01M42NB9GKXNP74HAYEJ7C7CA8, требование 3).

    Все строки, а не первая, как у мандата зон выше: гейт неослабления
    (`test_integrity._answer_mandate`) засчитывает элементы каждой строки
    файла, и журнал приёма обязан назвать ровно то, что гейт засчитает."""
    found: list[str] = []
    for line in raw.splitlines():
        for element in mandate.elements(
                line, mandate.TEST_WEAKENING_MANDATE_MARKER) or ():
            if element not in found:
                found.append(element)
    return found


def _test_id_mandate_elements(raw: str) -> list[str]:
    """Идентификаторы ВСЕХ строк маркера `mandate.TEST_ID_MANDATE_MARKER`
    в тексте файла ответа, в порядке появления, без повторов (SPEC
    01M5D02N3B428V8BWC3PAM9QCT, требование 3) — тем же разбором, что
    засчитывает гейт исходов."""
    found: list[str] = []
    for line in raw.splitlines():
        for element in mandate.id_elements(line) or ():
            if element not in found:
                found.append(element)
    return found


def _read_answer_file(task_id: str, file_path: str) -> str:
    try:
        return Path(file_path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        sys.exit(f"[{task_id}] файл ответа не прочитан из {file_path}: {exc}")


def _read_checked_answer_file(conn, task_id: str, file_path: str,
                              code_branch: str | None) -> str:
    """Текст файла ответа, прошедший проверку строк мандатов (SPEC
    01M3GKJBXEBHB6ZA48J7VG8Z8W, требование 2).

    Отказ здесь — ДО коммита ANSWER и до записи в журнал: элемент, который
    не является путём репозитория, гейтом молча не засчитывается, и
    26.09 мандат «Расширение зон разрешено: orchestrator/artel.py — только
    разбор аргументов…» стоил задаче лишнего круга ролью. Проверяются все
    строки обоих маркеров, правила — `mandate.refusals`."""
    raw = _read_answer_file(task_id, file_path)
    problems = mandate.refusals(raw, code_branch,
                                repo=workspace.task_repo(task_id),
                                conn=conn, task_id=task_id)
    if problems:
        sys.exit(f"[{task_id}] answer отказана — строка мандата не прошла "
                 f"проверку:\n" + "\n".join(f"  {p}" for p in problems))
    _refuse_without_matrix(task_id, "answer",
                           _matrix_problems(raw, conn, task_id))
    if _matrix_mandate_elements(raw) is not None:
        _refuse_uncovered(conn, task_id, raw, code_branch)
    return raw


def _refuse_uncovered(conn, task_id: str, raw: str,
                      code_branch: str | None) -> None:
    """Сверка ссылок «Чем покрыто после» с головой кодовой ветки задачи и с
    мандатом ослабления этого же файла (SPEC 01M91E2C2JAW3XZK81F2XK1NAY,
    требования 1, 3, 5) — после формы, до коммита ANSWER и журнала. Правило
    ячейки — `mandate.coverage_context`, то же, что у формы."""
    context = mandate.coverage_context(conn, task_id)
    repo = workspace.task_repo(task_id)
    files = gitcmd.ls_tree_files(code_branch, ".", repo=repo) \
        if code_branch else None
    texts: dict[str, str | None] = {}

    def read(path: str) -> str | None:
        if path not in texts:
            texts[path] = gitcmd.show(code_branch, path, repo=repo)[0] \
                if code_branch else None
        return texts[path]

    warning = mandate.coverage_warning(raw, code_branch, files, read,
                                       **context)
    if warning is not None:
        print(warning)
    problems = mandate.coverage_refusals(raw, files, read, **context)
    if problems:
        sys.exit(f"[{task_id}] answer отказана — "
                 f"{mandate.COVERAGE_REFUSAL_HEADER}:\n"
                 + "\n".join(f"  {p}" for p in problems))


INDEPENDENT_CHECK_MARKER = "Независимая проверка:"


def _matrix_mandate_elements(raw: str) -> list[str] | None:
    """Элементы ВСЕХ строк мандатов зон и тестов файла, без повторов;
    `None` — строки мандата нет (матрица не требуется). Строка маркера по
    идентификатору тоже требует матрицы, но её элемент сверяется с «Что
    меняется» иначе — его здесь нет, его даёт `_test_id_mandate_elements`."""
    found: list[str] | None = None
    for line in raw.splitlines():
        for marker in mandate.MATRIX_MANDATE_MARKERS:
            parsed = mandate.line_elements(line, marker)
            if parsed is None:
                continue
            found = found if found is not None else []
            if marker != mandate.TEST_ID_MANDATE_MARKER:
                found.extend(e for e in parsed if e not in found)
    return found


def _has_independent_check(raw: str) -> bool:
    for line in raw.splitlines():
        stripped = line.strip()
        if (stripped.startswith(INDEPENDENT_CHECK_MARKER)
                and stripped[len(INDEPENDENT_CHECK_MARKER):].strip()):
            return True
    return False


def _matrix_problems(raw: str, conn=None,
                     task_id: str | None = None) -> list[str]:
    """Причины отказа файлу `answer` с мандатом по матрице неослабления
    (SPEC 01M4NZ5QRB7MNEYCWGXEWVWFP0, требования 1-4): форма — общей
    `mandate.matrix_refusals` по профилю проекта задачи, строка независимой
    проверки — только при мандате тестов."""
    elements = _matrix_mandate_elements(raw)
    if elements is None:
        return []
    problems = mandate.matrix_refusals(
        raw, elements, conn=conn, task_id=task_id,
        test_ids=_test_id_mandate_elements(raw))
    weakening = [marker for marker in (mandate.TEST_WEAKENING_MANDATE_MARKER,
                                       mandate.TEST_ID_MANDATE_MARKER)
                 if any(mandate.line_elements(line, marker) is not None
                        for line in raw.splitlines())]
    if weakening and not _has_independent_check(raw):
        shown = "», «".join(weakening)
        problems.append(f"при мандате «{shown}» "
                        f"нет строки «{INDEPENDENT_CHECK_MARKER} <вердикт>» "
                        f"с непустым вердиктом")
    return problems


def _refuse_without_matrix(task_id: str, command: str,
                           problems: list[str]) -> None:
    """Отказ по матрице — до записи ANSWER и коммита (требование 6)."""
    if problems:
        sys.exit(f"[{task_id}] {command} отказана — матрица неослабления "
                 f"({mandate.MATRIX_DOC_REF}) не прошла проверку формы, "
                 f"ANSWER не создан:\n"
                 + "\n".join(f"  {p}" for p in problems))


def _answer_document(task_id: str, n: int, raw: str) -> str:
    return (
        f"---\n"
        f"task: {task_id}\n"
        f"type: answer\n"
        f"author_role: operator\n"
        f"status: ready\n"
        f"schema_version: 2\n"
        f"---\n\n"
        f"# ANSWER-{n}: ответ Оператора\n\n"
        f"## Ответы\n\n"
        f"{raw}"
    )


INSTRUCTION_ACTION = "ANSWER создан: указание Оператора"
_NEXT_STEP_HINT = ("  указание дойдёт до роли на её следующем шаге; идущий "
                   "шаг не прерывается")
INSTRUCTION_STATES = ("in_dev", "review")
_ROLE_ENV_REFUSAL = ("answer отказана — вызов из окружения роли (role_env), "
                     "REVIEW 01M287TPG0HAVXS8CHBCY679WN итерация 1, "
                     "замечание R1-F1")


def _has_mandate_lines(raw: str) -> bool:
    """Есть ли в тексте хоть одна строка маркера мандата зон или тестов —
    даже с пустым или негодным списком элементов: такой файл идёт
    прежним путём мандата (SPEC 01M443BPQEA9ZMJ3R50THNB1MF, требование 1),
    где его элементы проверяет и отказывает `mandate.refusals`."""
    return any(mandate.line_elements(line, marker) is not None
               for line in raw.splitlines()
               for marker in (fsm_advance._ZONES_MANDATE_MARKER,
                              mandate.TEST_WEAKENING_MANDATE_MARKER,
                              mandate.MERGE_AFTER_MANDATE_MARKER,
                              mandate.TEST_ID_MANDATE_MARKER))


SPEC_GATE_REFUSED_MARKERS = (fsm_advance._ZONES_MANDATE_MARKER,
                             mandate.MERGE_AFTER_MANDATE_MARKER)


def _spec_gate_answer_text(conn, task_id: str, file_path: str,
                           code_branch: str | None) -> str:
    """Текст файла ответа на `spec_gate` (SPEC 01M4R4JQZEX2MBDB195SBJ8A7S,
    требования 1-2): принимается только мандат тестов.

    Строки зон и зависимостей отказывают раньше проверок формы и матрицы
    и распознаются тем же `mandate.elements`, что у гейтов: строку,
    которую гейт засчитал бы мандатом, здесь нельзя пропустить отступом.
    Зоны и `merge_after` на этом гейте задаёт SPEC (approve перезаписывает
    `merge_after` полем SPEC), поэтому мандат на них здесь бессмыслен."""
    raw = _read_answer_file(task_id, file_path)
    if any(mandate.elements(line, marker) is not None
           for line in raw.splitlines()
           for marker in SPEC_GATE_REFUSED_MARKERS):
        sys.exit(f"[{task_id}] answer на spec_gate отказана — строки "
                 f"«{fsm_advance._ZONES_MANDATE_MARKER} …» и "
                 f"«{mandate.MERGE_AFTER_MANDATE_MARKER} …» здесь не "
                 f"принимаются: зоны и зависимости мержа задаются полями "
                 f"SPEC и reject; зависимость, заявленную строкой ТЗ, "
                 f"снимает reject → эскалация аналитика → answer в "
                 f"escalated. ANSWER не создан")
    # Голый маркер без элементов — не «нет мандата», а ошибка строки:
    # её называет `mandate.refusals` в `_read_checked_answer_file`. Мандат
    # по идентификатору теста — тоже мандат тестов (SPEC
    # 01M5D02N3B428V8BWC3PAM9QCT, требование 3).
    if not any(mandate.line_elements(line, marker) is not None
               for line in raw.splitlines()
               for marker in (mandate.TEST_WEAKENING_MANDATE_MARKER,
                              mandate.TEST_ID_MANDATE_MARKER)):
        sys.exit(f"[{task_id}] answer на spec_gate принимает только мандат "
                 f"тестов — строку «{mandate.TEST_WEAKENING_MANDATE_MARKER} "
                 f"…» или «{mandate.TEST_ID_MANDATE_MARKER} …»; решения по "
                 f"SPEC передаются reject. ANSWER не создан")
    return _read_checked_answer_file(conn, task_id, file_path, code_branch)


def _instruction_text(conn, task_id: str, file_path: str) -> str | None:
    """Текст указания Оператора (SPEC 01M443BPQEA9ZMJ3R50THNB1MF,
    требования 1-3) — файл без строк мандатов в `in_dev`/`review`;
    `None` — не указание, команда идёт прежним путём под lease.

    Рубеж окружения роли — до чтения файла, как у мандатов: роль не
    выдаёт указание сама себе. Пустой файл — именованный отказ до
    коммита ANSWER."""
    state = store.get_task(conn, task_id)["state"]
    if state not in INSTRUCTION_STATES:
        return None
    if runner.in_role_environment():
        sys.exit(f"[{task_id}] {_ROLE_ENV_REFUSAL}")
    raw = _read_answer_file(task_id, file_path)
    if _has_mandate_lines(raw):
        return None
    if not raw.strip():
        sys.exit(f"[{task_id}] answer отказана — пустой файл указания "
                 f"{file_path}: ANSWER не создан")
    return raw


def cmd_answer(task_id: str, file_path: str,
              session_id: str | None = None) -> None:
    """Берёт lease задачи перед работой (SPEC T044, требование 2) — тем же
    приёмом, что и остальные мутирующие команды задачи (approve/reject/
    run/kill/workspace).

    Исключение — указание Оператора в `in_dev`/`review` (SPEC
    01M443BPQEA9ZMJ3R50THNB1MF, требование 5): lease не берётся, потому
    что его держит идущий шаг роли, а указание адресовано её СЛЕДУЮЩЕМУ
    шагу — ни состояние, ни шаг, ни lease оно не трогает, только
    добавляет ANSWER в ссылку документов.

    Префикс -> полный id (SPEC T094, требование 3, AC-3) резолвится ЗДЕСЬ,
    до lease (REVIEW T094 итерация 1, замечание 1)."""
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    raw = _instruction_text(conn, task_id, file_path)
    if raw is not None:
        _commit_instruction(conn, task_id, raw)
        return
    if _cycle_waits_zone(conn, task_id):
        # SPEC 01M6HVPMYY2Q56JZ64KD28FTWK, требование 11: lease держит цикл,
        # который только ждёт зону, — мандат дойдёт до роли так же, как
        # указание, на её следующем шаге.
        _cmd_answer(conn, task_id, file_path)
        print(_NEXT_STEP_HINT)
        return
    lease.run_locked(conn, task_id, session_id,
                     lambda sid: _cmd_answer(conn, task_id, file_path))


# Pid процесса цикла в детали записи «auto старт» (`auto._auto_cycle`).
_CYCLE_PID = re.compile(r", pid (\d+)$")


def _cycle_waits_zone(conn, task_id: str) -> bool:
    """Lease задачи держит живой цикл `auto` этой задачи, который ждёт зону
    без агентного шага (SPEC 01M6HVPMYY2Q56JZ64KD28FTWK, требование 11):
    задача в `in_dev`; сессия и pid lease — те же, что в последней записи
    «auto старт»; lease жив на этой машине; вход в ожидание зоны после
    старта не закрыт, шага роли после входа нет. Открытый вход от убитого
    цикла при lease другого процесса (ручной `run`) ожиданием не
    считается — pid не совпадёт."""
    if store.get_task(conn, task_id)["state"] != "in_dev":
        return False
    holder = lease.foreign_live_lease(conn, task_id, None)
    if holder is None or holder["hostname"] != socket.gethostname():
        return False
    if zone_lock.wait_minutes(conn, task_id) is None:
        return False
    rows = store.task_steps(conn, task_id)
    starts = [i for i, row in enumerate(rows)
              if row["action"] == zone_lock.AUTO_START_ACTION]
    if not starts:
        return False
    start = rows[starts[-1]]
    match = _CYCLE_PID.search(start["detail"] or "")
    if (match is None or int(match.group(1)) != holder["pid"]
            or start["session_id"] != holder["session_id"]):
        return False
    enters = [i for i, row in enumerate(rows)
              if row["action"].startswith(zone_lock._WAIT_ENTER_PREFIX)
              and row["action"] != zone_lock.RELEASE_ACTION]
    return not any(row["action"] == "agent run started"
                   for row in rows[enters[-1] + 1:])


def _commit_answer(conn, task_id: str, raw: str) -> tuple[str, str, str]:
    """Коммит следующего `ANSWER-n.md` с текстом `raw` в ссылку документов
    и перефиксация; (путь ANSWER, ветка-источник, опубликованный SHA)."""
    fixation.stop_on_ref_drift(conn, task_id, "operator", "answer")
    branch, _foreign = artifact_source.resolve(conn, task_id)
    existing = artifact_branch.ls_tree(task_id, branch, f"tasks/{task_id}") or []
    n = _next_answer_number(existing)
    rel_answer = f"tasks/{task_id}/ANSWER-{n}.md"
    text = _answer_document(task_id, n, raw)
    commit_message = f"{task_id}: ANSWER-{n} — ответ Оператора"
    commit_sha = artifact_branch.commit_files(task_id, {rel_answer: text},
                                              commit_message)
    if not commit_sha:
        sys.exit(f"[{task_id}] {rel_answer} не закоммичен в артефактную "
                 f"ветку {branch}")
    store.record_fixation(conn, task_id)
    return rel_answer, branch, commit_sha


def _commit_instruction(conn, task_id: str, raw: str) -> None:
    rel_answer, branch, published_sha = _commit_answer(conn, task_id, raw)
    store.journal(conn, task_id, "operator", INSTRUCTION_ACTION, rel_answer)
    print(f"[{task_id}] {rel_answer} создан и закоммичен в артефактную "
          f"ветку {branch}")
    print(_NEXT_STEP_HINT)


def _cmd_answer(conn, task_id: str, file_path: str) -> None:
    """Гейт состояния (SPEC 01M287TPG0HAVXS8CHBCY679WN, требование 1):
    `escalated` — прежний путь без изменений. `in_dev`/`review` —
    принимается ТОЛЬКО если текст файла несёт строку маркера
    `fsm_advance._ZONES_MANDATE_MARKER` («Расширение зон разрешено:
    ...») — состояние задачи не меняется, журнал получает отдельную
    запись с путями мандата (AC-1) — либо строку мандата тестов
    («Ослабление тестов разрешено: ...», SPEC 01M42NB9GKXNP74HAYEJ7C7CA8,
    требование 3), тогда запись называет его элементы. Файл без маркеров
    в этих состояниях сюда не доходит — это указание Оператора, его
    принимает `cmd_answer` без lease (SPEC 01M443BPQEA9ZMJ3R50THNB1MF);
    отказ ниже остаётся только гонке «состояние сменилось между
    чтением и lease». Любое другое состояние вне `escalated` — прежний
    отказ, прежнее сообщение (AC-2).

    Ветка `in_dev`/`review` отказывает ещё до чтения файла, если ТЕКУЩИЙ
    процесс сам исполняется в окружении роли (`runner.in_role_environment`)
    — рубеж, симметричный `canary._authorized_pool_payload`
    (`orchestrator/canary.py:317`): без него developer/reviewer, ведущий
    свой же активный шаг `in_dev`/`review` (где `role_cmd()` даёт процессу
    безусловный `Bash(python3:*)`), мог бы вызвать эту же команду CLI за
    «Оператора» и сам себе выдать мандат на расширение зон (REVIEW
    01M287TPG0HAVXS8CHBCY679WN итерация 1, замечание R1-F1). `escalated`
    рубеж не несёт: в этом состоянии шаг роли уже завершён, действующего
    процесса роли для задачи нет.

    Проверка строк мандатов (`_read_checked_answer_file`, SPEC
    01M3GKJBXEBHB6ZA48J7VG8Z8W, требование 2) стоит в ОБЕИХ принимающих
    ветвях состояния, сразу за чтением файла: отказать надо до коммита
    ANSWER, и в `escalated` тоже — маркер мандата законен в любом
    принимаемом состоянии, а прежде содержимое файла там не разбиралось
    вовсе.

    Мандат зависимостей мержа «Зависимости мержа: …» (SPEC
    01M44EP0D47F498TEE08MNGBYT, требование 3) принимается в тех же
    состояниях и дополнительно в `merge_gate` — иначе у задачи, которой
    гейт мержа отказал из-за убитой зависимости, не было бы штатного
    выхода, кроме `kill`. В `merge_gate` действует тот же рубеж окружения
    роли, а файл без этой строки отказывается, как раньше. Новое значение
    пишется в БД после коммита ANSWER: проверено оно до коммита.

    `spec_gate` (SPEC 01M4R4JQZEX2MBDB195SBJ8A7S) принимает только мандат
    тестов (`_spec_gate_answer_text`) под lease задачи; состояние не
    меняется, а перефиксация в `_commit_answer` даёт голому approve гейта
    SPEC пройти сверку фиксации."""
    t = store.get_task(conn, task_id)
    state = t["state"]
    if state == fsm.AWAITING_HUMAN:
        sys.exit(f"[{task_id}] answer отклонён: {fsm.AWAITING_HUMAN_HINT}")
    mandate_paths: list[str] = []
    test_elements: list[str] = []
    test_ids: list[str] = []
    merge_deps: list[str] | None = None
    if state == "escalated":
        raw = _read_checked_answer_file(conn, task_id, file_path, t["branch"])
        merge_deps = merge_after.mandate_value(conn, task_id, raw)
    elif state in INSTRUCTION_STATES:
        if runner.in_role_environment():
            sys.exit(f"[{task_id}] {_ROLE_ENV_REFUSAL}")
        raw = _read_checked_answer_file(conn, task_id, file_path, t["branch"])
        mandate_paths = _zones_mandate_marker_paths(raw)
        # Мандат тестов принимается здесь тем же рубежом и той же
        # проверкой строк, что мандат зон (SPEC 01M42NB9GKXNP74HAYEJ7C7CA8,
        # требование 3): иначе уточнить его в `in_dev` можно было только
        # новой эскалацией developer — полным шагом роли.
        test_elements = _test_mandate_marker_elements(raw)
        test_ids = _test_id_mandate_elements(raw)
        merge_deps = merge_after.mandate_value(conn, task_id, raw)
        if not (mandate_paths or test_elements or test_ids) \
                and merge_deps is None:
            sys.exit(f"[{task_id}] answer доступна только для задачи в "
                     f"состоянии escalated (сейчас: {state})")
    elif state == "merge_gate":
        if runner.in_role_environment():
            sys.exit(f"[{task_id}] {_ROLE_ENV_REFUSAL}")
        raw = _read_checked_answer_file(conn, task_id, file_path, t["branch"])
        merge_deps = merge_after.mandate_value(conn, task_id, raw)
        if merge_deps is None:
            sys.exit(f"[{task_id}] answer в состоянии merge_gate принимает "
                     f"только строку «{mandate.MERGE_AFTER_MANDATE_MARKER} "
                     f"…» — ANSWER не создан")
    elif state == "spec_gate":
        # Мандат тестов на гейте SPEC (SPEC 01M4R4JQZEX2MBDB195SBJ8A7S):
        # без этого канала SPEC, заранее требующий правки теста, обрекал
        # разработчика на эскалацию ради мандата. Тот же рубеж окружения
        # роли, что в `in_dev` и `merge_gate`, — до чтения файла.
        if runner.in_role_environment():
            sys.exit(f"[{task_id}] {_ROLE_ENV_REFUSAL}")
        raw = _spec_gate_answer_text(conn, task_id, file_path, t["branch"])
        test_elements = _test_mandate_marker_elements(raw)
        test_ids = _test_id_mandate_elements(raw)
    else:
        sys.exit(f"[{task_id}] answer доступна только для задачи в "
                 f"состоянии escalated (сейчас: {state})")

    rel_answer, branch, published_sha = _commit_answer(conn, task_id, raw)

    if merge_deps is not None:
        merge_after.rewrite(conn, task_id, merge_deps,
                            f"мандат Оператора {Path(rel_answer).name}",
                            "operator")

    if mandate_paths or test_elements or test_ids or merge_deps is not None:
        kinds = []
        if mandate_paths:
            kinds.append(f"мандат на расширение зон: "
                         f"{', '.join(mandate_paths)}")
        if test_elements:
            kinds.append(f"мандат на ослабление тестов: "
                         f"{', '.join(test_elements)}")
        if test_ids:
            # Каждый идентификатор в «»: имя Vitest несёт запятые, и
            # перечень через «, » без кавычек был бы неразборчив.
            kinds.append(f"мандат на ослабление теста по идентификатору: "
                         f"{', '.join(f'«{cid}»' for cid in test_ids)}")
        if merge_deps is not None:
            kinds.append(f"мандат на зависимости мержа: "
                         f"{', '.join(merge_deps) or merge_after.NONE_WORD}")
        action = f"ANSWER создан ({'; '.join(kinds)})"
    else:
        action = "ANSWER создан"
    opened = store.review_facts(conn, task_id)[1] is not None
    notice = review_checkpoint.answer_notice(task_id, state, opened, action)
    if opened:
        parent = gitcmd.in_repo(workspace.task_repo(task_id), "rev-parse", "--verify",
                               published_sha + "^")
        parent_sha = parent.stdout.strip() if parent.returncode == 0 else None
        store.record_review_answer(conn, task_id, notice["action"], rel_answer,
                                   published_sha, parent_sha)
    else:
        store.journal(conn, task_id, "operator", notice["action"], rel_answer)
    print(f"[{task_id}] {rel_answer} создан и закоммичен в артефактную ветку {branch}")
    if notice["hint"] is not None:
        print("  " + notice["hint"])
    elif state == "merge_gate":
        print(f"  дальше: artel.py approve {task_id} (merge)")
    elif state == "spec_gate":
        print(f"  дальше: artel.py approve {task_id} (гейт SPEC; ANSWER "
              f"перефиксировал документы — sha для approve бери заново "
              f"или зови голый approve)")


def cmd_zones_extend(task_id: str, paths_arg: str,
                     session_id: str | None = None,
                     matrix_path: str | None = None) -> None:
    """`zones-extend <id> <путь1>[, <путь2>] --matrix <файл>` (SPEC
    01M287TPG0HAVXS8CHBCY679WN, требование 2): та же lease-дисциплина
    и резолв префикса, что у `cmd_answer`.

    `matrix_path` — файл матрицы неослабления Оператора (SPEC
    01M4NZ5QRB7MNEYCWGXEWVWFP0, требование 5); без него — отказ здесь,
    а не только в разборе CLI: прямой вызов функции не обходит правило."""
    lease.run_task_command(
        task_id, session_id,
        lambda conn, tid: _cmd_zones_extend(conn, tid, paths_arg, matrix_path))


def _zones_extend_matrix(conn, task_id: str, matrix_path: str | None,
                         paths: list[str]) -> str:
    """Раздел матрицы файла `matrix_path`, прошедший проверку формы для
    `paths`, — его и только его переносит ANSWER (требование 5).

    Строка любого маркера мандата в файле — отказ: мандат `zones-extend`
    собирает пульт из аргумента, а строка мандата тестов из файла попала
    бы в ANSWER мимо `mandate.refusals`, и гейт неослабления засчитал бы
    её (`test_integrity._answer_mandate` читает все ANSWER)."""
    if matrix_path is None:
        _refuse_without_matrix(task_id, "zones-extend", [
            "не передан файл матрицы: zones-extend <id> <путь>[, <путь>...] "
            "--matrix <файл>"])
    raw = _read_answer_file(task_id, matrix_path)
    foreign = [line.strip() for line in raw.splitlines()
               if line.strip().startswith(mandate.MANDATE_MARKERS)]
    problems = [f"строка мандата в файле матрицы: «{line}» — мандат "
                f"zones-extend собирается только из путей аргумента"
                for line in foreign]
    problems += mandate.matrix_refusals(raw, paths, conn=conn,
                                        task_id=task_id)
    _refuse_without_matrix(task_id, "zones-extend", problems)
    return mandate.matrix_section(raw)


def _cmd_zones_extend(conn, task_id: str, paths_arg: str,
                      matrix_path: str | None = None) -> None:
    """Тот же рубеж `runner.in_role_environment()`, что и ветка
    `in_dev`/`review` `_cmd_answer` выше, и по той же причине (REVIEW
    01M287TPG0HAVXS8CHBCY679WN итерация 1, замечание R1-F1) — эта команда
    несёт ту же чувствительность (мандат Оператора на расширение зоны
    задачи), доступна из тех же активных состояний роли, и должна
    отказывать симметрично."""
    if runner.in_role_environment():
        sys.exit(f"[{task_id}] zones-extend отказана — вызов из окружения "
                 f"роли (role_env), REVIEW 01M287TPG0HAVXS8CHBCY679WN "
                 f"итерация 1, замечание R1-F1")
    paths = fsm_advance._split_zone_paths(paths_arg)
    if not paths:
        sys.exit(f"[{task_id}] zones-extend: отказ — пустой список путей")
    section = _zones_extend_matrix(conn, task_id, matrix_path, paths)

    fixation.stop_on_ref_drift(conn, task_id, "operator", "zones-extend")
    branch, _foreign = artifact_source.resolve(conn, task_id)
    existing = artifact_branch.ls_tree(task_id, branch, f"tasks/{task_id}") or []
    n = _next_answer_number(existing)
    rel_answer = f"tasks/{task_id}/ANSWER-{n}.md"
    paths_str = ", ".join(paths)
    raw = (f"{fsm_advance._ZONES_MANDATE_MARKER} {paths_str}\n\n"
          f"мандат Оператора: {paths_str}\n\n{section}")
    text = _answer_document(task_id, n, raw)
    commit_message = f"{task_id}: ANSWER-{n} — ответ Оператора"
    commit_sha = artifact_branch.commit_files(task_id, {rel_answer: text},
                                              commit_message)
    if not commit_sha:
        sys.exit(f"[{task_id}] {rel_answer} не закоммичен в артефактную "
                 f"ветку {branch}")
    store.record_fixation(conn, task_id)
    store.journal(conn, task_id, "operator",
                  f"ANSWER создан (мандат на расширение зон: {paths_str})",
                  rel_answer)

    # AC-5/AC-6: обновление `zones_extension` — ТОЛЬКО если PLAN.md ГОЛОВЫ
    # (не worktree) уже несёт раздел «## Расширение зон» с РОВНО тем же
    # множеством путей, что переданы команде; иначе БД не трогается вовсе
    # (`_plan_zones_extension_paths` даёт `None`, когда раздела/строки
    # «Пути:» нет — тот же разбор, что уже применяет гейт зон).
    plan_text, _reason = artifact_branch.show(task_id, branch,
                                              f"tasks/{task_id}/PLAN.md")
    plan_paths = (fsm_advance._plan_zones_extension_paths(plan_text)
                 if plan_text is not None else None)
    if plan_paths is not None and set(plan_paths) == set(paths):
        t = store.get_task(conn, task_id)
        merged = sorted(set(fsm_advance._split_zone_paths(t["zones_extension"]))
                        | set(paths))
        store.update_task(conn, task_id, zones_extension=",".join(merged))
        print(f"[{task_id}] {rel_answer} создан, zones_extension обновлён: "
             f"{','.join(merged)}")
    else:
        store.journal(conn, task_id, "operator",
                      "раздел PLAN отсутствует — разработчик добавит на "
                      "следующем шаге", "")
        print(f"[{task_id}] {rel_answer} создан, раздел «Расширение зон» "
             f"PLAN.md не совпадает с переданными путями — zones_extension "
             f"не изменён")
        # Команда продолжения (SPEC 01M2XFSNVGWA2VX5XFEYR93Y4Z, требование
        # 6): гейт зон на этом мандате отказывает действием класса «роль
        # ещё не закончила», и `auto` сам запускает developer оформить
        # раздел — Оператору не нужен ручной `run` (инцидент 13.09).
        print("  дальше: " + cycle_hint.launch_text(
            conn, task_id, "auto", "— цикл сам запустит developer, тот "
            "оформит раздел «## Расширение зон» PLAN.md"))
