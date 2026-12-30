"""Исходы подтяжки главной ветки в ветку задачи (роадмап §3, фаза R,
пункт R3): логика прежней монолитной `orchestrator/fsm.py::
_pull_main_or_escalate` (218 строк — сверка свежести, `git merge`,
авторазрешение конфликта `docs/codebase-map.md`, детализация
неразрешённого конфликта, WIP-чекпоинт, материализация и прогон
приёмочной планки) разложена здесь отдельными короткими функциями.

`orchestrator/fsm.py::_pull_main_or_escalate` остаётся точкой входа
(прежняя сигнатура и контракт возврата `"escalated"`/`"refused"`/
`"fresh"`/`"pulled"`, три вызывающие точки не меняются): она сама
вычисляет `base`/`behind` (сверка свежести против origin, узлы
`fsm._origin_main_source`/`fsm._origin_main_sha` остаются в fsm.py —
общие с другими её функциями/`fsm_merge_gate.py`) и передаёт их сюда,
в `evaluate()`, вместе с этими же двумя узлами КАК ПАРАМЕТРАМИ
(`origin_main_source`/`origin_main_sha`) — не берёт их отсюда bare-именем:
`mock.patch.object(fsm, "_origin_main_sha", ...)` (существующие тесты,
AC-5) патчит имя в ПРОСТРАНСТВЕ ИМЁН `fsm`, а не здесь; читая его
оттуда параметром в момент вызова, `evaluate()` видит именно то
значение, что подставил патч, без обратной зависимости этого модуля
от `fsm.py` (которая завела бы цикл импорта — `fsm.py` и так уже
импортирует этот модуль). `read_branch_text_or_refuse` — та же
инъекция ради узла `fsm._read_foreign_branch_text_or_refuse` (чтение
SPEC.md — документа другой роли — с ветки, именованный отказ класса
«чинит Оператор» уже внутри него).

`_merge_conflict_note` — единственное имя, которое существующие
тесты вызывают НАПРЯМУЮ через `fsm._merge_conflict_note(...)`
(`tests/test_fsm_merge_conflict_note.py`, не мок, чистая функция) —
`fsm.py` реэкспортирует его отсюда (AC-5).
"""
import contextlib
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from . import review_checkpoint

from . import (acceptance, alerts, artifact_source, checkpoint, config,
              gitcmd, store, workspace, yamlmini)
from scripts import ci_push_class, guard

# Файл, конфликт по которому подтяжка авторазрешает сама (SPEC T067) —
# своя копия константы (тот же приём, что и у `orchestrator/fsm_postmerge.
# py`/`orchestrator/brief.py`: каждый модуль держит её по своему поводу).
MAP_REL = "docs/codebase-map.md"

# Подстрока отказа git на грязном рабочем дереве ДО начала merge (SPEC
# 01M1RA0R9AH9RBAHD4A2Z5SEWQ, требование 4) — отличает инцидент очистки
# от содержательного конфликта («CONFLICT (content): ...»).
PULL_OVERWRITE_MARKER = "would be overwritten by merge"

# Фиксированный текст action (SPEC 01M290PYPV5T2NFW1Y0HB8BD6E, требование
# 1; SPEC 01M3EM7A84KE0W690M02VWPNXF, требование 1): эскалация по
# НЕРАЗРЕШЁННОМУ конфликту СОДЕРЖИМОГО подтяжки (единственная ветка
# `_handle_merge_failure` ниже, где `git merge --abort` завершает попытку,
# отличная от инцидента очистки worktree и от авторазрешаемого конфликта
# `docs/codebase-map.md`) метит задачу признаком «нужен шаг роли до
# следующего предварительного advance» —
# `orchestrator/auto.py::_role_step_since_state_entry`/`_pre_advance_step`
# читают этот текст по фиксированному действию журнала, не по вариативному
# detail. Скопирована в `orchestrator/brief.py` тем же приёмом, что уже
# дублирует `REFUSAL_ACTION_PREFIX` между store.py и auto.py (импорт
# auto.py <- fsm.py <- review.py <- brief.py уже существует — обратный
# импорт brief.py -> pull.py тут не нужен, значение читается как строка).
PULL_CONFLICT_ROLE_STEP_MARKER = (
    "конфликт подтяжки: нужен шаг роли до следующего предварительного advance")

# Состояния, эскалация которых по тому же конфликту получает метку выше
# (SPEC 01M3EM7A84KE0W690M02VWPNXF, требования 1-2) — ровно те, из которых
# возврат из ЭТОЙ эскалации ведёт в `in_dev`, где следующий шаг и есть шаг
# разработчика, единственного, кому конфликт по силам разрешить. Основание
# набора: `escalated_from` пишут только эскалации собственных классов
# (провал агента, потолок бюджета, эскалация по содержимому артефакта
# роли), каждая непосредственно перед своей же сменой состояния, — а
# эскалация подтяжки его не пишет, и возврат считает состояние как
# `escalated_from or "in_dev"`. Три состояния — три точки подтяжки:
# `fsm::_approve_acceptance` и `canary::_pass_acceptance_gate`
# (`acceptance`), обработчик `fsm_advance::in_dev` (`in_dev`),
# `fsm_merge_gate::_sync_main_or_wait` (`merge_gate`). Состояние вне
# набора метку не получает: метка обещает читателям в `auto.py`, что шаг
# роли после возврата действительно состоится, — обещать это за
# состояние, из которого возврат уходит куда-то ещё, нечем.
# `verifying` — четвёртая точка (SPEC 01M4PMR5EVFK4KQDPWB1KEGM7V,
# требование 12): команда Оператора `pull-main` (`orchestrator/
# pull_main.py`); эскалация её конфликта тоже не пишет `escalated_from`,
# и возврат уходит в `in_dev`.
PULL_CONFLICT_MARKED_STATES = ("in_dev", "acceptance", "merge_gate", "verifying")

# Причина эскалации отказа ПОСЛЕ слияния на пути команды `pull-main` (SPEC
# 01M4PMR5EVFK4KQDPWB1KEGM7V, требование 13 (б)): слияние уже в ветке, а
# планка по ней не прогнана — оставить задачу в `verifying` значило бы
# отдать CI и мержу непроверенную голову.
UNVERIFIED_HEAD_REASON = "голова после подтяжки не проверена планкой"

# Фиксированный текст действия журнала (SPEC 01M3GKJ84XM5QPC6TK5EE307Q9,
# требование 7): аддитивный конфликт документов, слитый пультом. Список
# слитых файлов — в `detail`, тем же приёмом, что и запись о карте рядом:
# читатель журнала и тест находят запись по действию, не по перечислению.
ADDITIVE_CONFLICT_ACTION = "аддитивный конфликт слит"

# Фиксированный текст действия журнала (SPEC 01M4JMMH70NWJG72G422BFY1KC,
# требование 2): отказ шага авторазрешения конфликта подтяжки. Прежде такой
# отказ молча закрывал путь автоматики, и причина эскалации (например,
# регенерация карты под непригодным `python3`) в журнал не попадала. Шаг,
# код возврата и хвост stderr — в `detail`; запись делается ДО эскалации,
# сама эскалация не меняется.
AUTO_RESOLVE_STEP_FAILED_ACTION = "авторазрешение конфликта подтяжки: шаг отказал"

# Потолок хвоста stderr в записи выше (требование 2).
STEP_STDERR_TAIL = 500


class Fresh:
    """Ветка не отстала от origin (или сверка выродилась) — подтяжка не нужна."""

    def __repr__(self) -> str:
        return "Fresh()"

    def __eq__(self, other) -> bool:
        return isinstance(other, Fresh)


class Unavailable:
    """Сверка свежести не дала ответа: вершина origin main не получена или
    `gitcmd.commits_behind` вернул `None`. Только на пути команды
    `pull-main` (SPEC 01M4PMR5EVFK4KQDPWB1KEGM7V, требование 6): прежние
    вызыватели получают в этих случаях `Fresh()`, как до задачи; `reason` —
    какой из двух случаев."""

    def __init__(self, reason: str):
        self.reason = reason

    def __repr__(self) -> str:
        return f"Unavailable(reason={self.reason!r})"

    def __eq__(self, other) -> bool:
        return isinstance(other, Unavailable) and other.reason == self.reason


# Действие записи журнала об исходе `Unavailable` (пишет
# `fsm._pull_main_or_escalate`): без неё Оператор по журналу не различит,
# не ответил origin или не нашлась ветка (REVIEW 01M4PMR5EVFK4KQDPWB1KEGM7V,
# R1-F2).
UNAVAILABLE_ACTION = "сверка свежести не дала ответа"


class Pulled:
    """Подтяжка состоялась (или легитимно не требовала планки); `sha` —
    зафетченный sha main, влитый merge'ем."""

    def __init__(self, sha: str):
        self.sha = sha

    def __repr__(self) -> str:
        return f"Pulled(sha={self.sha!r})"

    def __eq__(self, other) -> bool:
        return isinstance(other, Pulled) and other.sha == self.sha


class Conflict:
    """Подтяжка отказала и обязана эскалировать; `files` — конфликтующие
    файлы (пусто, если причина не в конфликте содержимого — worktree
    недоступен, инцидент очистки, красные приёмочные), `note` — уже
    готовый текст `detail` эскалации."""

    def __init__(self, files: list, note: str):
        self.files = files
        self.note = note

    def __repr__(self) -> str:
        return f"Conflict(files={self.files!r}, note={self.note!r})"

    def __eq__(self, other) -> bool:
        return (isinstance(other, Conflict) and other.files == self.files
                and other.note == self.note)


class Refused:
    """Именованный отказ (не эскалация): планка не найдена в источнике либо
    перечень её долгоживущей группы не прочитан.
    `reason` — `None`, если чтение SPEC.md уже журналировано/напечатано
    узлом `fsm._read_foreign_branch_text_or_refuse` (нечего добавлять),
    иначе — готовый текст `detail`/сообщения отказа."""

    def __init__(self, reason: str | None):
        self.reason = reason

    def __repr__(self) -> str:
        return f"Refused(reason={self.reason!r})"

    def __eq__(self, other) -> bool:
        return isinstance(other, Refused) and other.reason == self.reason


def _conflicting_files(wt_path) -> list:
    """Файлы с неразрешённым конфликтом в worktree после неудачного `git
    merge` (SPEC T067, требование 1). Пустой список — git не ответил
    осмысленно — вызывающий код в этом случае не находит `[MAP_REL]` и
    уходит в безусловный abort+escalate."""
    res = gitcmd.in_repo(wt_path, "diff", "--name-only", "--diff-filter=U")
    if res is None or res.returncode != 0:
        return []
    return sorted(set(res.stdout.split()))


def _is_doc_path(rel: str) -> bool:
    """Документ в смысле аддитивного авторазрешения конфликта подтяжки
    (SPEC 01M3GKJ84XM5QPC6TK5EE307Q9, требование 4): путь внутри `docs/**`
    либо любой путь, оканчивающийся на `.md`.

    НЕ `ci_push_class.is_doc_path` (он читается этим же модулем рядом, для
    другого механизма — короткого замыкания «дифф main весь документный»):
    тот считает документами ещё и `tasks/**`, а `.md` — только в корне
    репозитория, и меняться под эту задачу не должен."""
    return rel.startswith("docs/") or rel.endswith(".md")


def _git_text(wt_path, *args: str, ok_codes=(0,)) -> str | None:
    """stdout git-команды в worktree задачи, либо `None` — git ответил
    кодом вне `ok_codes` или вывод не разобрался как текст.

    `UnicodeDecodeError` ловится здесь: `gitcmd.git` сворачивает в
    ненулевой код только `OSError`, а `subprocess.run(text=True)` на
    содержимом не в кодировке локали поднимает исключение мимо него —
    единственный узел всех новых чтений git закрывает этот класс сразу для
    стадий индекса, numstat и union-слияния, а не в одном из трёх мест.

    `ok_codes` — параметр, потому что `git diff --no-index` подразумевает
    `--exit-code`: код 1 у него означает «файлы различаются», штатный
    ответ, а не сбой."""
    try:
        res = gitcmd.in_repo(wt_path, *args)
    except UnicodeDecodeError:
        return None
    if res is None or res.returncode not in ok_codes:
        return None
    return res.stdout


def _side_added_lines(wt_path, base_file, side_file) -> int | None:
    """Число строк, ДОБАВЛЕННЫХ стороной слияния относительно базы (SPEC
    01M3GKJ84XM5QPC6TK5EE307Q9, требование 5), либо `None` — сторона не
    аддитивна: `git diff --no-index --numstat` обязан дать нуль в колонке
    удалений. Изменённая строка даёт удаление и аддитивной не считается;
    двоичный файл даёт «-» в обеих колонках и тоже не считается. Пустой
    вывод — стороны совпадают: ноль добавленных, ноль удалённых.

    Не `bool`, а число: то же самое `--numstat` даёт материал для
    пост-проверки union-слияния ниже (`_union_merged_text`, ответ
    Оператора ANSWER-1 п.1) — считать его вторым вызовом git незачем.

    Критерий применяется к файлу ЦЕЛИКОМ, не к конфликтным блокам
    (решение SPEC, требование 5): ошибка в эту сторону ведёт к прежней
    эскалации, не к потере строк."""
    out = _git_text(wt_path, "diff", "--no-index", "--numstat",
                    str(base_file), str(side_file), ok_codes=(0, 1))
    if out is None:
        return None
    added = 0
    for line in out.splitlines():
        columns = line.split("\t")
        if len(columns) < 2 or columns[1] != "0" or not columns[0].isdigit():
            return None
        added += int(columns[0])
    return added


def _line_count(text: str) -> int:
    """Число строк текста в том же счёте, в каком их считает `git diff
    --numstat`: последняя строка без завершающего перевода строки — всё
    равно строка, пустой текст — ноль строк."""
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def _union_merged_text(wt_path, rel: str, stage_dir,
                       rebase: bool = False) -> str | None:
    """Union-слияние трёх стадий индекса конфликтного файла `rel`, либо
    `None` — аддитивность не доказана (SPEC 01M3GKJ84XM5QPC6TK5EE307Q9,
    требования 5-6, 8).

    Стадии, оставленные неудачным merge: `:1:` — база слияния, `:2:` —
    ветка задачи, `:3:` — main. Отсутствие любой из них (файл добавлен
    обеими сторонами — базы нет вовсе) закрывает путь автоматики:
    «относительно базы» для такого файла не определено.

    Результат — `git merge-file -p --union <стадия main> <стадия базы>
    <стадия ветки>`: union-слияние средствами git, которое по построению
    не выбрасывает ни одной строки, а порядок аргументов задаёт порядок
    добавок в конфликтной области (первый аргумент — первым), то есть
    «main, затем ветка задачи» (требование 6).

    Стадии выкладываются в каталог ВНЕ рабочего дерева: `git
    checkout-index --stage=all --temp` игнорирует `--prefix` и кладёт
    свои `.merge_file_*` в корень дерева, где посторонние незакоммиченные
    файлы ловит гейт зон следующего шага.

    Итог union-слияния сверяется с арифметикой «база плюс добавки» —
    fail-closed пост-проверка (решение Оператора ANSWER-1 п.1 по
    замечанию R1-F1 ревью итерации 1). Аддитивности САМИХ СТОРОН для
    сохранности документа недостаточно: когда хунки сторон стоят ближе
    четырёх строк базы друг к другу, git склеивает их в ОДНУ конфликтную
    область, а `--union` конкатенирует такие области целиком — строки
    базы между хунками попадают в итог дважды, а добавка ветки уезжает в
    чужой раздел документа. Обе стороны при этом честно «+N, −0», git
    отвечает нулём, и без этой сверки пульт закоммитил бы порчу как
    удачную подтяжку (проверено на базе `## Open / - open: A / ## Closed
    / - closed: B`, где каждая сторона дописала по пункту в оба списка).
    Расхождение числа строк итога с суммой «строки базы + добавки обеих
    сторон» закрывает путь автоматики: конфликт уходит в прежнюю
    эскалацию. Слияние, где обе стороны внесли ОДНУ И ТУ ЖЕ добавку, той
    же сверкой тоже уходит в эскалацию (git засчитает её один раз) — то
    же безопасное направление ошибки, что и у остального модуля."""
    stages = {}
    base_text = None
    for stage in (1, 2, 3):
        text = _git_text(wt_path, "show", f":{stage}:{rel}")
        if text is None:
            return None
        path = stage_dir / f"stage{stage}"
        try:
            path.write_text(text, encoding="utf-8")
        except OSError:
            return None
        stages[stage] = path
        if stage == 1:
            base_text = text
    # При перебазировании стороны индекса обратны слиянию: `:2:` — main
    # (на неё кладётся коммит), `:3:` — ветка задачи. Порядок добавок
    # тот же — «main, затем ветка задачи» (SPEC 01M5WDB7JY0VJGHVKCABA2QC5T,
    # требование 11).
    main_stage, branch_stage = (stages[2], stages[3]) if rebase else (
        stages[3], stages[2])
    main_added = _side_added_lines(wt_path, stages[1], main_stage)
    branch_added = _side_added_lines(wt_path, stages[1], branch_stage)
    if main_added is None or branch_added is None:
        return None
    merged = _git_text(wt_path, "merge-file", "-p", "--union",
                       str(main_stage), str(stages[1]), str(branch_stage))
    if merged is None:
        return None
    if _line_count(merged) != _line_count(base_text) + main_added + branch_added:
        return None
    return merged


def _merged_doc_texts(wt_path, docs: list,
                      rebase: bool = False) -> dict | None:
    """Слитые тексты всех документов `docs` — либо `None`, если хотя бы
    один не доказан аддитивным. Считается ЦЕЛИКОМ до первой записи на
    диск: неудача на втором документе иначе оставила бы первый уже
    перезаписанным, и `git merge --abort` ветки эскалации (требование 8 —
    прежнее поведение байт-в-байт) упёрся бы в незакоммиченную правку."""
    with tempfile.TemporaryDirectory() as tmp:
        merged = {}
        for number, rel in enumerate(docs):
            stage_dir = Path(tmp) / str(number)
            stage_dir.mkdir()
            text = _union_merged_text(wt_path, rel, stage_dir, rebase)
            if text is None:
                return None
            merged[rel] = text
        return merged


def _journal_step_failure(conn, task_id: str, step: str, code,
                          stderr: str) -> None:
    """Запись журнала об отказе шага авторазрешения (SPEC
    01M4JMMH70NWJG72G422BFY1KC, требование 2): шаг, код возврата (`None` —
    процесс не ответил кодом) и хвост stderr не длиннее
    `STEP_STDERR_TAIL` символов."""
    tail = (stderr or "").strip()[-STEP_STDERR_TAIL:] or "пусто"
    code_text = "нет" if code is None else str(code)
    store.journal(conn, task_id, "orchestrator",
                  AUTO_RESOLVE_STEP_FAILED_ACTION,
                  f"шаг: {step}; код возврата: {code_text}; stderr: {tail}")


def _git_step_ok(conn, task_id: str, wt_path, *args: str) -> bool:
    """git-шаг авторазрешения; отказ (`None` или ненулевой код) — запись
    журнала `_journal_step_failure` и `False`."""
    res = gitcmd.in_repo(wt_path, *args)
    if res is not None and res.returncode == 0:
        return True
    if res is None:
        _journal_step_failure(conn, task_id, f"git {' '.join(args)}", None,
                              "git не ответил")
    else:
        _journal_step_failure(conn, task_id, f"git {' '.join(args)}",
                              res.returncode, res.stderr)
    return False


def _resolve_map_stage(conn, task_id: str, wt_path) -> bool:
    """Карта кодовой базы в конфликтном наборе (SPEC T067, требования 1-2,
    5): `checkout --theirs` + регенерация на слитом дереве worktree задачи
    + `add`. Коммит — не здесь: merge завершает ОДИН коммит подтяжки на
    весь набор (SPEC 01M3GKJ84XM5QPC6TK5EE307Q9, требования 7 и 9).

    Регенерация — под интерпретатором процесса пульта (`sys.executable`,
    SPEC 01M4JMMH70NWJG72G422BFY1KC, требование 1): голый `python3` из PATH
    окружения, где первым стоит интерпретатор ниже требуемого, падает на
    синтаксисе генератора и эскалировал конфликт, который пульт разрешает
    сам."""
    if not _git_step_ok(conn, task_id, wt_path, "checkout", "--theirs", MAP_REL):
        return False
    step = "регенерация карты scripts/codebase_map.py"
    try:
        regen = subprocess.run([sys.executable, "scripts/codebase_map.py"],
                               cwd=wt_path, capture_output=True, text=True)
    except OSError as exc:
        _journal_step_failure(conn, task_id, step, None, str(exc))
        return False
    if regen.returncode != 0:
        _journal_step_failure(conn, task_id, step, regen.returncode,
                              regen.stderr)
        return False
    return _git_step_ok(conn, task_id, wt_path, "add", MAP_REL)


def _map_journal_detail(files: list) -> str:
    """`detail` записи о карте. Набор из одной карты сохраняет
    СЕГОДНЯШНИЙ текст дословно (SPEC 01M3GKJ84XM5QPC6TK5EE307Q9,
    требование 9); в наборе с документами «единственный конфликтующий
    файл» было бы неправдой."""
    if files == [MAP_REL]:
        return (f"{MAP_REL} — единственный конфликтующий файл, разрешён "
                f"checkout --theirs + регенерация scripts/codebase_map.py на "
                f"слитом дереве worktree задачи")
    return (f"{MAP_REL} разрешён checkout --theirs + регенерация "
            f"scripts/codebase_map.py на слитом дереве worktree задачи; "
            f"остальные конфликтные файлы набора — аддитивные документы")


def _auto_resolve_conflict(conn, task_id: str, wt_path, source_branch: str,
                           files: list) -> bool:
    """Пульт разрешает конфликт подтяжки сам (SPEC T067; SPEC
    01M3GKJ84XM5QPC6TK5EE307Q9, требования 4-9): КАЖДЫЙ конфликтный файл —
    либо карта кодовой базы (разрешается регенерацией, как и до задачи),
    либо документ, каждый конфликт которого аддитивен (разрешается
    union-слиянием стадий индекса). Обе части завершает ТОТ ЖЕ один
    коммит подтяжки, что и удачный merge.

    `True` — merge завершён, подтяжка продолжается как обычная удачная
    подтяжка без конфликта; `False` — путь автоматики закрыт (не-документ
    в наборе, недоказанная аддитивность, любой неуспешный ответ git):
    merge НЕ завершён, вызывающий код обязан сам сделать `git merge
    --abort` и эскалировать тем же путём, что и до задачи."""
    docs = [rel for rel in files if rel != MAP_REL]
    if not all(_is_doc_path(rel) for rel in docs):
        return False
    merged = _merged_doc_texts(wt_path, docs) if docs else {}
    if merged is None:
        return False

    for rel, text in merged.items():
        try:
            (Path(wt_path) / rel).write_text(text, encoding="utf-8")
        except OSError as exc:
            _journal_step_failure(conn, task_id, f"запись слитого {rel}",
                                  None, str(exc))
            return False
        if not _git_step_ok(conn, task_id, wt_path, "add", rel):
            return False
    if MAP_REL in files and not _resolve_map_stage(conn, task_id, wt_path):
        return False

    project = store.task_target(conn, task_id)
    if not _git_step_ok(conn, task_id, wt_path,
                        *gitcmd.pult_identity_args(project), "commit", "-m",
                        gitcmd.pult_message(
                            checkpoint.pult_subject(
                                conn, task_id, f"подтяжка {source_branch}"),
                            project)):
        return False
    gitcmd.journal_pult_commit(conn, task_id, project, gitcmd.head_sha(wt_path),
                               "авторазрешение конфликта подтяжки")
    if MAP_REL in files:
        store.journal(
            conn, task_id, "orchestrator",
            "конфликт подтяжки: карта авторазрешена регенерацией",
            _map_journal_detail(files))
    if docs:
        store.journal(
            conn, task_id, "orchestrator", ADDITIVE_CONFLICT_ACTION,
            f"{', '.join(docs)} — union-слияние стадий индекса средствами "
            f"git merge-file, порядок добавок: main, затем ветка задачи")
    return True


def _merge_conflict_note(files: list, merge) -> str:
    """`detail` эскалации неразрешённого конфликта подтяжки (SPEC
    01M1REVMB50SND1KJ3CYQMV2ST, требование 1, AC-1..AC-3): список
    конфликтных файлов, затем хвосты `stdout`/`stderr` `git merge` (по
    500 символов каждый — git пишет «CONFLICT (content): …»/«Automatic
    merge failed» в `stdout`, не в `stderr`). Части, которых нет,
    в результат не попадают."""
    parts = []
    if files:
        parts.append("конфликтные файлы: " + ", ".join(files))
    if merge is not None:
        stdout_tail = merge.stdout.strip()[:500]
        if stdout_tail:
            parts.append(stdout_tail)
        stderr_tail = merge.stderr.strip()[:500]
        if stderr_tail:
            parts.append(stderr_tail)
    if not parts:
        return "git не ответил осмысленно" if merge is not None else "git не ответил"
    return "; ".join(parts)


# Префикс детали журнала `checkpoint.STRAY_WORKTREE_FILES_ACTION` (SPEC
# 01M290PVYG2VJK6442H5BAX9MA, AC-2): `_clean_worktree_before_merge` снимает
# его, чтобы не дублировать «посторонние файлы в worktree» дважды подряд
# внутри собственного отказа AC-3/AC-4 ниже.
_STRAY_DETAIL_PREFIX = f"{checkpoint.STRAY_WORKTREE_FILES_ACTION}: "


def _clean_worktree_before_merge(conn, task_id: str, wt_path) -> str | None:
    """Очистка worktree ДО `git merge` (SPEC 01M1RA0R9AH9RBAHD4A2Z5SEWQ,
    требования 1-2): незакоммиченная `docs/codebase-map.md` отбрасывается
    (merge её всё равно перегенерирует), прочий WIP вне `tasks/<id>/`
    фиксируется чекпоинтом — без этого git отказывал бы merge'у отдельно
    от содержательного конфликта («... would be overwritten by merge»).

    Возврат — `None` в штатном случае; список посторонних файлов (текстом,
    через запятую) — если `checkpoint.commit_pull_checkpoint` отказала
    коммиту целиком из-за пути вне зон задачи (SPEC
    01M290PVYG2VJK6442H5BAX9MA, AC-3): читается по СВЕЖЕЙ записи журнала
    `checkpoint.STRAY_WORKTREE_FILES_ACTION`, добавленной этим самым
    вызовом (тот же приём отсечки, что `auto._run_paused_refusal`), не по
    возврату `commit_pull_checkpoint` — её контракт (`str`) зафиксирован
    существующими `tests/test_timeout_checkpoint.py::
    CommitPullCheckpointTest`, менять его нельзя (AC-8)."""
    gitcmd.in_repo(wt_path, "checkout", "--", MAP_REL)
    journaled_before = len(store.task_steps(conn, task_id))
    checkpoint.commit_pull_checkpoint(conn, task_id, wt_path)
    for row in store.task_steps(conn, task_id)[journaled_before:]:
        if row["action"] == checkpoint.STRAY_WORKTREE_FILES_ACTION:
            detail = row["detail"]
            if detail.startswith(_STRAY_DETAIL_PREFIX):
                return detail[len(_STRAY_DETAIL_PREFIX):]
            return detail
    return None


def _run_merge(conn, wt_path, base: str, task_id: str, source_branch: str,
               project: str | None = None):
    """`git merge --no-ff` зафетченного sha main в worktree задачи —
    не rebase, ветка задачи в аргументах не упоминается и не трогает
    main ни байтом (ADR-0006 п.2). Merge-коммит — коммит пульта (SPEC
    01M5WDB7JY0VJGHVKCABA2QC5T, требования 2-4), первая строка — по
    шаблону проекта задачи (SPEC 01M6RN8EY72K25GZ60NSJVVEGG, требование 3)."""
    return gitcmd.in_repo(wt_path, *gitcmd.pult_identity_args(project),
                          "merge", "--no-ff", base, "-m",
                          gitcmd.pult_message(
                              checkpoint.pult_subject(
                                  conn, task_id, f"подтяжка {source_branch}"),
                              project))


def _handle_merge_failure(conn, task_id: str, state: str, branch: str,
                          source_branch: str, merge, wt_path) -> Conflict:
    """Merge не удался (`merge is None` или `returncode != 0`) — различает
    инцидент очистки worktree (SPEC 01M1RA0R9AH9RBAHD4A2Z5SEWQ, требование
    4/AC-6), конфликт, который пульт разрешает сам (карта кодовой базы —
    SPEC T067, аддитивные документы — SPEC 01M3GKJ84XM5QPC6TK5EE307Q9,
    требования 4-9; `None` возвратом, эскалации нет) и неразрешаемый
    конфликт; оба остальных исхода эскалируют (`store.set_state`), но с
    разным текстом — возвращается готовый `Conflict(files, note)`."""
    stderr = merge.stderr if merge is not None else ""
    if PULL_OVERWRITE_MARKER in stderr:
        note = stderr.strip()[:500]
        detail = (f"подтяжка {source_branch} в ветку {branch} отказала "
                  f"после попытки очистки worktree — {note}")
        store.set_state(conn, task_id, "escalated", "fsm", expected_state=state,
                        detail=detail)
        alerts.raise_alert(
            conn, task_id, "incident", "fsm",
            f"подтяжка {branch} отказала после очистки worktree: {note}")
        return Conflict([], detail)

    files = _conflicting_files(wt_path) if merge is not None else []
    if merge is not None and files and _auto_resolve_conflict(
            conn, task_id, wt_path, source_branch, files):
        return None

    abort = gitcmd.in_repo(wt_path, "merge", "--abort")
    note = _merge_conflict_note(files, merge)
    if abort is None or abort.returncode != 0:
        note += (f"; git merge --abort не удался: "
                f"{abort.stderr.strip()[:200] if abort is not None else 'git не ответил'}")
    detail = f"конфликт подтяжки {source_branch} в ветку {branch}: {note}"
    review_checkpoint.return_to_work(conn, task_id, "escalated", "fsm", expected_state=state,
                                     detail=detail)
    if state in PULL_CONFLICT_MARKED_STATES:
        # SPEC 01M3EM7A84KE0W690M02VWPNXF, требования 1-3: метятся все три
        # состояния набора, не одно `in_dev`. Основание — сама эта
        # эскалация `escalated_from` не пишет, а возврат берёт состояние
        # как `escalated_from or "in_dev"`: из `acceptance` и `merge_gate`
        # он уходит в `in_dev` ровно так же, и следующий шаг там — шаг
        # разработчика, до которого метка и обязана дожить. Без неё `auto`
        # после возврата делал предварительный advance, повторял ту же
        # подтяжку, ловил тот же конфликт и эскалировал снова — лишний
        # круг `answer`/`approve` Оператора на каждый конфликт (живой
        # случай 21.09, задача 01M31DRD81). `detail` — тот же, что у
        # записи эскалации: по нему Оператор читает, ЧЕМ помечена задача.
        store.journal(conn, task_id, "fsm", PULL_CONFLICT_ROLE_STEP_MARKER, detail)
    return Conflict(files, detail)


def _materialize_and_run_plank(conn, task_id: str, t, branch: str,
                               source_branch: str, wt_path, state: str,
                               base: str, read_branch_text_or_refuse):
    """Планка — из АРТЕФАКТНОЙ ветки задачи, материализованная НА МЕСТЕ, в
    тот же worktree, на котором только что прошёл merge (SPEC
    01M1R9YEK08XEQWBFX0929WFVJ/01M1RNZ6V7TTTTYAHBMF8JBQQS). Планка не
    найдена — легитимно только когда SPEC пропустила `tests_writing`
    (`skip_tests`) или не несёт AC-разметки; иначе — именованный отказ
    (SPEC 01M1R9YEK08XEQWBFX0929WFVJ, AC-3).

    `tasks/<task_id>/acceptance_tests/` убирается из worktree в `finally`
    (SPEC 01M2B6JNFD381MZT70CVB5NJQC, требование 2/AC-3), если каталога
    там не было ДО этого вызова `acceptance.materialize_from_branch`:
    диск нужен планке только на время прогона в этой функции, источник
    истины остаётся артефактная ветка задачи (SPEC «Не входит»). Каталог,
    реально существовавший на диске до материализации (устаревший прогон
    прошлой версии этой функции, ручное вмешательство), не трогается —
    только то, что материализовала САМА эта материализация. `finally`,
    не последняя строка перед `return` — уборка обязана отработать на
    ЛЮБОМ исходе функции (`Pulled` после зелёной планки, `Conflict` после
    красной, `Refused`, если планка не найдена, но SPEC требует
    AC-разметку), не только на счастливом пути; сам факт уборки не
    журналируется отдельной записью (требование 3/AC-5 — штатное
    действие, не событие, о котором стоит сообщать Оператору)."""
    artifact_branch_name, _ = artifact_source.resolve(conn, task_id)
    tests_dir = wt_path / "tasks" / task_id / "acceptance_tests"
    preexisting = tests_dir.is_dir()
    try:
        tdir = acceptance.materialize_from_branch(task_id, artifact_branch_name,
                                                   wt_path)
        if not acceptance.plank_present(tdir / "acceptance_tests"):
            spec_text = read_branch_text_or_refuse(conn, task_id, artifact_branch_name,
                                                   "SPEC.md")
            if spec_text is None:
                return Refused(None)
            meta = yamlmini.frontmatter(spec_text) or {}
            if guard.requires_ac_markup(meta):
                detail = (
                    f"планка не найдена в источнике: артефактная ветка "
                    f"{artifact_branch_name} не несёт tasks/{task_id}/"
                    f"acceptance_tests/, а tests_writing не пропущена "
                    f"легитимно (skip_tests не задан в SPEC)")
                store.journal(
                    conn, task_id, "fsm",
                    "переход отклонён: планка не найдена в источнике", detail)
                print(f"[{task_id}] переход отклонён: {detail}")
                return Refused(detail)
            return Pulled(base)

        # Долгоживущая группа (SPEC 01M3XVW94Z8E8R71XN7QWYMSP4, требования
        # 1-3) — тем же узлом и тем же вызовом, что прогон на
        # `in_dev -> verifying`: планка, целиком долгоживущая по ADR-0020,
        # без неё даёт pytest «collected 0 items» и ложную эскалацию.
        # Импорт здесь, не наверху: `advance_gates.acceptance` импортирует
        # `fsm`, а `fsm` — этот модуль.
        # Цели — файлы перечня и узлы функций общих файлов (SPEC
        # 01M8RMM649BJKFCAQ894XBYFW5, требование 3).
        from .advance_gates import acceptance as acceptance_gates
        targets_, reason = acceptance_gates.long_lived_targets(
            task_id, t, t["target"] or config.DEFAULT_TARGET)
        if targets_ is None:
            # Сбой чтения — отказ, не прогон одной разовой группы
            # (ADR-0002, fail-closed): иначе зелёная разовая группа молча
            # пропустила бы непрогнанные долгоживущие файлы.
            detail = (f"перечень долгоживущих файлов планки не прочитан "
                      f"после подтяжки {source_branch}: {reason}")
            store.journal(
                conn, task_id, "fsm",
                "переход отклонён: перечень долгоживущих файлов не прочитан",
                detail)
            print(f"[{task_id}] переход отклонён: {detail}")
            return Refused(detail)
        long_lived = targets_ if t["tests_locked_sha"] else []
        # Профиль `pytest-own` проекта задачи — каналом `command` (SPEC
        # 01M52EEHSRD93WMPHWB5VJYRKD); иначе — прежний вызов без него.
        from . import project_profile, targets
        try:
            own = acceptance.task_own_profile(conn, task_id)
        except targets.ComponentsPending as exc:
            # Компонент задачи не выбран — отказ, не прогон прежним
            # раннером пульта (SPEC 01M5JGSAANR1NZYQD4FCSVE48Y, требование 2).
            detail = (f"планка после подтяжки {source_branch} не прогнана: "
                      f"{exc}")
            store.journal(conn, task_id, "fsm", project_profile.REFUSAL_ACTION,
                          detail)
            print(f"[{task_id}] переход отклонён: {detail}")
            return Refused(detail)
        kwargs = {"command": own} if own is not None else {}
        # Дерево прогона — то же, что на рубеже `in_dev -> verifying` и на
        # автогейте: HEAD рабочей копии после слияния плюс приложения PLAN
        # (SPEC 01M5NPVRRK9R6S6SD40CBJZYPT). Без него планка, проверяющая
        # результат приложения, краснела после подтяжки при зелёном рубеже.
        from . import appendix_tree
        from .advance_gates import plan_appendix
        with contextlib.ExitStack() as stack:
            tree = stack.enter_context(appendix_tree.suite_tree(
                conn, task_id, wt_path,
                not_run=f"планка после подтяжки {source_branch} не прогнана"))
            if tree.root is None:
                # Тем же действием, что на рубеже verifying: отказ по
                # содержимому PLAN чинит роль, сбой git — нет.
                if tree.fixable:
                    action = plan_appendix.PLAN_APPENDIX_INAPPLICABLE_REFUSAL_ACTION
                else:
                    action = plan_appendix.PLAN_APPENDIX_GATE_FAILURE_ACTION
                store.journal(conn, task_id, "fsm", action, tree.refusal)
                print(f"[{task_id}] переход отклонён: {tree.refusal}")
                return Refused(tree.refusal)
            run_cwd, run_tdir = wt_path, tdir
            if tree.root != wt_path:
                # Во временном дереве планки нет: выкладка — тем же узлом,
                # что на рубеже verifying, уборка — его же `finally`.
                # Выкладка в рабочей копии выше остаётся под прежним учётом
                # `preexisting`.
                run_cwd = tree.root
                run_tdir = stack.enter_context(acceptance.plank_in_code_copy(
                    task_id, artifact_branch_name, run_cwd))
            if long_lived:
                green, tail = acceptance.run(run_tdir, cwd=run_cwd,
                                             extra=long_lived, **kwargs)
            else:
                green, tail = acceptance.run(run_tdir, cwd=run_cwd, **kwargs)
        if not green:
            detail = (f"приёмочные тесты красные после подтяжки {source_branch} "
                      f"(слияние сохранено, откат не выполняется):\n{tail}")
            store.set_state(conn, task_id, "escalated", "fsm", expected_state=state,
                            detail=detail)
            return Conflict([], detail)
        return Pulled(base)
    finally:
        if not preexisting and tests_dir.is_dir():
            shutil.rmtree(tests_dir)


def _git_in(repo_path, *args: str):
    """git-команда в клоне проекта задачи `repo_path` (ADR-0021 п.1: для
    любого проекта, включая артель, — не главная копия)."""
    return gitcmd.in_repo(repo_path, *args)


def _diff_names_in(repo_path, a: str, b: str) -> list | None:
    res = _git_in(repo_path, "diff", "--name-only", a, b)
    if res is None or res.returncode != 0:
        return None
    return [p for p in res.stdout.splitlines() if p]


def _doc_only_main_advance(branch: str, base: str, repo_path) -> list | None:
    """Файлы диффа main от точки расхождения (`merge-base(branch, base)`)
    до `base` — только если ВСЕ документные (`ci_push_class.is_doc_path`,
    SPEC 01M2ARQMTYRNPR5HRXAPCBAXNY, требование 1) И не пересекаются с
    диффом ветки от той же точки расхождения до `branch`. `None` —
    подтяжка нужна как прежде: недокументный либо пересекающийся файл, а
    также git, не ответивший ни на один из трёх запросов (`merge-base`,
    два `diff --name-only`) — fail-closed на ПРЕЖНЕЕ поведение
    (подтяжка), не на новое «пропустить» (AC-2)."""
    point_res = _git_in(repo_path, "merge-base", branch, base)
    if point_res is None or point_res.returncode != 0:
        return None
    point = point_res.stdout.strip()
    if not point:
        return None
    main_files = _diff_names_in(repo_path, point, base)
    if main_files is None or not all(ci_push_class.is_doc_path(f) for f in main_files):
        return None
    branch_files = _diff_names_in(repo_path, point, branch)
    if branch_files is None or set(main_files) & set(branch_files):
        return None
    return main_files


def _record_acceptance_pull(conn, task_id, branch, wt, before, base, automatic):
    """Свидетельство собственной операции, а не доверие произвольной HEAD.

    Кроме родителей проверяется ровно один новый переход reflog своей
    ветки от снятой до merge головы. Авторазрешение завершает тот же merge
    командой commit; его результат проходит эту же проверку.
    """
    from . import github_adapter, targets
    ref = "refs/heads/" + branch
    log = gitcmd.in_repo(wt, "reflog", "show", "-2", "--format=%H%x00%gs", ref)
    if log is None or log.returncode:
        return False
    lines = [line.split("\0", 1) for line in log.stdout.splitlines()]
    if len(lines) != 2 or any(len(line) != 2 for line in lines):
        return False
    head, operation = lines[0]
    prefix = "commit (merge): " if automatic else f"merge {base}: "
    if not before or head == before or lines[1][0] != before or not operation.startswith(prefix):
        return False
    parents = gitcmd.in_repo(wt, "rev-list", "--parents", "-n", "1", head)
    current = gitcmd.in_repo(wt, "symbolic-ref", "-q", "HEAD")
    if (parents is None or parents.returncode or parents.stdout.strip() != f"{head} {before} {base}"
            or current is None or current.returncode or current.stdout.strip() != ref
            or gitcmd.head_sha(wt) != head):
        return False
    published_before = ""
    entry = targets.target(config.DEFAULT_TARGET)
    if github_adapter._publication_destination(wt, entry):
        observed, error = gitcmd.remote_ref_state(ref, repo=wt)
        if not error and observed and gitcmd.is_ancestor(observed, before, repo=wt):
            published_before = observed
    store.journal(conn, task_id, "orchestrator", github_adapter.ACCEPTANCE_PULL_CREATED,
                  json.dumps(dict(task=task_id, branch=branch, before=before,
                                  base=base, head=head,
                                  repository=gitcmd.url_key(entry.get("url") or ""),
                                  published_before=published_before), sort_keys=True))
    return True


def evaluate(conn, task_id: str, t, state: str, *, origin_main_source,
            origin_main_sha, read_branch_text_or_refuse,
            repo_path=None, run_plank=True, operator_pull=False,
            merge_main=True):
    """Исход подтяжки главной ветки target'а задачи в её ветку — вызывается
    из `fsm._pull_main_or_escalate`. `origin_main_source`/`origin_main_sha`/
    `read_branch_text_or_refuse` — узлы `fsm.py`, инъекция параметрами (не
    импорт `fsm` этим модулем — см. докстринг файла).

    `repo_path` (SPEC 01M1R5B33CC7E6BZK085XV3ZCX, требование 3, AC-4;
    SPEC 01M42PENCS26D0656X8FR7DFA7, требование 2) — клон проекта задачи
    (`orchestrator/repo_context.py`) для любого проекта, включая артель:
    сравнение (`gitcmd.commits_behind`) идёт в нём, сам merge — в рабочей
    копии задачи `worktrees/<id>/` этого клона (`workspace.ensure`).

    `behind > 0`, но весь дифф main от точки расхождения — документные
    файлы (`ci_push_class.is_doc_path`), не пересекающиеся с диффом ветки
    (`_doc_only_main_advance`, SPEC 01M2ARQMTYRNPR5HRXAPCBAXNY) — тоже
    `Fresh()`, ДО заведения worktree: чисто документные коммиты main
    (копилка/бэклог/ADR) не обязаны вызывать подтяжку, когда они не
    затрагивают файлы самой ветки.

    `run_plank=False` — подтяжка перед шагом разработчика (SPEC
    01M443BPQEA9ZMJ3R50THNB1MF, требование 6): планка там заведомо
    красна — её зеленит как раз предстоящий шаг, — и её прогон после
    слияния превратил бы каждую подтяжку в эскалацию. Исход слияния —
    `Pulled(base)` без прогона; на выходе из `in_dev` планку гоняет
    прежняя точка подтяжки.

    `operator_pull=True` — путь команды Оператора `pull-main` (SPEC
    01M4PMR5EVFK4KQDPWB1KEGM7V, требования 5, 6, 13): Оператор зовёт
    подтяжку ровно тогда, когда она нужна, поэтому (1) документный дифф
    main её не пропускает; (2) неполученная вершина origin main и
    `commits_behind` → `None` — `Unavailable`, а не `Fresh()`, иначе сбой
    git неотличим от «main уже в ветке»; (3) отказ ПОСЛЕ слияния
    эскалирует задачу причиной `UNVERIFIED_HEAD_REASON`. Прежние
    вызыватели (`False`) получают прежние исходы.

    `merge_main=False` — переход `in_dev -> verifying` проекта с `freshness:
    rebase` (SPEC 01M5WDB7JY0VJGHVKCABA2QC5T, требования 8, 10): узел
    выполняет чекпоинт WIP и отказ «посторонние файлы», но не `git merge` и
    не прогон планки — ветку перебазирует `prepare_branch` после рубежей
    перехода. Исход `Pulled(base)` значит «main впереди, нужна подтяжка».
    """
    branch = t["branch"]
    target_name = t["target"] or config.DEFAULT_TARGET
    if repo_path is None:
        # Не назван — клон проекта задачи, тот же адрес для сравнения и
        # для `_doc_only_main_advance` (не `-C None` и не главная копия).
        repo_path = workspace.repo(target_name)
    source = origin_main_source(target_name)
    source_branch = source[1] if source is not None else config.MAIN_BRANCH
    base = origin_main_sha(target_name)
    if not base:
        if operator_pull:
            return Unavailable(f"вершина {source_branch} в origin не получена")
        return Fresh()
    behind = gitcmd.commits_behind(branch, base=base, repo=repo_path)
    if behind is None and operator_pull:
        return Unavailable(f"отставание ветки {branch} от {source_branch} "
                           f"({base}) не определено — git не ответил")
    if not behind:
        return Fresh()

    doc_files = (None if operator_pull
                 else _doc_only_main_advance(branch, base, repo_path))
    if doc_files is not None:
        store.journal(
            conn, task_id, "fsm",
            f"свежесть: {len(doc_files)} документных коммитов main без подтяжки",
            ", ".join(doc_files[:10]))
        return Fresh()

    wt_path, error = workspace.ensure(task_id, branch)
    if error is not None:
        detail = (f"подтяжка {source_branch} отменена: worktree "
                  f"задачи не создан — {error}")
        store.set_state(conn, task_id, "escalated", "fsm",
                        expected_state=state, detail=detail)
        return Conflict([], detail)

    stray = _clean_worktree_before_merge(conn, task_id, wt_path)
    if stray is not None:
        # SPEC 01M290PVYG2VJK6442H5BAX9MA, AC-3/AC-4: посторонний файл на
        # чекпоинте перед подтяжкой отказывает переходу ЦЕЛИКОМ (`git
        # merge` не начинается, задача остаётся в прежнем состоянии — не
        # эскалирует, `store.set_state` здесь не звонится, в отличие от
        # `Conflict` ниже) — именованная причина, которой останавливается
        # `auto` вместо повторной попытки той же безнадёжной подтяжки.
        detail = (f"посторонние файлы в worktree — решение Оператора: "
                 f"{stray}")
        store.journal(conn, task_id, "fsm",
                      "переход отклонён: посторонние файлы в worktree",
                      detail)
        print(f"[{task_id}] переход отклонён: {detail}")
        return Refused(detail)
    if not merge_main:
        return Pulled(base)
    project = store.task_target(conn, task_id)
    witness_required = (state == "acceptance"
                        and acceptance.acceptance_publication_applies(conn, task_id, "operator"))
    before = gitcmd.head_sha(wt_path) if witness_required else ""
    merge = _run_merge(conn, wt_path, base, task_id, source_branch, project)
    if merge is None or merge.returncode != 0:
        outcome = _handle_merge_failure(conn, task_id, state, branch,
                                        source_branch, merge, wt_path)
        if outcome is not None:
            return outcome
    else:
        gitcmd.journal_pult_commit(conn, task_id, project,
                                   gitcmd.head_sha(wt_path), "подтяжка")

    witness_error = ""
    if witness_required:
        from . import targets
        try:
            witnessed = _record_acceptance_pull(
                conn, task_id, branch, wt_path, before, base,
                automatic=merge is None or merge.returncode != 0)
        except (OSError, ValueError, subprocess.TimeoutExpired, targets.TargetsError,
                sqlite3.Error) as exc:
            witnessed, witness_error = False, f": {exc}"
    if witness_required and not witnessed:
        detail = acceptance.acceptance_retry_hint(
            task_id, gitcmd.head_sha(wt_path), "publication_refused",
            f"происхождение созданной головы подтяжки не подтверждено{witness_error}; "
            "нужно восстановить проверяемое свидетельство создания этой версии "
            "либо штатно подготовить подтверждённую версию ветки")
        try:
            store.journal(conn, task_id, "fsm", "подтяжка: свидетельство не получено", detail)
        except sqlite3.Error as exc:
            detail += f"; диагностическая запись журнала недоступна: {exc}"
        print(detail)
        return Refused(detail)

    if not run_plank:
        return Pulled(base)
    outcome = _materialize_and_run_plank(conn, task_id, t, branch, source_branch,
                                         wt_path, state, base,
                                         read_branch_text_or_refuse)
    if operator_pull and isinstance(outcome, Refused):
        why = outcome.reason or "SPEC.md не прочитан с артефактной ветки"
        detail = (f"{UNVERIFIED_HEAD_REASON}: подтяжка {source_branch} в "
                  f"ветку {branch} состоялась, но {why}")
        store.set_state(conn, task_id, "escalated", "fsm",
                        expected_state=state, detail=detail)
        return Conflict([], detail)
    return outcome


# Подготовка ветки на переходе `in_dev -> verifying` (SPEC
# 01M5WDB7JY0VJGHVKCABA2QC5T, требования 7-11; ADR-0029 п. 4-6): сжатие
# коммитов задачи в один и перебазирование на голову main — ПОСЛЕ всех
# рубежей перехода, перед отправкой. Переписываются только коммиты,
# прошедшие рубежи: незакоммиченная правка отказывает переходу.
PREPARE_DIRTY_ACTION = "переход отклонён: незакоммиченная правка перед сжатием"
PREPARE_FAILED_ACTION = "переход отклонён: сжатие ветки не выполнено"
REBASE_MAP_ACTION = "конфликт перебазирования: карта авторазрешена регенерацией"
BRANCH_RESTORED_ACTION = "ветка возвращена к голове до сжатия"


class Prepared:
    """Ветка подготовлена: `before` — голова до сжатия (коммиты роли),
    `rewritten` — голова переписана этим переходом."""

    def __init__(self, before: str, rewritten: bool):
        self.before = before
        self.rewritten = rewritten

    def __repr__(self) -> str:
        return f"Prepared(before={self.before!r}, rewritten={self.rewritten!r})"


def commit_title(conn, task_id: str, t, entry: dict) -> str:
    """Сообщение сжатого коммита по `policy.commit_template`: `{text}` —
    название задачи, `{id}` — её id, `{ref}` — ключ ссылки системы
    `ref_required`."""
    from . import targets
    template = entry.get("commit_template") or targets.DEFAULT_COMMIT_TEMPLATE
    ref = ""
    if "{ref}" in template:
        system = entry.get(targets.REF_REQUIRED_FIELD)
        for row in store.external_refs(conn, store.REF_KIND_TASK, task_id):
            if row["system"] == system:
                ref = row["key"]
                break
    return (template.replace("{id}", task_id).replace("{ref}", ref)
            .replace("{text}", t["title"] or task_id))


def _uncommitted_paths(wt_path, task_id: str) -> list | None:
    """Незакоммиченные пути рабочей копии (в том числе неотслеживаемые),
    кроме документов задачи `tasks/<id>/`; None — git не ответил."""
    res = gitcmd.in_repo(wt_path, "status", "--porcelain",
                         "--untracked-files=all")
    if res is None or res.returncode != 0:
        return None
    own = f"tasks/{task_id}/"
    paths = [line[3:] for line in res.stdout.splitlines() if len(line) > 3]
    return [p for p in paths if not p.strip('"').startswith(own)]


def _prepare_refused(conn, task_id: str, action: str, detail: str) -> Refused:
    store.journal(conn, task_id, "fsm", action, detail)
    print(f"[{task_id}] переход отклонён: {detail}")
    return Refused(detail)


def _git_failure(res) -> str:
    if res is None:
        return "git не ответил"
    text = (res.stderr or res.stdout or "").strip()
    return text[-STEP_STDERR_TAIL:] or f"код {res.returncode}"


def _reset_to(wt_path, sha: str, mode: str = "--hard") -> bool:
    res = gitcmd.in_repo(wt_path, "reset", "-q", mode, sha)
    return res is not None and res.returncode == 0


def _regenerate_map(conn, task_id: str, wt_path) -> bool:
    """Карта кодовой базы — выход `scripts/codebase_map.py` на дереве
    перебазирования (не объединение сторон), интерпретатором пульта —
    тот же приём, что `_resolve_map_stage`."""
    step = "регенерация карты scripts/codebase_map.py"
    try:
        regen = subprocess.run([sys.executable, "scripts/codebase_map.py"],
                               cwd=wt_path, capture_output=True, text=True)
    except OSError as exc:
        _journal_step_failure(conn, task_id, step, None, str(exc))
        return False
    if regen.returncode != 0:
        _journal_step_failure(conn, task_id, step, regen.returncode,
                              regen.stderr)
        return False
    return _git_step_ok(conn, task_id, wt_path, "add", MAP_REL)


def _resolve_rebase_conflict(conn, task_id: str, wt_path, files: list,
                             ident: list) -> bool:
    """Конфликт перебазирования, который пульт разрешает сам (требование
    11): карта — регенерацией, аддитивные документы — прежним правилом
    подтяжки; затем `rebase --continue`. `False` — путь автоматики закрыт,
    перебазирование не завершено."""
    docs = [rel for rel in files if rel != MAP_REL]
    if not all(_is_doc_path(rel) for rel in docs):
        return False
    merged = _merged_doc_texts(wt_path, docs, rebase=True) if docs else {}
    if merged is None:
        return False
    for rel, text in merged.items():
        try:
            (Path(wt_path) / rel).write_text(text, encoding="utf-8")
        except OSError as exc:
            _journal_step_failure(conn, task_id, f"запись слитого {rel}",
                                  None, str(exc))
            return False
        if not _git_step_ok(conn, task_id, wt_path, "add", rel):
            return False
    if MAP_REL in files and not _regenerate_map(conn, task_id, wt_path):
        return False
    if not _git_step_ok(conn, task_id, wt_path, "-c", "core.editor=true",
                        *ident, "rebase", "--continue"):
        return False
    if MAP_REL in files:
        store.journal(conn, task_id, "orchestrator", REBASE_MAP_ACTION,
                      f"{MAP_REL} — регенерация scripts/codebase_map.py на "
                      f"дереве перебазирования, не объединение сторон")
    if docs:
        store.journal(
            conn, task_id, "orchestrator", ADDITIVE_CONFLICT_ACTION,
            f"{', '.join(docs)} — union-слияние стадий индекса средствами "
            f"git merge-file при перебазировании, порядок добавок: main, "
            f"затем ветка задачи")
    return True


def _rebase(conn, task_id: str, t, state: str, wt_path, base: str,
            before: str, project: str):
    """Перебазирование сжатого коммита на `base`; None — состоялось,
    иначе `Conflict` — задача эскалирована прежним путём конфликта
    подтяжки, ветка возвращена к голове до сжатия."""
    ident = gitcmd.pult_identity_args(project)
    res = gitcmd.in_repo(wt_path, *ident, "rebase", "-q", base)
    if res is not None and res.returncode == 0:
        return None
    files = _conflicting_files(wt_path) if res is not None else []
    if files and _resolve_rebase_conflict(conn, task_id, wt_path, files, ident):
        return None
    abort = gitcmd.in_repo(wt_path, "rebase", "--abort")
    note = _merge_conflict_note(files, res)
    if abort is None or abort.returncode != 0:
        note += f"; git rebase --abort не удался: {_git_failure(abort)}"
    if not _reset_to(wt_path, before):
        note += f"; ветка не возвращена к голове до сжатия {before}"
    detail = (f"конфликт перебазирования ветки {t['branch']} на {base}: "
              f"{note}")
    review_checkpoint.return_to_work(conn, task_id, "escalated", "fsm", expected_state=state,
                                     detail=detail)
    if state in PULL_CONFLICT_MARKED_STATES:
        store.journal(conn, task_id, "fsm", PULL_CONFLICT_ROLE_STEP_MARKER, detail)
    return Conflict(files, detail)


def prepare_branch(conn, task_id: str, t, state: str, *, entry: dict,
                   base: str | None, rebase: bool, repo_path=None):
    """Сжатие коммитов задачи от точки ответвления от `base` (голова main
    на origin) в один коммит пульта по `commit_template` и, при `rebase`,
    перебазирование его на `base` (требования 8-11).

    Исход: `Prepared` — ветка готова к отправке; `Refused` — переход
    отклонён, ветка не тронута (незакоммиченная правка, сбой git);
    `Conflict` — неразрешимый конфликт перебазирования, задача
    эскалирована, ветка возвращена к голове до сжатия."""
    branch = t["branch"]
    project = t["target"] or config.DEFAULT_TARGET
    wt_path, error = workspace.ensure(task_id, branch)
    if error is not None:
        return _prepare_refused(conn, task_id, PREPARE_FAILED_ACTION,
                                f"worktree задачи не готов: {error}")
    dirty = _uncommitted_paths(wt_path, task_id)
    if dirty is None:
        return _prepare_refused(conn, task_id, PREPARE_FAILED_ACTION,
                                "git status рабочей копии не ответил")
    if dirty:
        return _prepare_refused(
            conn, task_id, PREPARE_DIRTY_ACTION,
            f"в рабочей копии незакоммиченная правка ({', '.join(dirty[:10])})"
            f" — после рубежей перехода пульт её не коммитит; закоммить или "
            f"убери правку и повтори advance")
    before = gitcmd.head_sha(wt_path)
    fork = ""
    if base:
        res = gitcmd.in_repo(wt_path, "merge-base", "HEAD", base)
        if res is not None and res.returncode == 0:
            fork = res.stdout.strip()
    if not fork:
        fork = gitcmd.diff_base(branch, repo=repo_path) or ""
    if not before or not fork:
        return _prepare_refused(conn, task_id, PREPARE_FAILED_ACTION,
                                f"точка ответвления ветки {branch} не "
                                f"определена — git не ответил")
    if fork == before:
        return Prepared(before, False)
    reset = gitcmd.in_repo(wt_path, "reset", "-q", "--soft", fork)
    if reset is None or reset.returncode != 0:
        _reset_to(wt_path, before, "--soft")
        return _prepare_refused(conn, task_id, PREPARE_FAILED_ACTION,
                                f"git reset --soft {fork}: {_git_failure(reset)}")
    staged = gitcmd.in_repo(wt_path, "diff", "--cached", "--quiet")
    if staged is not None and staged.returncode == 0:
        # Коммиты задачи в сумме не меняют дерево — сжимать нечего.
        _reset_to(wt_path, before, "--soft")
        return Prepared(before, False)
    message = gitcmd.pult_message(commit_title(conn, task_id, t, entry), project)
    commit = gitcmd.in_repo(wt_path, *gitcmd.pult_identity_args(project),
                            "commit", "-q", "-m", message)
    if commit is None or commit.returncode != 0:
        _reset_to(wt_path, before, "--soft")
        return _prepare_refused(conn, task_id, PREPARE_FAILED_ACTION,
                                f"сжатый коммит не записан: "
                                f"{_git_failure(commit)}")
    gitcmd.journal_pult_commit(conn, task_id, project,
                               gitcmd.head_sha(wt_path), "сжатие")
    if rebase and base and not gitcmd.is_ancestor(base, "HEAD", repo=wt_path):
        conflict = _rebase(conn, task_id, t, state, wt_path, base, before,
                           project)
        if conflict is not None:
            return conflict
        gitcmd.journal_pult_commit(conn, task_id, project,
                                   gitcmd.head_sha(wt_path), "перебазирование")
    return Prepared(before, True)


def restore_branch(conn, task_id: str, t, prepared: Prepared) -> None:
    """Локальная ветка задачи — обратно к голове до сжатия (требование
    16): после отказа или эскалации отправки переписанная ветка не
    остаётся."""
    if not prepared.rewritten:
        return
    wt_path, error = workspace.ensure(task_id, t["branch"])
    ok = error is None and _reset_to(wt_path, prepared.before)
    store.journal(conn, task_id, "orchestrator", BRANCH_RESTORED_ACTION,
                  f"{t['branch']} -> {prepared.before}" if ok else
                  f"{t['branch']}: возврат к {prepared.before} не удался "
                  f"({error or 'git reset --hard отказал'})")
