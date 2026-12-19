"""Команда `amend-tests`: штатная правка зафиксированной планки приёмки
(ADR-0012, tasks/01M1HNNHDMP2C1AJTH5QF1BTN2/SPEC.md).

Заменяет ручную цепочку «правка -> обновление tests_locked_sha прямой
записью в БД -> запись в журнал руками» (три случая 02.09, один — с
войной правок, один — с необнаруженной опечаткой 03.09) одной
атомарной, журналируемой командой с обязательным прогоном перед
фиксацией.

Оператор правит `tasks/<id>/acceptance_tests/` прямо в worktree задачи
(`workspace.path`) ДО вызова этой команды — сама команда только
фиксирует уже внесённую правку. Существо правки (неослабление покрытия)
не оценивает — зона ревьювера по чек-листу (ADR-0012 п.4); агентов не
запускает (SPEC требование 5).

ANSWER-3 (переработка после A7, вопрос 2): с A7 планка `tasks/<id>/`
живёт ТОЛЬКО в артефактной ветке пульта (`artifact_branch.branch_name`),
никогда в кодовой ветке задачи (`orchestrator/artifact_source.py`,
`fsm_advance.py::in_dev` — `lock_ref = branch`, всегда артефактная).
До этой правки команда коммитила правку в worktree КОДОВОЙ ветки и
сдвигала `tests_locked_sha` на её HEAD — асимметрия с гейтом `in_dev ->
review`, который сверяет лок с АРТЕФАКТНОЙ веткой: любой успешный
`amend-tests` немедленно ломал бы собственный переход (PLAN.md,
раздел «Эскалация», вопрос 2). Теперь команда читает правку Оператора
с диска worktree (как и раньше — это единственная поверхность, на
которой Оператор реально работает), но коммитит её ПЛОТНИЦКИ прямо на
артефактную ветку (`artifact_branch.commit_files`, тот же приём, что
`checkpoint._commit_external_step_artifacts`) и сдвигает `tests_locked_sha`
на HEAD именно этой ветки — ту же, с которой сверяет лок гейт.
"""
import ast
import io
import sys
import tokenize
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from scripts import guard

from . import (acceptance, alerts, artifact_branch, checkpoint, fixation,
               gitcmd, github_adapter, lease, project_profile, repo_context,
               store, workspace, yamlmini)
from .advance_gates import acceptance as acceptance_gates
from .advance_gates import module_code

AMEND_ACTION = "правка планки"
DEVALUATION_ALERT_SOURCE = "amend_tests.window_threshold"
# Окно и порог — ADR-0012 п.3, ANSWER-1 вопрос 1 (вариант B): последние
# WINDOW_SIZE задач пульта, дошедших до фиксации лока, program-wide;
# больше WINDOW_THRESHOLD правок в этом окне поднимает алерт.
WINDOW_SIZE = 5
WINDOW_THRESHOLD = 1


def _comment_markers(source: str) -> list[tuple[int, tuple[str, str]]]:
    """Все настоящие пометки, включая повторы: словарь скрыл бы конфликт."""
    result = []
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type != tokenize.COMMENT or token.start[1] != 0:
            continue
        match = guard.AC_MARKER.match(token.string)
        if match:
            number, kind, reason = match.groups()
            result.append((int(number), (kind, (reason or "").strip())))
    return result


def _manual_sources(snapshot: dict) -> list[tuple[str, str]]:
    sources = (sorted((path, text) for path, text in snapshot["files"].items()
                      if path.endswith(".py"))
               + [(f"extra_sources[{i}]", text)
                  for i, text in enumerate(snapshot["extra_sources"])])
    # Приёмка читает git-тексты с universal newlines. Сырые байты снимка
    # остаются для фиксации; допуск проверяется в представлении приёмки.
    return [(path, text.replace("\r\n", "\n").replace("\r", "\n"))
            for path, text in sources]


def _definition_coverage(sources: list[str]) -> set[int]:
    """Определения тестов: упоминания в тексте не доказывают сохранение.

    Фрагмент метода общего файла сохраняет отступ: для разбора ему
    возвращается оболочка класса, без изменения строк внутри литералов.
    """
    tested = set()
    for source in sources:
        methods = guard.qualified_test_methods(source)
        if not methods:
            methods = guard.qualified_test_methods("class _ManualSource:\n" + source)
        for node in methods.values():
            tested.update(int(n) for n in guard.TEST_AC.findall(f"def {node.name}("))
    return tested


def preserved_manual_markers(locked, candidate, reference, default_python):
    """Допуск прежних manual из markers.py без изменения правил приёмки.

    Снимки содержат относительные files и упорядоченные extra_sources.
    tokenize доказывает подлинность; штатный текстовый разбор независимо
    проверяет, что предлагаемое дерево всё ещё требует ручной отметки.
    """
    if not default_python:
        return {}, []
    snapshots = {"locked": locked, "candidate": candidate, "reference": reference}
    roots = {}
    comments = {}
    errors = []
    for side, snapshot in snapshots.items():
        roots[side] = []
        comments[side] = []
        if snapshot is None:
            continue
        for path, source in _manual_sources(snapshot):
            try:
                records = _comment_markers(source)
            except (tokenize.TokenError, SyntaxError) as exc:
                errors.append(f"{side}/{path}: не разобраны ручные пометки: {exc}")
                continue
            comments[side].extend((n, value, path) for n, value in records)
            if path == "markers.py":
                roots[side] = records
    numbers = {n for records in roots.values() for n, (kind, reason) in records
               if kind == "manual" and reason}
    if not numbers:
        return {}, []
    if errors:
        return {}, errors
    tested = {}
    for side, snapshot in snapshots.items():
        sources = ([] if snapshot is None else
                   [text for path, text in snapshot["files"].items()
                    if path.endswith(".py") and Path(path).name.startswith("test_")]
                   + snapshot["extra_sources"])
        tested[side] = _definition_coverage(sources)
    manual = {}
    for number in sorted(numbers):
        problems = []
        previous = {value for n, value in roots["locked"] if n == number}
        if len(previous) != 1 or not any(
                kind == "manual" and reason for kind, reason in previous):
            problems.append(f"AC-{number}: markers.py — прежнее ручное основание "
                            "не подтверждено локом")
        for side, snapshot in snapshots.items():
            values = {value for n, value, _ in comments[side] if n == number}
            if len(values) > 1:
                paths = sorted({path for n, _, path in comments[side] if n == number})
                problems.append(f"AC-{number}: конфликт пометок {side}: {', '.join(paths)}")
            present = {value for n, value in roots[side] if n == number}
            if snapshot is None or present != previous:
                problems.append(f"AC-{number}: {side}/markers.py — ручное основание "
                                "изменено, удалено или не прочитано")
        if number in tested["locked"] and number not in tested["candidate"]:
            problems.append(f"AC-{number}: markers.py — утрата прежнего тестового покрытия")
        if candidate is not None:
            effective = {}
            origins = {}
            for path, source in _manual_sources(candidate):
                _, markers = guard.scan_ac_content([source])
                effective.update(markers)
                origins.update({n: path for n in markers})
            if effective.get(number, (None, ""))[0] != "manual":
                problems.append(f"AC-{number}: {origins.get(number, 'markers.py')} — "
                                "утрата обязательной ручной проверки")
        if problems:
            errors.extend(problems)
        else:
            manual[number] = next(iter(previous))
    return manual, errors


def cmd_amend_tests(task_id: str, reason: str | None,
                    session_id: str | None = None,
                    from_branch: bool = False,
                    accept_module_code: bool = False) -> None:
    """Берёт lease задачи перед работой — тем же приёмом, что и остальные
    мутирующие команды задачи (`answer.cmd_answer`/`fsm.cmd_approve`).

    Префикс -> полный id резолвится ЗДЕСЬ, до lease (тот же порядок,
    что у `answer.cmd_answer`/`workspace.cmd_workspace`).

    `from_branch` (SPEC 01M287TPG0HAVXS8CHBCY679WN, требование 3) —
    источник правки не worktree, а расхождение содержимого
    `acceptance_tests/` между `tests_locked_sha` и головой артефактной
    ветки; `False` (дефолт) — прежнее поведение без изменений (AC-9).

    `accept_module_code` (SPEC 01M8RVD3ATST7NS041NSE3WMXF, требование 3) —
    принять правку кода вне тестовых функций общего файла задачи,
    закоммиченную на кодовой ветке; без флага такая правка — отказ до
    записей."""
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    if from_branch:
        lease.run_locked(
            conn, task_id, session_id,
            lambda sid: _cmd_amend_tests_from_branch(
                conn, task_id, reason, accept_module_code=accept_module_code))
        return
    lease.run_locked(conn, task_id, session_id,
                     lambda sid: _cmd_amend_tests(
                         conn, task_id, reason,
                         accept_module_code=accept_module_code))


def _worktree_changed_paths(wt_path: Path) -> list[str] | None:
    """Пути worktree с незакоммиченными изменениями (staged и unstaged,
    включая untracked), относительно корня репозитория worktree; `None`
    — git не ответил.

    `git status --porcelain`: каждая строка — `XY путь` либо, для
    переименований, `XY старый -> новый` (интересна только новая
    сторона — старого пути на диске уже нет).

    Источник AC-3 («изменения за пределами acceptance_tests/») — целиком
    worktree, не только `tasks/<id>/`: правка планки не имеет права
    тихо игнорировать любой сторонний незакоммиченный дифф worktree,
    не только соседние файлы задачи (PLAN.md и т.п.).

    `--untracked-files=all` — с A7 `tasks/<id>/` целиком НЕ отслеживается
    кодовой веткой (планка живёт только в артефактной ветке): без этого
    флага git схлопывает полностью untracked каталог в одну строку
    `?? tasks/`, и ни один путь под ним не сопоставится с префиксом
    `acceptance_tests/` — правка ошибочно читалась бы как «за пределами»
    целиком, даже валидная (найдено на AC-1: `outside` содержал буквально
    `tasks/`, не пофайловый путь)."""
    res = gitcmd.in_repo(wt_path, "status", "--porcelain",
                         "--untracked-files=all")
    if res is None or res.returncode != 0:
        return None
    paths = []
    for line in res.stdout.splitlines():
        if not line.strip():
            continue
        rest = line[3:]
        if " -> " in rest:
            rest = rest.split(" -> ", 1)[1]
        paths.append(rest)
    return paths


def _materialize_tests_if_missing(task_id: str, tdir: Path) -> None:
    """Если `acceptance_tests/` ещё нет на диске worktree — заполняет её
    ТЕКУЩИМ содержимым артефактной ветки (ANSWER-3, вопрос 2: «если
    каталога нет — материализует его из артефактной ветки перед
    правкой»), прежде чем Оператор/эта же команда решают, есть ли
    реальная правка (AC-2). Каталог уже есть (Оператор уже положил
    правку) — не трогается вовсе, материализация поверх стёрла бы её."""
    tests_dir = tdir / "acceptance_tests"
    if tests_dir.is_dir():
        return
    snapshot = _artifact_tests_snapshot(task_id, f"tasks/{task_id}/acceptance_tests")
    for rel, data in snapshot.items():
        dest = tdir / rel[len(f"tasks/{task_id}/"):]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)


def _materialize_spec_if_missing(task_id: str, tdir: Path) -> Path | None:
    """SPEC.md ещё нет на диске worktree (обычный случай post-A7:
    `tasks/<id>/` живёт только в артефактной ветке) — подкладывает его
    ТЕКУЩИМ содержимым артефактной ветки, только чтобы `guard.
    acceptance_traceability_errors(tdir)` (требует SPEC.md на диске)
    вообще имел что прочитать (SPEC требование 1, AC-1). Возвращает путь
    к файлу, если он создан ИМЕННО этим вызовом — вызывающий код обязан
    убрать его после проверки: оставшись на диске, он торчал бы ВНЕ
    `acceptance_tests/` и следующий вызов `_worktree_changed_paths`
    ошибочно читал бы его как правку «за пределами» (AC-3 задачи
    01M1HNNHDMP2C1AJTH5QF1BTN2), ломая amend-tests для этого worktree
    навсегда. `None` — файл уже был на диске (трогать не надо), либо его
    нет и на артефактной ветке."""
    spec_path = tdir / "SPEC.md"
    if spec_path.is_file():
        return None
    text = artifact_branch.read_tree(task_id).get(f"tasks/{task_id}/SPEC.md")
    if text is None:
        return None
    spec_path.parent.mkdir(parents=True, exist_ok=True)
    spec_path.write_text(text, encoding="utf-8")
    return spec_path


def _refuse_traceability(conn, task_id: str, errors: list[str]) -> None:
    """Отказ по нарушенной трассируемости AC — общий для worktree- (AC-1)
    и `--from-branch`-пути (AC-3): один и тот же текст `sys.exit`, и
    журнальная запись актором `operator`, называющая сломанный критерий
    (AC-2). `AMEND_ACTION` («правка планки») здесь намеренно не
    переиспользуется — иначе отказ засчитывался бы `_amend_events_in_window`
    как состоявшуюся правку планки, хотя лок не сдвинулся."""
    reason = "; ".join(errors)
    store.journal(conn, task_id, "operator", "amend-tests отклонён",
                 f"трассируемость AC нарушена: {reason}")
    sys.exit(f"[{task_id}] amend-tests: отказ — трассируемость AC нарушена: "
             f"{reason}")


def _test_files(snapshot: dict[str, str]) -> list[tuple[str, str]]:
    return sorted((rel, text) for rel, text in snapshot.items()
                  if Path(rel).name.startswith("test_"))


def _group_line_errors(t, rel_tests_dir: str,
                       files: list[tuple[str, str]]) -> list[str]:
    """Ошибки строки группы правки (SPEC 01M3N0BWYQ9KHVN41Z4G72706R,
    требования 1-2, 7): любой проект с профилем тестов (SPEC
    01M45FJVGQT1K0P8HDEXZX6HS7, требование 5; без профиля проверка не
    выполняется — запись о пропуске пишет `_profile_or_exit`, отказ по
    контексту и профилю артели — тоже он) и только планка, зафиксированная
    после появления правила — её `test_*.py` на `tests_locked_sha` несут
    строку группы (`guard.plank_has_group_lines`; планка, зафиксированная
    раньше, строк группы не несёт и не проверяется). Лок не читается —
    сверять не с чем, правку не проверяем: тот же исход, что у планки до
    правила."""
    decision = project_profile.for_row(t)
    if decision.refusal:
        return [decision.refusal]
    if decision.profile is None:
        return []
    # Задача — из `tasks/<id>/acceptance_tests`: её клон хранит лок.
    task_id = Path(rel_tests_dir).parts[1]
    locked = _branch_tests_snapshot(t["tests_locked_sha"], rel_tests_dir,
                                    task_id)
    if locked is None or not guard.plank_has_group_lines(_test_files(locked)):
        return []
    return guard.group_line_errors_from_files(files)


def _plank_label(rel: str, task_id: str) -> str:
    """Метка файла планки в форме `guard.acceptance_test_files`
    (`acceptance_tests/…`): снимок ссылки документов ключует файлы путём
    от корня (`tasks/<id>/acceptance_tests/…`)."""
    prefix = f"tasks/{task_id}/"
    return rel[len(prefix):] if rel.startswith(prefix) else rel


def _plank_lint_base(task_id: str,
                     locked: dict[str, str] | None) -> dict[str, str]:
    """База линта файлов планки — снимок на `tests_locked_sha` с метками
    проверяемых файлов (SPEC 01M5MVSP9YW0DYA4YQ1KSG0AHF, требование 4):
    иначе база не находится и гашение не срабатывает."""
    return {_plank_label(rel, task_id): text
            for rel, text in (locked or {}).items()}


def _locked_plank_lint_base(t, task_id: str) -> dict[str, str]:
    """`_plank_lint_base` по снимку `tests_locked_sha` (путь рабочей
    копии); git не ответил — базы нет, проверяются все методы."""
    return _plank_lint_base(task_id, _branch_tests_snapshot(
        t["tests_locked_sha"], f"tasks/{task_id}/acceptance_tests", task_id))


def _plank_lint_errors(task_id: str, files: list[tuple[str, str]],
                       lint_base: dict[str, str]) -> list[str]:
    """Линт детерминизма файлов планки артели (SPEC
    01M5MVSP9YW0DYA4YQ1KSG0AHF, требование 4) — помимо
    `long_lived_errors_from_files` и независимо от раннего выхода
    `_group_line_errors`. Метод, неизменный против лока, не проверяется."""
    if not repo_context.is_artel(workspace.task_target(task_id)):
        return []
    return guard.lint_errors_from_files(
        [(_plank_label(rel, task_id), text) for rel, text in files],
        lint_base=lint_base)


def _task_profile(task_id: str):
    """Профиль тестов проекта задачи для узлов долгоживущих файлов, когда
    вызывающий его не передал: они работают только при непустом перечне
    лока, а перечень бывает только у проекта с профилем."""
    return project_profile.for_task_target(workspace.task_target(task_id),
                                           task_id).profile


def _profile_or_exit(conn, task_id: str):
    """Профиль тестов проекта задачи (`project_profile.Profile`) либо
    `None` — профиля нет, и проверка строк группы правки не выполняется:
    запись о пропуске в журнал (SPEC 01M45FJVGQT1K0P8HDEXZX6HS7,
    требование 3). Контекст проекта не разрешён или у артели профиль не
    задан или не прочитан — отказ команды до любой записи (требования
    4-5). Первым шагом команды: без контекста не читается и ссылка
    документов, а отказ обязан назвать контекст."""
    decision = project_profile.for_task(conn, task_id)
    if decision.refusal:
        store.journal(conn, task_id, "operator", "amend-tests отклонён",
                      decision.refusal)
        sys.exit(f"[{task_id}] amend-tests: отказ — {decision.refusal}")
    if decision.profile is None:
        project_profile.journal_skip(conn, task_id,
                                     project_profile.CHECK_GROUPS, decision)
    return decision.profile


def _plank_rule_or_exit(conn, task_id: str):
    """Правило планки проекта задачи; отказ построения (SPEC
    01M59KMPG2ZMK10V556VZVQD65, требование 2) — отказ команды до любой
    записи, тем же путём, что отказ профиля."""
    rule = project_profile.plank_rule(store.task_target(conn, task_id))
    if rule.refusal:
        store.journal(conn, task_id, "operator", "amend-tests отклонён",
                      rule.refusal)
        sys.exit(f"[{task_id}] amend-tests: отказ — {rule.refusal}")
    return rule


# Файлы с меткой `AC-<n>: ` (SPEC 01M5GXZK2WTZ89AXQ7QY2RJD9R, требование 6):
# при правиле планки не по умолчанию оба пути команды проверяют планку и
# долгоживущие файлы тем же составом, что выход из `tests_writing`
# (`tests_writing._tests_writing_test_groups_gate`,
# `_tests_writing_long_lived_gate`). При правиле по умолчанию путь прежний.
def _by_rule(rule) -> bool:
    return rule is not None and not rule.is_default


def _rule_plank_errors(task_id: str, files: list[tuple[str, str]], rule,
                       profile) -> list[str]:
    """Строки группы, долгоживущий файл в планке, признаки и запреты файлов
    планки `files` одной суммой — группа «строка группы:»."""
    target = workspace.task_target(task_id)
    return (guard.group_line_errors_from_files(files, rule)
            + guard.long_lived_plank_errors(
                files, task_id, profile.long_lived_dir,
                profile.long_lived_name, rule=rule,
                example=profile.long_lived_hint(task_id))
            + guard.long_lived_errors_from_files(
                files, task_id, network_addresses=repo_context.is_artel(target),
                project_imports=project_profile.long_lived_imports(target,
                                                                   profile),
                rule=rule)
            + guard.plank_ban_errors(files, rule))


# `lint_base` на этом пути (правило планки `amend-tests`) сейчас ни на что не
# влияет: линт детерминизма и стиль pytest guard здесь не исполняет — у
# артели правило планки по умолчанию, путь берётся только у внешнего проекта.
# Параметр оставлен для будущего правила.
def _labelled_long_lived_errors(task_id: str, files: dict[str, str],
                                deleted: dict[str, str | None],
                                plank_files: list[tuple[str, str]], rule,
                                profile, *,
                                lint_base: dict[str, str] | None = None
                                ) -> list[str]:
    """Долгоживущие файлы с меткой итогового состояния (`rule` —
    `project_profile.long_lived_rule`): строка группы каждого файла,
    признаки и запреты, затем удаление — одной суммой, группа
    «долгоживущие файлы tests/:». Удаление сверяется по именам тестов
    `guard.plank_test_names`: имя удалённого файла обязано остаться в файле
    с меткой планки либо в оставшемся долгоживущем файле."""
    target = workspace.task_target(task_id)
    items = sorted(files.items())
    errors: list[str] = []
    for rel, text in items:
        errors += guard.long_lived_group_errors([(rel, text)],
                                                profile.long_lived_dir, rule)
    errors += guard.long_lived_errors_from_files(
        items, task_id, network_addresses=repo_context.is_artel(target),
        project_imports=project_profile.long_lived_imports(target, profile),
        rule=rule, lint_base=lint_base)
    errors += guard.plank_ban_errors(items, rule)
    kept_names: set[str] = set()
    kept_methods: set[str] = set()
    for label, text in [*plank_files, *items]:
        if rule.is_labelled(Path(label).name):
            kept_names |= set(guard.plank_test_names(text))
        else:
            kept_methods |= _method_names(text)
    for rel, text in sorted(deleted.items()):
        if text is None:
            errors.append(f"{rel}: удаляемый файл перечня не прочитан — "
                          f"сверить его методы с итоговой планкой нечем")
            continue
        if rule.is_labelled(Path(rel).name):
            lost = sorted(set(guard.plank_test_names(text)) - kept_names)
        else:
            lost = sorted(_method_names(text) - kept_methods)
        if lost:
            errors.append(
                f"{rel}: удаление снимает методы {', '.join(lost)} — их нет "
                f"ни в acceptance_tests/, ни в долгоживущих файлах задачи; "
                f"снятие теста — по мандату Оператора на ослабление, не "
                f"правкой планки (ADR-0020, пункт 8)")
    return errors


def _trace_sources(files: dict[str, str], rule) -> list:
    """Долгоживущие файлы для трассируемости: при правиле не по умолчанию —
    парами (путь, текст), `it('AC-<n>: …')` файла с меткой разбирается по
    правилу, как на выходе из `tests_writing`; иначе — текстами, прежний
    разбор Python."""
    if _by_rule(rule):
        return sorted(files.items())
    return list(files.values())


def _snapshot_plank_files(snapshot: dict[str, str], rel_tests_dir: str,
                          rule) -> list[tuple[str, str]]:
    """Файлы планки снимка ветки документов для проверок тем же составом,
    что `guard.acceptance_test_files(tdir, rule)`: все `test_*.py` на любой
    глубине (`_test_files`) и файлы с меткой первого уровня
    (`guard.is_labelled_plank_test`); метка — путь в снимке."""
    files = _test_files(snapshot)
    seen = {label for label, _text in files}
    prefix = f"{rel_tests_dir}/"
    files += sorted((rel, text) for rel, text in snapshot.items()
                    if rel.startswith(prefix) and rel not in seen
                    and guard.is_labelled_plank_test(rule, rel[len(prefix):]))
    return files


def _rule_test_files(tdir: Path, rule) -> list[tuple[str, str]]:
    """(путь относительно `tdir`, текст) тестовых файлов планки по правилу
    не по умолчанию — перечень маркера красноты (требование 7); метка — как
    у `guard.acceptance_test_files`."""
    tests_dir = tdir / "acceptance_tests"
    if not tests_dir.is_dir():
        return []
    files = []
    for f in sorted(tests_dir.iterdir()):
        if not f.is_file() or not rule.is_test(f.name):
            continue
        try:
            files.append((str(f.relative_to(tdir)), f.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError):
            continue
    return files


def _refuse_group_lines(conn, task_id: str, errors: list[str]) -> None:
    """Отказ по строке группы — тем же приёмом, что `_refuse_traceability`
    (журнал актором `operator`, не `AMEND_ACTION`)."""
    reason = "; ".join(errors)
    store.journal(conn, task_id, "operator", "amend-tests отклонён",
                 f"строка группы: {reason}")
    sys.exit(f"[{task_id}] amend-tests: отказ — строка группы: {reason}")


def _tests_snapshot(wt_path: Path, rel_tests_dir: str) -> dict[str, bytes] | None:
    """{путь относительно корня worktree: байты} НЕ игнорируемых git
    файлов под `rel_tests_dir` — источник и сверки «есть ли правка»
    (AC-2), и самого коммита в артефактную ветку: `.gitignore`-исключённые
    файлы (`__pycache__`, `*.pyc` — сгенерированные обязательным прогоном
    AC-10 — ANSWER-3) в это множество не попадают, тем же критерием, что
    обычный `git add`. `None` — git не ответил.

    `--cached --others --exclude-standard` (REVIEW.md iteration 2/3,
    R2-F1) — БЕЗ `--cached` `ls-files` возвращает только untracked-файлы:
    для задач, чей `tasks/<id>/acceptance_tests/` уже трекнут кодовой
    веткой (в т.ч. для этой самой задачи — заведена до A7, 14 файлов
    трекнуты, `git ls-files tasks/<id>/acceptance_tests/` не пуст),
    правка уже отслеживаемого файла невидима снимку: `disk` возвращал
    бы `{}` для НЕИЗМЕНЁННОГО untracked-множества, сверка AC-2 никогда
    не находила бы разницу с непустым `baseline`, а фиксация ушла бы с
    пустым `files` (побайтно тот же коммит, но новый sha) — лок
    сдвигался бы без реального содержимого правки. `--cached` добавляет
    уже трекнутые пути (сколь угодно изменённые/неизменённые) к тому же
    выводу; `--exclude-standard` по-прежнему фильтрует ТОЛЬКО untracked-
    часть (`.gitignore`-политика git не применяется к уже трекнутым
    путям — тот же принцип, что у обычного `git add .`).

    Байты, не текст (тот же довод, что `checkpoint._commit_external_
    step_artifacts`, REVIEW.md T094 итерация 2, замечание 1) — точная
    копия того, что реально лежит на диске, без риска потерять
    не-UTF8 содержимое."""
    res = gitcmd.in_repo(wt_path, "ls-files", "--cached", "--others",
                         "--exclude-standard", "--", rel_tests_dir)
    if res is None or res.returncode != 0:
        return None
    files = {}
    for rel in res.stdout.splitlines():
        rel = rel.strip()
        if not rel or _is_plank_helper(rel, rel_tests_dir):
            continue
        try:
            files[rel] = (wt_path / rel).read_bytes()
        except OSError:
            continue
    return files


def _artifact_tests_snapshot(task_id: str, rel_tests_dir: str) -> dict[str, bytes]:
    """Исходные байты для выкладки и сверки правки: текстовое чтение
    нормализует CRLF/CR и не годится ни для записи, ни для сравнения.
    Весь снимок читается до выкладки, по одной зафиксированной голове."""
    head = artifact_branch.ref_head(task_id)
    paths = artifact_branch.ls_tree(task_id, head, rel_tests_dir) if head else None
    if paths is None:
        sys.exit(f"[{task_id}] amend-tests: отказ — не прочитан снимок "
                 f"{rel_tests_dir}/ ссылки документов")
    repo = artifact_branch.task_repo(task_id)
    prefix = f"{rel_tests_dir}/"
    files = {}
    for rel in paths:
        if not rel.startswith(prefix) or _is_plank_helper(rel, rel_tests_dir):
            continue
        data = acceptance_gates.blob_bytes(head, rel, repo=repo)
        if data is None:
            sys.exit(f"[{task_id}] amend-tests: отказ — не прочитаны байты {rel} "
                     "из ссылки документов")
        files[rel] = data
    return files


def _is_plank_helper(rel: str, rel_tests_dir: str) -> bool:
    """Помощник пульта, выложенный рядом с планкой (гейтом или этой
    командой), — не правка планки: в сверку со ссылкой документов и в
    коммит правки он не входит (SPEC 01M4JD36367E5CG3GXDV429XTE,
    требование 2), иначе гейт `tests_writing` отказал бы на
    зарезервированном имени."""
    return rel == f"{rel_tests_dir}/{acceptance.PLANK_HELPER_NAME}"


def _removed_paths(disk: dict[str, bytes], baseline: dict[str, bytes],
                   manifest_rel: str) -> list[str]:
    """Пути `acceptance_tests/` артефактной ветки, которых нет на диске
    worktree, — удаление Оператора, переносимое коммитом правки (SPEC
    01M3XWR7140Q8C1XAFPZ9E854M, требование 1). Без этого коммит только
    дописывал файлы, и удалённый README оставался в ветке (случай
    101965d0). Перечень долгоживущих файлов не удаляется никогда: его
    пишет только команда (требование 2)."""
    return sorted(p for p in baseline if p not in disk and p != manifest_rel)


def _removed_note(task_id: str, removed: list[str]) -> str:
    """Хвост детали журнала «правка планки» с удалёнными путями
    относительно `tasks/<id>/` (требование 5); пусто — удалений нет."""
    if not removed:
        return ""
    prefix = f"tasks/{task_id}/"
    return "\nудалены: " + ", ".join(p[len(prefix):] if p.startswith(prefix)
                                      else p for p in removed)


def _commit_plank(task_id: str, files: dict, message: str,
                  removed: list[str]) -> tuple[str, str]:
    """Коммит правки планки в ссылку документов с удалениями `removed`:
    (sha, "") — коммит есть и меняет дерево; ("", "") — git не записал
    коммит; ("", причина) — дерево коммита равно дереву головы или не
    сверено с ним (SPEC 01M3XWR7140Q8C1XAFPZ9E854M, требование 3,
    fail-closed): такой коммит лок не принимает, и ссылка его не
    получает — сверка идёт до записи (`artifact_branch.commit_change`):
    коммит ссылки сразу уезжает в origin (ADR-0021 п.3), откатить его
    назад, как прежде откатывали ветку, уже нельзя."""
    sha, outcome = artifact_branch.commit_change(task_id, files, message,
                                                 remove=removed)
    if sha:
        return sha, ""
    if outcome == artifact_branch.TREE_UNKNOWN:
        return "", ("дерево коммита правки не сверено с деревом головы "
                    "ссылки документов — git не ответил")
    if outcome == artifact_branch.UNCHANGED:
        return "", ("коммит правки не меняет ни одного файла ссылки "
                    "документов (дерево равно дереву головы); "
                    "tests_locked_sha не сдвинут")
    return "", ""


def _run_summary(tail: str) -> str:
    """Итоговая строка прогона pytest (`N passed in Xs`/`M failed, N
    passed in Xs`) из хвоста вывода `acceptance.run` — для журнала
    (AC-11), не только «прошло/не прошло» одним словом. Регулярка не
    найдена (вывод truncated иначе, чем ожидается) — весь хвост как есть,
    без потери диагностики.

    Сама регулярка живёт в `orchestrator/acceptance.py` — там же, где
    остальной разбор вывода pytest (SPEC 01M3FQ3JVC3DGGM33XCX8TC7ME,
    требование 1): один узел на весь пульт. Журналу правки планки нужна
    ТОЛЬКО итоговая строка (AC-11 задачи 01M1HNNHDMP2C1AJTH5QF1BTN2), не
    выжимка с именами упавших тестов, поэтому здесь зовётся
    `run_summary_line`, а не `run_digest`."""
    return acceptance.run_summary_line(tail) or tail.strip()


def _locked_window_task_ids(conn, limit: int = WINDOW_SIZE) -> list[str]:
    """id последних `limit` задач пульта, дошедших до фиксации лока
    (`tests_locked_sha` не пуст), program-wide, по порядку заведения
    (ANSWER-1, вопрос 1, вариант B).

    `created_at`, не строковое сравнение `id` — прокси «порядка
    заведения» (PLAN, «Подход»): легаси `Tnnn` и текущие ULID-id в
    одной программе не сопоставимы лексикографически с реальной
    хронологией, тот же столбец, которым уже пользуется
    `store.latest_fixed_sha` для похожей задачи «последняя по времени».
    """
    locked = [t for t in store.all_tasks(conn) if t["tests_locked_sha"]]
    locked.sort(key=lambda t: (t["created_at"] or "", t["id"]))
    return [t["id"] for t in locked[-limit:]]


def _amend_events_in_window(conn, window_ids: list[str]) -> int:
    """Число событий «правка планки» журнала, чей `task_id` — в окне."""
    count = 0
    for task_id in window_ids:
        count += sum(1 for s in store.task_steps(conn, task_id)
                    if AMEND_ACTION in s["action"])
    return count


def _refuse(conn, task_id: str, what: str, errors: list[str]) -> None:
    """Отказ проверки до записи — приёмом `_refuse_traceability` (журнал
    актором `operator`, не `AMEND_ACTION`)."""
    reason = "; ".join(errors)
    store.journal(conn, task_id, "operator", "amend-tests отклонён",
                  f"{what}: {reason}")
    sys.exit(f"[{task_id}] amend-tests: отказ — {what}: {reason}")


def _lock_manifest(conn, task_id: str, t) -> tuple[dict[str, str] | None, str]:
    """Перечень долгоживущих файлов из дерева лока — тем же узлом, что
    сверка сумм на переходах. Пустой словарь — задача без долгоживущих
    файлов: `amend-tests` ведёт себя как до ADR-0020, задача 3 (SPEC
    01M3NSZ4YWZW9SD5Y6H62ATGRV, требование 7)."""
    return acceptance_gates.long_lived_manifest(
        task_id, t, store.task_target(conn, task_id))


def _lock_functions(conn, task_id: str, t) -> dict[str, str] | None:
    """Перечень функций лока функцией «чей это тест» (SPEC
    01M8Q3Y2VWRMR3QRSP3RKVEBE4, требования 4, 6); `None` — перечня функций
    нет, команда прежняя. Сбой чтения или испорченный перечень — отказ до
    записей: принять его за «перечня нет» значило бы снять перечень с
    задачи новым локом."""
    functions, reason = acceptance_gates.long_lived_functions_manifest(
        task_id, t, store.task_target(conn, task_id))
    if reason:
        _refuse(conn, task_id, "перечень функций лока", [reason])
    return functions


def _refuse_foreign_functions_file(conn, task_id: str, functions,
                                   files) -> None:
    """Файл с именем перечня функций в планке задачи артели без перечня
    функций в локе (лок до перечня функций) — отказ, а не занесение в лок:
    перечень функций пишут только выход из `tests_writing` и пересчёт этой
    команды (SPEC 01M8Q3Y2VWRMR3QRSP3RKVEBE4, требования 6-7). У внешнего
    проекта такой файл — обычный файл планки."""
    rel = acceptance_gates.long_lived_functions_manifest_rel(task_id)
    if functions is None and rel in files \
            and repo_context.is_artel(store.task_target(conn, task_id)):
        _refuse(conn, task_id, "файл перечня функций", [
            f"{rel} в планке, а в локе {store.get_task(conn, task_id)['tests_locked_sha']} "
            f"перечня функций нет — перечень пишет только пульт; убери файл"])


def _unparsable_worktree_files(wt_path: Path, paths) -> list[str]:
    """Причины по долгоживущим файлам рабочей копии, которые не разбираются
    для перечня функций, — по байтам диска: чтение текстом превратило бы
    одиночный `\\r` в перевод строки."""
    errors = []
    for rel in sorted(paths):
        try:
            data = (wt_path / rel).read_bytes()
        except OSError as exc:
            errors.append(f"{rel} не прочитан: {exc}")
            continue
        found, reason = guard.long_lived_function_digests(rel, data)
        if found is None:
            errors.append(reason)
    return errors


def _functions_note(old: dict[str, str], new: dict[str, str]) -> str:
    """Хвост детали «правка планки»: разница перечня функций нового лока
    против старого (SPEC 01M8Q3Y2VWRMR3QRSP3RKVEBE4, требование 6)."""
    groups = (("добавлены", sorted(set(new) - set(old))),
              ("изменены", sorted(i for i in set(old) & set(new)
                                  if old[i] != new[i])),
              ("удалены", sorted(set(old) - set(new))))
    parts = [f"{name}: {', '.join(idents)}" for name, idents in groups if idents]
    if not parts:
        return "\nфункции без изменений"
    return "\nфункции: " + "; ".join(parts)


class _SharedReview(NamedTuple):
    """Итог проверки общих файлов задачи (SPEC 01M8RVD3ATST7NS041NSE3WMXF,
    требования 1-6) — до первой записи команды.

    `old` — функции общих файлов прежнего перечня функций, `functions` —
    их место в новом (оставшиеся функции задачи и добавленные), `lines` —
    новый перечень кода вне функций, `old_lines` — перечень лока,
    `accepted` — принятые файлы с правкой кода вне тестовых функций,
    `added` — добавленные тестовые функции, `nodes` — узлы прогона
    `путь::функция` с текстом файла, `trace` — тексты функций задачи для
    трассируемости, `changed` — общие файлы с незакоммиченной правкой
    рабочей копии (коммитит форма из рабочей копии)."""
    old: dict
    functions: dict
    lines: dict
    old_lines: dict
    accepted: list
    added: list
    nodes: dict
    trace: list
    changed: list

    @property
    def diverged(self) -> bool:
        return self.functions != self.old or self.lines != self.old_lines


def _ident_path(ident: str) -> str:
    return ident.split(guard.TEST_NAME_SEP, 1)[0]


def _shared_paths(conn, task_id: str, functions: dict[str, str] | None,
                  manifest: dict[str, str] | None) -> list[str]:
    """Общие файлы задачи: пути функций перечня функций лока, которых нет в
    перечне файлов, — на обеих формах лока. Перечень файлов не прочитан —
    отказ: иначе любой файл перечня функций стал бы «общим» или ни один."""
    if not functions:
        return []
    if manifest is None:
        _refuse(conn, task_id, "общие файлы задачи",
                ["перечень долгоживущих файлов лока не прочитан"])
    return sorted({_ident_path(ident) for ident in functions} - set(manifest))


def _blob_if_present(rev: str, rel: str, repo: Path
                     ) -> tuple[bytes | None, str]:
    """(байты `rel` в дереве `rev` или None — пути там нет, "");
    (None, причина) — git не ответил или блоб не прочитан. Байтами, тем же
    каналом, что гейт Т6а-1: текстовое чтение переводит CRLF и меняет
    суммы."""
    present = gitcmd.ls_tree_files(rev, rel, repo=repo)
    if present is None:
        return None, f"git не ответил на дерево {rev}"
    if rel not in present:
        return None, ""
    data = acceptance_gates.blob_bytes(rev, rel, repo)
    if data is None:
        return None, f"{rel} не прочитан в {rev}"
    return data, ""


def _function_sources(data: bytes, names: set[str]) -> list[str]:
    """Тексты тестовых функций `names` (квалифицированные имена) байтов
    `data` — строки от первого декоратора по `end_lineno`, как у суммы
    функции: трассируемость общего файла считается по ним, не по всему
    файлу (требование 5)."""
    tree = ast.parse(data)
    lines = data.decode("utf-8").split("\n")
    sources = []
    for name, node in guard._collect_qualified_test_functions(tree).items():
        if name in names:
            start = (node.decorator_list[0].lineno if node.decorator_list
                     else node.lineno)
            sources.append("\n".join(lines[start - 1:node.end_lineno]))
    return sources


def _module_code_changed(path: str, findings: list[str]) -> bool:
    """Находка (а) Т6а-1 по файлу `path` — правка кода вне тестовых функций
    против базы и строки лока."""
    return any(f.startswith(f"{path}: {module_code.CHANGED}") for f in findings)


def _review_shared(conn, t, task_id: str, functions: dict[str, str],
                   paths: list[str], code_head: str, *,
                   wt_path: Path | None, changed: list[str] = (),
                   accept_module_code: bool = False) -> _SharedReview:
    """Проверки общих файлов `paths` новой головы — до первой записи.

    Новая голова — байты рабочей копии `wt_path` (форма из рабочей копии)
    либо блоб головы кодовой ветки `code_head` (`wt_path=None`,
    `--from-branch`). Чужая функция сравнивается с головой кодовой ветки
    либо с базой ветки (решение 2 гейта SPEC); добавленная — тестовая
    функция вне перечня задачи, которой там нет. Флаг `accept_module_code`
    нужен файлу с находкой (а) Т6а-1 на голове кодовой ветки: при
    `--from-branch` — каждому файлу с правкой кода вне функций, из рабочей
    копии — только правке, закоммиченной до команды."""
    repo = workspace.task_repo(task_id)
    target = store.task_target(conn, task_id)
    old_lines, reason = module_code.module_code_manifest(task_id, t, target)
    if old_lines is None:
        _refuse(conn, task_id, "перечень кода вне функций лока", [reason])
    head_findings, reason = module_code.module_code_findings(
        task_id, t, target, code_head)
    if head_findings is None:
        _refuse(conn, task_id, "проверка кода вне тестовых функций", [reason])
    base = gitcmd.diff_base(code_head, repo=repo)
    if base is None:
        _refuse(conn, task_id, "проверка кода вне тестовых функций",
                [f"база ветки {t['branch']} не определена"])

    errors: list[str] = []
    old = {i: d for i, d in functions.items() if _ident_path(i) in paths}
    new_functions: dict[str, str] = {}
    lines: dict[str, tuple[str, str | None]] = {}
    accepted: list[str] = []
    unflagged: list[str] = []
    added: list[str] = []
    nodes: dict[str, str] = {}
    trace: list[str] = []
    for path in paths:
        own = {i for i in old if _ident_path(i) == path}
        base_data, why = _blob_if_present(base, path, repo)
        head_data, head_why = _blob_if_present(code_head, path, repo)
        if why or head_why:
            errors.append(f"{path}: {why or head_why}")
            continue
        if wt_path is None:
            new_data, reference = head_data, base_data
        else:
            reference = head_data
            try:
                new_data = (wt_path / path).read_bytes()
            except FileNotFoundError:
                new_data = None
            except OSError as exc:
                errors.append(f"{path} не прочитан: {exc}")
                continue
        ref_functions = (guard.long_lived_function_digests(path, reference)[0]
                         if reference is not None else None) or {}
        if new_data is None:
            # Файла на новой голове нет: функции задачи удалены, файл выходит
            # из обоих перечней; чужие функции удалять нельзя.
            errors += [f"{ident}: функция другой задачи удалена"
                       for ident in sorted(ref_functions) if ident not in own]
            continue
        found, why = guard.long_lived_function_digests(path, new_data)
        digest, digest_why = guard.code_outside_tests_digest(new_data)
        if found is None or digest is None:
            errors.append(why or f"{path}: {digest_why}")
            continue
        errors += [f"{ident}: функция другой задачи изменена, переименована "
                   f"или удалена — её правит только её задача"
                   for ident in sorted(ref_functions)
                   if ident not in own and found.get(ident) != ref_functions[ident]]
        file_added = sorted(i for i in found if i not in own
                            and i not in ref_functions)
        kept = sorted(i for i in found if i in own) + file_added
        occurrences = Counter(guard.test_function_occurrences(new_data)[0])
        prefix = f"{path}{guard.TEST_NAME_SEP}"
        errors += [f"{path}: {ident} определён дважды" for ident in kept
                   if occurrences[ident[len(prefix):]] > 1]
        new_functions.update({ident: found[ident] for ident in kept})
        added += file_added

        base_digest = (guard.code_outside_tests_digest(base_data)[0]
                       if base_data is not None else None)
        committed = _module_code_changed(path, head_findings)
        if wt_path is None:
            module_changed = needs_flag = committed
        else:
            module_changed = _module_code_changed(path, module_code._file_findings(
                path, new_data, base_data, old_lines.get(path), functions))
            needs_flag = module_changed and committed
        if needs_flag and not accept_module_code:
            unflagged.append(path)
        elif module_changed:
            accepted.append(path)
        if base_data is None or base_digest != digest:
            lines[path] = (digest, base_digest)
        text = new_data.decode("utf-8")
        nodes.update({ident: text for ident in kept})
        trace += _function_sources(new_data, {i[len(prefix):] for i in kept})

    # Каждая функция задачи прежнего перечня либо в новом, либо удалена с
    # новой головы и названа в журнале среди удалённых (`_functions_note`).
    if not errors:
        errors += [f"{ident}: строка перечня функций потеряна пересчётом"
                   for ident in sorted(old) if ident not in new_functions
                   and _present_on_new_head(ident, wt_path, code_head, repo)]
    if errors:
        _refuse(conn, task_id, "общий файл задачи", errors)
    if unflagged:
        _refuse_module_code_flag(conn, task_id, unflagged)
    return _SharedReview(old, new_functions, lines, old_lines, accepted,
                         sorted(added), nodes, trace,
                         sorted(p for p in changed if p in paths))


def _present_on_new_head(ident: str, wt_path: Path | None, code_head: str,
                         repo: Path) -> bool:
    """Функция `ident` есть на новой голове (диск рабочей копии либо блоб
    головы кодовой ветки) — неразобранный файл считается её носителем."""
    path = _ident_path(ident)
    if wt_path is not None:
        try:
            data = (wt_path / path).read_bytes()
        except FileNotFoundError:
            return False
        except OSError:
            return True
    else:
        data, why = _blob_if_present(code_head, path, repo)
        if data is None:
            return bool(why)
    found, _why = guard.long_lived_function_digests(path, data)
    return found is None or ident in found


def _refuse_module_code_flag(conn, task_id: str, paths: list[str]) -> None:
    """Отказ требования 3: правка кода вне тестовых функций, закоммиченная
    на кодовой ветке, без `--accept-module-code` — до первой записи, каждый
    файл отдельной строкой."""
    store.journal(conn, task_id, "operator", "amend-tests отклонён",
                  f"код вне тестовых функций без --accept-module-code: "
                  f"{', '.join(paths)}")
    sys.exit(f"[{task_id}] amend-tests: отказ —\n"
             + "".join(f"код вне тестовых функций {path} отличается от базы "
                       f"и от лока\n" for path in paths)
             + "если правка принимается сознательно, повтори команду с "
               "--accept-module-code")


def _render_module_code_manifest(lines: dict[str, tuple[str, str | None]]
                                 ) -> str:
    """Текст перечня кода вне функций формата Т6а-1 (требование 4)."""
    return "".join(f"{accepted} {base or '-'}  {path}\n"
                   for path, (accepted, base) in sorted(lines.items()))


def _shared_docs_files(task_id: str, review: _SharedReview | None
                       ) -> dict[str, str]:
    """Перечень кода вне функций нового лока — только задаче с общими
    файлами."""
    if review is None:
        return {}
    return {module_code.module_code_manifest_rel(task_id):
            _render_module_code_manifest(review.lines)}


def _shared_note(review: _SharedReview | None) -> str:
    """Хвост детали «правка планки»: принятые файлы с правкой кода вне
    тестовых функций (требование 2)."""
    if review is None or not review.accepted:
        return ""
    return ("\nкод вне тестовых функций принят: "
            + ", ".join(review.accepted))


def _print_shared(review: _SharedReview | None) -> None:
    """Строки вывода требования 2 — по файлу и по функции."""
    if review is None:
        return
    for path in review.accepted:
        print(f"код вне тестовых функций {path} отличается от базы и от лока "
              f"— принят")
    for ident in review.added:
        print(f"тестовая функция {ident} добавлена — принята")


def _worktree_long_lived_files(wt_path: Path, task_id: str,
                               profile=None) -> dict[str, str] | None:
    """{путь: текст} долгоживущих файлов задачи, которые лежат на диске
    worktree (отслеживаемые и новые, не игнорируемые git) — итоговое
    состояние правки; `None` — git не ответил или файл не прочитан.
    Каталог и шаблон имени — профиля тестов проекта (`profile`)."""
    profile = profile or _task_profile(task_id)
    res = gitcmd.in_repo(wt_path, "ls-files", "--cached", "--others",
                         "--exclude-standard", "--", profile.long_lived_dir)
    if res is None or res.returncode != 0:
        return None
    files: dict[str, str] = {}
    for rel in sorted(set(res.stdout.splitlines())):
        rel = rel.strip()
        if not profile.is_long_lived(task_id, rel):
            continue
        path = wt_path / rel
        if not path.is_file():
            continue  # удалён в worktree, но ещё в индексе
        try:
            files[rel] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
    return files


def _code_head_long_lived(code_branch: str, task_id: str, profile=None
                          ) -> tuple[str, dict[str, str]] | None:
    """(голова кодовой ветки, {путь: текст} её долгоживущих файлов задачи
    по профилю тестов проекта); `None` — git не ответил."""
    profile = profile or _task_profile(task_id)
    repo = workspace.task_repo(task_id)
    head = gitcmd.branch_head_sha(code_branch, repo=repo)
    present = (gitcmd.ls_tree_files(head, profile.long_lived_dir, repo=repo)
               if head else None)
    if present is None:
        return None
    files: dict[str, str] = {}
    for rel in present:
        if not profile.is_long_lived(task_id, rel):
            continue
        text, _reason = gitcmd.show(head, rel, repo=repo)
        if text is None:
            return None
        files[rel] = text
    return head, files


def _head_digests(head: str, task_id: str,
                  profile=None) -> dict[str, str] | None:
    """{путь: sha256 байтов} долгоживущих файлов задачи в дереве `head` по
    профилю тестов проекта — содержимое перечня Р2; `None` — git не
    ответил."""
    profile = profile or _task_profile(task_id)
    repo = workspace.task_repo(task_id)
    present = (gitcmd.ls_tree_files(head, profile.long_lived_dir, repo=repo)
               if head else None)
    if present is None:
        return None
    digests: dict[str, str] = {}
    for rel in present:
        if profile.is_long_lived(task_id, rel):
            digest = acceptance_gates.blob_sha256(head, rel, repo)
            if digest is None:
                return None
            digests[rel] = digest
    return digests


def _locked_long_lived_texts(task_id: str, code_head: str,
                             head_files: dict[str, str],
                             head_digests: dict[str, str],
                             manifest: dict[str, str]) -> dict[str, str]:
    """База линта долгоживущих файлов для `--from-branch` (SPEC
    01M5MVSP9YW0DYA4YQ1KSG0AHF, требование 4, круг 3): залоченное состояние
    файла — его текст на ревизии кодовой ветки, где sha256 blob равен
    значению перечня лока (перечень несёт только суммы). Файл, чья сумма на
    голове совпадает с перечнем, — база сам себе: линт его не проверяет.
    Ревизии с такой суммой нет — базы у файла нет, проверяются все методы;
    иная ревизия (родитель головы) базой не служит: правка из нескольких
    коммитов спрятала бы метод первого из них."""
    repo = workspace.task_repo(task_id)
    base: dict[str, str] = {}
    for rel, text in head_files.items():
        digest = manifest.get(rel)
        if digest is None:
            continue
        if head_digests.get(rel) == digest:
            base[rel] = text
            continue
        locked = _text_with_digest(code_head, rel, digest, repo)
        if locked is not None:
            base[rel] = locked
    return base


def _text_with_digest(code_head: str, rel: str, digest: str,
                      repo: Path) -> str | None:
    """Текст `rel` на ближайшей к `code_head` ревизии истории файла, где
    sha256 его blob равен `digest`; `None` — такой ревизии нет или git не
    ответил."""
    res = gitcmd.in_repo(repo, "log", "--format=%H", code_head, "--", rel)
    if res is None or res.returncode != 0:
        return None
    for sha in res.stdout.split():
        if acceptance_gates.blob_sha256(sha, rel, repo) == digest:
            text, _reason = gitcmd.show(sha, rel, repo=repo)
            return text
    return None


def _locked_manual_sources(task_id: str, t, manifest, functions) -> list[str] | None:
    """Прежнее покрытие — только тексты, сверенные с суммами старого лока."""
    if manifest is None:
        return None
    repo = workspace.task_repo(task_id)
    sources = {}
    for path, digest in manifest.items():
        source = _text_with_digest(t["branch"], path, digest, repo)
        if source is None:
            return None
        sources[path] = source
    by_path = {}
    for ident, digest in (functions or {}).items():
        if _ident_path(ident) not in manifest:
            by_path.setdefault(_ident_path(ident), {})[ident] = digest
    for path, wanted in by_path.items():
        history = gitcmd.in_repo(repo, "log", "--format=%H", t["branch"], "--", path)
        if history is None or history.returncode:
            return None
        remaining = dict(wanted)
        for sha in history.stdout.split():
            data = acceptance_gates.blob_bytes(sha, path, repo)
            if data is None:
                continue
            found, _ = guard.long_lived_function_digests(path, data)
            if found is None:
                continue
            source = data.decode("utf-8")
            for ident, digest in list(remaining.items()):
                if (found or {}).get(ident) == digest:
                    text = guard.qualified_function_text(source, ident)
                    if text is None:
                        return None
                    sources[ident] = text
                    del remaining[ident]
            if not remaining:
                break
        if remaining:
            return None
    return [sources[ident] for ident in sorted(sources)]


def _manual_snapshot(snapshot, prefix: str, extra_sources):
    if snapshot is None or extra_sources is None:
        return None
    try:
        files = {path[len(prefix):]: (text.decode("utf-8") if isinstance(text, bytes)
                                     else text)
                 for path, text in snapshot.items()
                 if path.startswith(prefix) and path.endswith(".py")}
    except UnicodeDecodeError:
        return None
    return {"files": files, "extra_sources": extra_sources}


def _command_manual_markers(t, task_id: str, candidate, rule, *,
                            files=None, shared=None, manifest=None, functions=None,
                            locked=None, reference=None, from_branch=False):
    """Подтверждение исключения на тех источниках, которые попадут в лок."""
    if _by_rule(rule):
        return {}, []
    rel = f"tasks/{task_id}/acceptance_tests"
    if locked is None:
        locked = _branch_tests_snapshot(t["tests_locked_sha"], rel, task_id)
    if not from_branch:
        reference = _branch_tests_snapshot(artifact_branch.branch_name(task_id), rel, task_id)
    prefix = rel + "/"
    # У задач без markers.py сохраняется прежний путь без чтения истории кода.
    if not any(snapshot is not None and prefix + "markers.py" in snapshot
               for snapshot in (locked, candidate, reference)):
        return {}, []
    sources = dict(files or {})
    if shared is not None:
        for ident, text in shared.nodes.items():
            source = guard.qualified_function_text(text, ident)
            if source is None:
                return {}, [f"{ident}: не прочитан источник ручной проверки markers.py"]
            sources[ident] = source
    candidate_extra = [sources[ident] for ident in sorted(sources)]
    locked_extra = _locked_manual_sources(task_id, t, manifest, functions)
    if from_branch:
        reference_extra = candidate_extra
    else:
        pairs, _ = acceptance_gates.long_lived_texts(task_id, t, t["target"])
        reference_extra = None if pairs is None else [text for _, text in pairs]
    return preserved_manual_markers(
        _manual_snapshot(locked, prefix, locked_extra),
        _manual_snapshot(candidate, prefix, candidate_extra),
        _manual_snapshot(reference, prefix, reference_extra), True)


def _worktree_traceability_errors(t, task_id, tdir, disk, extra_sources, rule,
                                  **context):
    manual, errors = _command_manual_markers(t, task_id, disk, rule, **context)
    if not manual:
        return errors + guard.acceptance_traceability_errors(
            tdir, list(extra_sources), rule=rule)
    spec_path = tdir / "SPEC.md"
    try:
        text = spec_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return errors + [f"{spec_path}: не прочитан: {exc}"]
    meta = yamlmini.frontmatter(text) or {}
    tested, markers = guard.scan_acceptance_tests(tdir, rule)
    extra_tested, extra_markers = guard.scan_ac_content(list(extra_sources), rule)
    # Причина остаётся данными пометки: повторный разбор её как исходника
    # мог бы добавить фиктивный тест другого AC из упоминания def.
    markers = {**manual, **extra_markers, **markers}
    return (errors + guard.traceability_errors_from_content(
        text, meta, tested | extra_tested, markers, rule)
        + guard.scan_indented_ac_markers(tdir, rule))


def _deleted_file_text(code_head: str, rel: str, repo: Path) -> str | None:
    """Текст удаляемого файла перечня: с головы кодовой ветки, а если там
    его уже нет — с родителя коммита, который его удалил. `repo` — клон
    проекта задачи."""
    text, _reason = gitcmd.show(code_head, rel, repo=repo)
    if text is not None:
        return text
    res = gitcmd.in_repo(repo, "log", "-1", "--format=%H", "--no-renames",
                         "--diff-filter=D", code_head, "--", rel)
    sha = res.stdout.strip() if res is not None and res.returncode == 0 else ""
    if not sha:
        return None
    text, _reason = gitcmd.show(f"{sha}^", rel, repo=repo)
    return text


def _method_names(source: str) -> set[str]:
    """Имена тестовых методов без класса: перенос метода в другую группу
    меняет его класс, но не имя."""
    return {name.rsplit("::", 1)[-1]
            for name in guard.qualified_test_methods(source)}


def _long_lived_errors(task_id: str, files: dict[str, str],
                       deleted: dict[str, str | None],
                       plank_sources: list[str], profile=None, *,
                       lint_base: dict[str, str] | None = None
                       ) -> list[str]:
    """Проверки итогового состояния долгоживущих файлов (SPEC
    01M3NSZ4YWZW9SD5Y6H62ATGRV, требования 1, 4): в `tests/` — только
    «Группа: долгоживущий»; признаки и «Ловит мутацию» — узлом выхода из
    `tests_writing`; удаление файла перечня — только переносом, без потери
    метода (ADR-0020, пункт 8). Файл, который не разбирается, строкой
    группы не проверяется — его точнее назовёт сухой сбор.

    `lint_base` — залоченные тексты файлов для линта детерминизма (SPEC
    01M5MVSP9YW0DYA4YQ1KSG0AHF, требование 4)."""
    profile = profile or _task_profile(task_id)
    errors: list[str] = []
    for rel, text in sorted(files.items()):
        group, group_error = guard.plank_file_group(text)
        if group != guard.GROUP_LONG_LIVED and (group or group_error):
            errors.append(f"{rel}: нет строки «Группа: {guard.GROUP_LONG_LIVED}» "
                          f"— в {profile.long_lived_dir}/ кодовой ветки только "
                          f"долгоживущие файлы")
    # Сетевые адреса (инвариант 35) — правило дерева `tests/` пульта: у
    # чужого проекта не проверяются, как на выходе из `tests_writing`.
    target = workspace.task_target(task_id)
    errors += guard.long_lived_errors_from_files(
        sorted(files.items()), task_id,
        network_addresses=repo_context.is_artel(target),
        project_imports=project_profile.long_lived_imports(target, profile),
        lint_base=lint_base)
    kept: set[str] = set()
    for source in [*plank_sources, *files.values()]:
        kept |= _method_names(source)
    for rel, text in sorted(deleted.items()):
        if text is None:
            errors.append(f"{rel}: удаляемый файл перечня не прочитан — "
                          f"сверить его методы с итоговой планкой нечем")
            continue
        lost = sorted(_method_names(text) - kept)
        if lost:
            errors.append(
                f"{rel}: удаление снимает методы {', '.join(lost)} — их нет "
                f"ни в acceptance_tests/, ни в долгоживущих файлах задачи; "
                f"снятие теста — по мандату Оператора на ослабление, не "
                f"правкой планки (ADR-0020, пункт 8)")
    return errors


def _collect_and_run(conn, task_id: str, acc_tdir: Path, cwd: Path,
                     long_lived: dict[str, str],
                     plank_files: list[tuple[str, str]], rule=None) -> str:
    """Сухой сбор и прогон планки вместе с долгоживущими файлами — как
    `in_dev -> verifying`; хвост прогона для журнала. Красный прогон
    допускается прежним правилом: каждый файл планки несёт маркер
    «Красен до реализации»/«Зелёный с рождения». Долгоживущий файл обязан
    нести маркер, только если упал он сам (или имена упавших из вывода
    не прочитаны): зелёный долгоживущий файл рядом с ещё красной планкой —
    обычное состояние задачи в разработке, не повод для отказа.

    `rule` не по умолчанию — маркер красноты планки по отдельному перечню
    тестовых файлов правила (SPEC 01M59KMPG2ZMK10V556VZVQD65, требование
    7); `plank_files` строк группы и долгоживущих не меняются."""
    extra = sorted(long_lived)
    # Профиль `pytest-own` проекта задачи — каналом `command` (SPEC
    # 01M52EEHSRD93WMPHWB5VJYRKD); иначе — прежний вызов без него.
    own = acceptance.task_own_profile(conn, task_id)
    kwargs = {"command": own} if own is not None else {}
    collected, tail = acceptance.collect(acc_tdir, cwd, extra=extra, **kwargs)
    if not collected:
        _refuse(conn, task_id, "сухой сбор планки и долгоживущих файлов "
                f"({', '.join(extra)}) не прошёл", [tail])
    green, tail = acceptance.run(acc_tdir, cwd=cwd, extra=extra, **kwargs)
    if not green:
        failed = acceptance.failed_test_lines(tail)
        suspects = [(rel, text) for rel, text in sorted(long_lived.items())
                    if not failed or any(rel in line for line in failed)]
        redness_files = (plank_files if rule is None or rule.is_default
                         else _rule_test_files(acc_tdir, rule))
        # Маркер упавшего долгоживущего файла с меткой — в первом
        # комментарии, по правилу (SPEC 01M5GXZK2WTZ89AXQ7QY2RJD9R,
        # требование 6); у правила по умолчанию меток нет — разбор прежний.
        marker_errors = (guard.redness_marker_errors_from_files(redness_files,
                                                                rule=rule)
                         + guard.redness_marker_errors_from_files(suspects,
                                                                  rule=rule))
        if marker_errors:
            _refuse(conn, task_id, "прогон планки и долгоживущих файлов не "
                    "«OK», и не все падения промаркированы «Красен до "
                    "реализации»", [*marker_errors, tail])
    return tail


def _commit_long_lived(conn, task_id: str, wt_path: Path, paths: list[str],
                       text: str) -> bool:
    """Коммит в worktree кодовой ветки ровно `paths` (включая удаления) —
    запись (а) требования 1; сбой снимает их со сцены и отдаёт `False`.
    Коммит пульта (SPEC 01M5WDB7JY0VJGHVKCABA2QC5T, требования 2-5):
    автор `commit_author` проекта, соавтор и трейлер — в сообщении; `text`
    — служебный текст без префикса `<id>: `, первая строка — по шаблону
    проекта задачи (SPEC 01M6RN8EY72K25GZ60NSJVVEGG, требование 3)."""
    project = store.task_target(conn, task_id)
    added = gitcmd.in_repo(wt_path, "add", "-A", "--", *paths)
    commit = None
    if added is not None and added.returncode == 0:
        commit = gitcmd.in_repo(
            wt_path, *gitcmd.pult_identity_args(
                project, fixation.FIXATION_AUTHOR_NAME,
                fixation.FIXATION_AUTHOR_EMAIL),
            "commit", "-q", "-m", gitcmd.pult_message(
                checkpoint.pult_subject(conn, task_id, text), project),
            "--", *paths)
    if commit is None or commit.returncode != 0:
        gitcmd.in_repo(wt_path, "reset", "-q", "--", *paths)
        return False
    gitcmd.journal_pult_commit(conn, task_id, project,
                               gitcmd.head_sha(wt_path), "amend-tests")
    return True


def _recovery_exit(conn, task_id: str, detail: str) -> None:
    """Сбой между записями (SPEC 01M3NSZ4YWZW9SD5Y6H62ATGRV, требование 2):
    кодовая ветка уже несёт правку, лок — нет. Не `AMEND_ACTION`: правка
    не состоялась, счётчик ADR-0012 её не видит."""
    store.journal(conn, task_id, "operator", "amend-tests прерван", detail)
    sys.exit(f"[{task_id}] amend-tests: сбой — {detail}; tests_locked_sha не "
             f"сдвинут. Восстановление: artel.py amend-tests {task_id} "
             f"--from-branch --reason «…»")


def _push_code_head(conn, t, task_id: str) -> None:
    """Голова кодовой ветки — в origin до записи в ссылку документов и
    сдвига лока (SPEC 01M44ENQCRK02T2MWZB9HC3XHH, требования 1-4): иначе
    задача в `verifying` опрашивает CI по sha, которого GitHub не видел, и
    ждёт до потолка. Канарейка origin не трогает — тот же признак, что у
    рубежа `fsm_advance.py::in_dev` (`_origin_push_gate`)."""
    if t["is_canary"]:
        return
    ok, why = github_adapter.ensure_head_in_origin(conn, task_id, t["branch"])
    if not ok:
        _recovery_exit(conn, task_id, f"отправка головы {t['branch']} в "
                       f"origin не удалась ({why}); почини доступ к origin")


def _refuse_awaiting_human(conn, task_id: str) -> None:
    """Отказ первым действием команды (SPEC 01M5XZ9Z68V75VXF5Z66C708T4,
    требование 19): в `awaiting_human` ветку и MR ведут люди проекта —
    ни коммита планки, ни отправки."""
    from . import fsm
    if store.get_task(conn, task_id)["state"] == fsm.AWAITING_HUMAN:
        sys.exit(f"[{task_id}] amend-tests: отказ — {fsm.AWAITING_HUMAN_HINT}")


def _refuse_in_flight(conn, task_id: str) -> None:
    """Отказ первым действием команды пределом `policy.max_in_flight`
    (SPEC 01M5XZ9Z68XE2EKPDHYCAK25KF, требование 7; ANSWER-3): точка
    отправки откажет и сама, но уже после коммита правки — команда вышла
    бы сбоем с неотправленным коммитом в кодовой ветке. Канарейка origin
    не трогает (`_push_code_head`) — предел её не касается."""
    if store.get_task(conn, task_id)["is_canary"]:
        return
    why = gitcmd.in_flight_refusal(task_id)
    if why is not None:
        _refuse(conn, task_id, "первая отправка ветки", [why])


def _cmd_amend_tests(conn, task_id: str, reason: str | None, *,
                     accept_module_code: bool = False) -> None:
    _refuse_awaiting_human(conn, task_id)
    _refuse_in_flight(conn, task_id)
    profile = _profile_or_exit(conn, task_id)
    rule = _plank_rule_or_exit(conn, task_id)
    fixation.stop_on_ref_drift(conn, task_id, "operator", "amend-tests")
    t = store.get_task(conn, task_id)

    # AC-5: «флага нет» и «флаг пуст» — один и тот же отказ, не только
    # `is None` (REVIEW-урок из докстринга приёмочного теста).
    if not (reason or "").strip():
        sys.exit(f"[{task_id}] amend-tests: отказ — основание (--reason) "
                 f"пустое, правка планки требует непустой причины")

    old_locked = t["tests_locked_sha"]
    if not old_locked:
        sys.exit(f"[{task_id}] amend-tests: отказ — задача ещё не проходила "
                 f"фиксацию лока приёмочных тестов (tests_locked_sha пуст) "
                 f"— сверять правку не с чем")

    wt_path, error = workspace.ensure(task_id, t["branch"])
    if error is not None:
        sys.exit(f"[{task_id}] amend-tests: отказ — worktree не готов: {error}")

    rel_tests_dir = f"tasks/{task_id}/acceptance_tests"
    prefix = f"{rel_tests_dir}/"
    tdir = wt_path / "tasks" / task_id
    _materialize_tests_if_missing(task_id, tdir)

    changed = _worktree_changed_paths(wt_path)
    if changed is None:
        sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                 f"статус worktree {wt_path}")
    # Долгоживущие пути задачи — вторая область правки, только у задачи с
    # непустым перечнем лока (SPEC 01M3NSZ4YWZW9SD5Y6H62ATGRV, требования
    # 1, 7): без перечня правка `tests/` — прежнее «за пределами».
    manifest, manifest_reason = _lock_manifest(conn, task_id, t)
    long_changed = sorted(p for p in changed
                          if profile is not None
                          and profile.is_long_lived(task_id, p))
    # Общий файл задачи (SPEC 01M8RVD3ATST7NS041NSE3WMXF, требование 1) —
    # третья область правки, только у задачи с общими файлами в перечне
    # функций лока; правка иных файлов `tests/` — прежнее «за пределами».
    functions = _lock_functions(conn, task_id, t)
    shared = _shared_paths(conn, task_id, functions, manifest)
    shared_changed = sorted(p for p in changed if p in shared)
    outside = [p for p in changed if not p.startswith(prefix)
               and not (manifest and p in long_changed)
               and p not in shared_changed]
    if manifest is None and long_changed:
        # Без перечня лока не отличить путь перечня от нового и не
        # проверить удаление — fail-closed (ADR-0002).
        sys.exit(f"[{task_id}] amend-tests: отказ — перечень долгоживущих "
                 f"файлов лока не прочитан ({manifest_reason}), правка "
                 f"{', '.join(long_changed)} не проверяема")

    disk = _tests_snapshot(wt_path, rel_tests_dir)
    if disk is None:
        sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                 f"содержимое {rel_tests_dir}/")
    baseline = _artifact_tests_snapshot(task_id, rel_tests_dir)
    # Файл перечня в сверку «есть ли правка» не входит: его пишет только
    # команда (ручная правка — отказ сразу), а его отсутствие на диске —
    # не правка: планку в worktree материализует и выход из
    # `tests_writing`, раньше, чем пишет перечень.
    manifest_rel = acceptance_gates.long_lived_manifest_rel(task_id)
    # Перечень функций (SPEC 01M8Q3Y2VWRMR3QRSP3RKVEBE4, требование 6) и
    # перечень кода вне функций (SPEC 01M8RVD3ATST7NS041NSE3WMXF,
    # требование 4) обращаются как перечень файлов: их пишет только команда.
    _refuse_foreign_functions_file(conn, task_id, functions, disk)
    own_rels = [manifest_rel]
    if functions is not None:
        own_rels.append(acceptance_gates.long_lived_functions_manifest_rel(task_id))
        own_rels.append(module_code.module_code_manifest_rel(task_id))
    for rel in own_rels:
        if rel in disk and disk[rel] != baseline.get(rel):
            sys.exit(f"[{task_id}] amend-tests: отказ — {rel} изменён "
                     f"в worktree руками; перечень пишет только amend-tests "
                     f"(по байтам головы кодовой ветки) — верни файл как был")
    plank_same = ({p: v for p, v in disk.items() if p not in own_rels}
                  == {p: v for p, v in baseline.items() if p not in own_rels})
    if plank_same and not (manifest and long_changed) and not shared_changed:
        # AC-2: материализация (выше) сама по себе не считается правкой —
        # сверка идёт по СОДЕРЖИМОМУ против артефактной ветки, не по
        # `git status` worktree (та всегда покажет материализованные
        # файлы как untracked, даже без реальной правки Оператора).
        sys.exit(f"[{task_id}] amend-tests: отказ — нет изменений в "
                 f"{rel_tests_dir}/, нечего фиксировать")
    if outside:
        sys.exit(f"[{task_id}] amend-tests: отказ — есть изменения за "
                 f"пределами {rel_tests_dir}/: {', '.join(sorted(outside))}")
    removed = [p for p in _removed_paths(disk, baseline, manifest_rel)
               if p not in own_rels]
    review = None
    if shared:
        code_head = gitcmd.branch_head_sha(t["branch"],
                                           repo=workspace.task_repo(task_id))
        if not code_head:
            sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                     f"голову {t['branch']}")
        review = _review_shared(conn, t, task_id, functions, shared, code_head,
                                wt_path=wt_path, changed=shared_changed,
                                accept_module_code=accept_module_code)

    # Планка может импортировать помощник пульта — сбор и прогон идут с
    # ним, как на гейтах (SPEC 01M4JD36367E5CG3GXDV429XTE, требование 1).
    with acceptance.plank_helper_laid_out(task_id, wt_path):
        if manifest:
            _amend_with_long_lived(conn, t, task_id, reason, wt_path, disk,
                                   manifest, long_changed, removed, profile,
                                   rule, functions=functions, shared=review)
        else:
            _amend_plank_only(conn, t, task_id, reason, wt_path, disk,
                              removed, rule, functions=functions,
                              shared=review)


def _amend_plank_only(conn, t, task_id: str, reason: str, wt_path: Path,
                      disk: dict[str, bytes], removed: list[str],
                      rule=None, *, functions: dict[str, str] | None = None,
                      shared: _SharedReview | None = None) -> None:
    """Правка из worktree задачи без долгоживущих файлов: проверки планки,
    сухой сбор и прогон — до записи; затем коммит в ссылку документов и
    сдвиг `tests_locked_sha`.

    `functions` — перечень функций лока; не `None` — новый лок несёт
    пересчитанный перечень: файлов задачи в перечне нет, и он несёт только
    функции общих файлов `shared` (лок только с планкой, SPEC
    01M8RVD3ATST7NS041NSE3WMXF, решение 3 гейта SPEC). Правка общих файлов
    рабочей копии коммитится в кодовую ветку и уезжает в origin до записи
    в ссылку документов, узлы их функций задачи идут в сбор и прогон."""
    old_locked = t["tests_locked_sha"]
    rel_tests_dir = f"tasks/{task_id}/acceptance_tests"
    tdir = wt_path / "tasks" / task_id
    # AC-1/AC-4: трассируемость AC — ДО прогона планки (копилка 11.09,
    # коммит 33aeb202: `amend-tests` сдвигал лок мимо этой проверки).
    created_spec = _materialize_spec_if_missing(task_id, tdir)
    try:
        trace_errors = _worktree_traceability_errors(
            t, task_id, tdir, disk, shared.trace if shared else (), rule,
            shared=shared, manifest={}, functions=functions)
    finally:
        if created_spec is not None:
            created_spec.unlink(missing_ok=True)
    if trace_errors:
        _refuse_traceability(conn, task_id, trace_errors)
    profile = _task_profile(task_id) if _by_rule(rule) else None
    if profile is not None:
        group_errors = _rule_plank_errors(
            task_id, guard.acceptance_test_files(tdir, rule), rule, profile)
    else:
        plank_files = guard.acceptance_test_files(tdir)
        group_errors = (_group_line_errors(t, rel_tests_dir, plank_files)
                        + _plank_lint_errors(task_id, plank_files,
                                             _locked_plank_lint_base(t, task_id)))
    if group_errors:
        _refuse_group_lines(conn, task_id, group_errors)

    # Сухой сбор до прогона: падение сбора (импорт, синтаксис) — дефект
    # правки, маркер красноты его не покрывает (SPEC
    # 01M4JD36367E5CG3GXDV429XTE, требование 4) — тем же отказом, что путь
    # с долгоживущими файлами (`_collect_and_run`).
    # `pytest-own` — профилем и с `cwd` рабочей копии задачи: `workdir`
    # профиля отсчитывается от неё (SPEC 01M52EEHSRD93WMPHWB5VJYRKD); у
    # `pult-pytest` — прежний вызов от корня пульта.
    own = acceptance.task_own_profile(conn, task_id)
    kwargs = {"cwd": wt_path, "command": own} if own is not None else {}
    if shared is not None and shared.nodes:
        # Узлы `путь::функция` общих файлов — из рабочей копии кода, тем же
        # узлом, что у долгоживущих файлов.
        tail = _collect_and_run(conn, task_id, tdir, wt_path, shared.nodes,
                                guard.acceptance_test_files(tdir), rule)
        green = True
    else:
        collected, collect_tail = acceptance.collect(tdir, **kwargs)
        if not collected:
            _refuse(conn, task_id, "сухой сбор планки не прошёл",
                    [collect_tail])
        green, tail = acceptance.run(tdir, **kwargs)
    if not green:
        # Обязательный прогон (ТЗ п.6, инцидент опечатки 03.09) — не «OK»
        # блокирует, КРОМЕ падений, промаркированных «Красен до
        # реализации»/«Зелёный с рождения» (тем же разбором, что выход
        # из tests_writing, guard.scan_redness_markers): такой файл
        # ещё не имеет кода под собой, и это норма, не поломка правки.
        marker_errors = guard.scan_redness_markers(tdir, rule=rule)
        if marker_errors:
            sys.exit(
                f"[{task_id}] amend-tests: отказ — прогон "
                f"{rel_tests_dir}/ не «OK», и не все падения промаркированы "
                f"«Красен до реализации»: {'; '.join(marker_errors)}\n{tail}")

    changed = shared.changed if shared is not None else []
    if changed:
        if not _commit_long_lived(conn, task_id, wt_path, changed,
                                  f"правка общих файлов tests/ — {reason}"):
            sys.exit(f"[{task_id}] amend-tests: коммит правки "
                     f"{', '.join(changed)} в кодовую ветку не удался — "
                     f"ничего не записано")
        _push_code_head(conn, t, task_id)
    commit_message = f"{task_id}: правка планки приёмки — {reason}"
    docs_files = dict(disk)
    functions_note = ""
    if functions is not None:
        new_functions = shared.functions if shared is not None else {}
        docs_files[acceptance_gates.long_lived_functions_manifest_rel(task_id)] = (
            guard.render_long_lived_functions_manifest(new_functions))
        docs_files.update(_shared_docs_files(task_id, shared))
        functions_note = _functions_note(functions, new_functions)
    new_locked, refusal = _commit_plank(task_id, docs_files, commit_message,
                                        removed)
    if not new_locked and changed:
        _recovery_exit(conn, task_id, f"кодовая ветка несёт правку "
                       f"{', '.join(changed)}, но "
                       f"{refusal or 'коммит планки в ветку документов не удался'}")
    if refusal:
        _refuse(conn, task_id, "пустой коммит правки", [refusal])
    if not new_locked:
        sys.exit(f"[{task_id}] amend-tests: коммит правки в артефактную "
                 f"ветку не удался")
    store.update_task(conn, task_id, tests_locked_sha=new_locked)

    detail = (f"старый sha={old_locked}, новый sha={new_locked}, "
             f"основание: {reason}{_removed_note(task_id, removed)}\n"
             + (f"общие файлы: {', '.join(changed)}\n" if changed else "")
             + f"приёмочные тесты: {_run_summary(tail)}{functions_note}"
             f"{_shared_note(shared)}")
    _print_shared(shared)
    _record_amend(conn, task_id, detail,
                  f"[{task_id}] {AMEND_ACTION}: {old_locked} -> {new_locked} "
                  f"(ветка {artifact_branch.branch_name(task_id)})")
    _drop_fixed_task_dir(task_id, wt_path)


def _drop_fixed_task_dir(task_id: str, wt_path: Path) -> None:
    """Правка уже в ссылке документов — `tasks/<id>/` в рабочей копии кода
    больше не нужен (SPEC 01M42NBCADGSGTCBZB8NKBVDVH, требование 1):
    оставшись, он неотслеживаемым каталогом попадал бы в гейт зон. Зовётся
    только после фиксации: на отказе правка Оператора остаётся на диске."""
    acceptance.drop_from_code_copy(task_id, wt_path)


def _amend_with_long_lived(conn, t, task_id: str, reason: str, wt_path: Path,
                           disk: dict[str, bytes], manifest: dict[str, str],
                           long_changed: list[str], removed: list[str],
                           profile=None, rule=None, *,
                           functions: dict[str, str] | None = None,
                           shared: _SharedReview | None = None) -> None:
    """Правка из worktree задачи с непустым перечнем лока (SPEC
    01M3NSZ4YWZW9SD5Y6H62ATGRV, требования 1, 4): проверки итогового
    состояния планки и долгоживущих файлов — до любой записи; затем строго
    (а) коммит `long_changed` в кодовую ветку и отправка её головы в origin
    (SPEC 01M44ENQCRK02T2MWZB9HC3XHH, требование 1), (б) коммит планки с
    перечнем, пересчитанным по новой голове кодовой ветки, в ветку
    документов, (в) сдвиг `tests_locked_sha`. Сбой после (а) — ненулевой
    код с путём восстановления `--from-branch`.

    `functions` — перечень функций лока (SPEC 01M8Q3Y2VWRMR3QRSP3RKVEBE4,
    требование 6); не `None` — файл задачи, который не разбирается, —
    отказ до коммита (а), а перечень функций пересчитывается по новой
    голове кодовой ветки и едет в (б) тем же коммитом.

    `shared` — итог проверки общих файлов задачи (SPEC
    01M8RVD3ATST7NS041NSE3WMXF): их правка рабочей копии едет коммитом (а)
    вместе с долгоживущими файлами, их строки — в перечни коммита (б)."""
    profile = profile or _task_profile(task_id)
    old_locked = t["tests_locked_sha"]
    rel_tests_dir = f"tasks/{task_id}/acceptance_tests"
    tdir = wt_path / "tasks" / task_id
    files = _worktree_long_lived_files(wt_path, task_id, profile)
    code_head = gitcmd.branch_head_sha(t["branch"],
                                       repo=workspace.task_repo(task_id))
    if files is None or not code_head:
        sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                 f"долгоживущие файлы worktree {wt_path} или голову "
                 f"{t['branch']}")
    if functions is not None:
        unparsable = _unparsable_worktree_files(wt_path, files)
        if unparsable:
            _refuse(conn, task_id, "долгоживущие файлы tests/", unparsable)
    deleted = {rel: _deleted_file_text(code_head, rel,
                                         workspace.task_repo(task_id))
               for rel in manifest if rel not in files}

    created_spec = _materialize_spec_if_missing(task_id, tdir)
    try:
        trace_errors = _worktree_traceability_errors(
            t, task_id, tdir, disk,
            _trace_sources(files, rule) + (shared.trace if shared else []), rule,
            files=files, shared=shared, manifest=manifest, functions=functions)
    finally:
        if created_spec is not None:
            created_spec.unlink(missing_ok=True)
    if trace_errors:
        _refuse_traceability(conn, task_id, trace_errors)
    plank_files = guard.acceptance_test_files(tdir)
    if _by_rule(rule):
        group_errors = _rule_plank_errors(
            task_id, guard.acceptance_test_files(tdir, rule), rule, profile)
    else:
        group_errors = (_group_line_errors(t, rel_tests_dir, plank_files)
                        + guard.long_lived_plank_errors(plank_files, task_id,
                                                        profile.long_lived_dir,
                                                        profile.long_lived_name)
                        + _plank_lint_errors(task_id, plank_files,
                                             _locked_plank_lint_base(t, task_id)))
    if group_errors:
        _refuse_group_lines(conn, task_id, group_errors)
    long_rule = (project_profile.long_lived_rule(workspace.task_target(task_id),
                                                 profile)
                 if _by_rule(rule) else None)
    # База линта детерминизма — голова кодовой ветки до правки: правка ещё
    # не закоммичена, её несёт только рабочая копия.
    code = _code_head_long_lived(t["branch"], task_id, profile)
    if long_rule is not None:
        errors = _labelled_long_lived_errors(
            task_id, files, deleted, guard.acceptance_test_files(tdir, rule),
            long_rule, profile, lint_base=code[1] if code else None)
    else:
        errors = _long_lived_errors(task_id, files, deleted,
                                    [text for _rel, text in plank_files],
                                    profile,
                                    lint_base=code[1] if code else None)
    if errors:
        _refuse(conn, task_id, "долгоживущие файлы tests/", errors)
    tail = _collect_and_run(conn, task_id, tdir, wt_path,
                            {**files, **(shared.nodes if shared else {})},
                            plank_files, rule)

    code_paths = long_changed + (shared.changed if shared else [])
    if code_paths:
        if not _commit_long_lived(
                conn, task_id, wt_path, code_paths,
                f"правка долгоживущих тестов — {reason}"):
            sys.exit(f"[{task_id}] amend-tests: коммит правки "
                     f"{', '.join(code_paths)} в кодовую ветку не удался — "
                     f"ничего не записано")
        _push_code_head(conn, t, task_id)
        code_head = gitcmd.branch_head_sha(t["branch"],
                                           repo=workspace.task_repo(task_id))
    digests = _head_digests(code_head, task_id, profile) if code_head else None
    new_functions, functions_reason = None, ""
    if digests is not None and functions is not None:
        new_functions, functions_reason = acceptance_gates.head_function_digests(
            code_head, digests, workspace.task_repo(task_id))
        if new_functions is not None and shared is not None:
            new_functions.update(shared.functions)
    new_locked, refusal = "", ""
    if digests is not None and not functions_reason:
        docs_files = dict(disk)
        docs_files[acceptance_gates.long_lived_manifest_rel(task_id)] = (
            guard.render_long_lived_manifest(digests))
        if new_functions is not None:
            docs_files[acceptance_gates.long_lived_functions_manifest_rel(task_id)] = (
                guard.render_long_lived_functions_manifest(new_functions))
        docs_files.update(_shared_docs_files(task_id, shared))
        new_locked, refusal = _commit_plank(
            task_id, docs_files, f"{task_id}: правка планки приёмки — {reason}",
            removed)
    if not new_locked:
        failure = ("перечень по голове кодовой ветки не посчитан"
                   if digests is None else
                   f"перечень функций по голове кодовой ветки не посчитан: "
                   f"{functions_reason}" if functions_reason else refusal or
                   "коммит планки и перечня в ветку документов не удался")
        if code_paths:
            _recovery_exit(conn, task_id, f"кодовая ветка несёт правку "
                           f"{', '.join(code_paths)} (голова {code_head}), "
                           f"но {failure}")
        if refusal:
            _refuse(conn, task_id, "пустой коммит правки", [refusal])
        sys.exit(f"[{task_id}] amend-tests: {failure} — ничего не записано")
    store.update_task(conn, task_id, tests_locked_sha=new_locked)

    detail = (f"старый sha={old_locked}, новый sha={new_locked}, "
              f"основание: {reason}{_removed_note(task_id, removed)}\n"
              f"долгоживущие файлы: "
              f"{', '.join(long_changed) or 'без правки'}, голова кодовой "
              f"ветки {code_head}\n"
              + (f"общие файлы: {', '.join(shared.changed)}\n"
                 if shared and shared.changed else "")
              + f"приёмочные тесты: {_run_summary(tail)}"
              + (_functions_note(functions, new_functions)
                 if new_functions is not None else "")
              + _shared_note(shared))
    _print_shared(shared)
    _record_amend(conn, task_id, detail,
                  f"[{task_id}] {AMEND_ACTION}: {old_locked} -> {new_locked} "
                  f"(ветка {artifact_branch.branch_name(task_id)}, кодовая "
                  f"ветка {t['branch']} -> {code_head})")
    _drop_fixed_task_dir(task_id, wt_path)


def _record_amend(conn, task_id: str, detail: str, line: str) -> None:
    """Ровно одно событие `AMEND_ACTION` на успешный вызов любого режима,
    сколько бы веток он ни изменил (SPEC 01M3NSZ4YWZW9SD5Y6H62ATGRV,
    требование 3), и алерт окна ADR-0012.

    Правка планки — запись пульта в ссылку документов по команде
    Оператора: документы перефиксируются (`store.record_fixation`,
    ADR-0021 п.3), иначе следующая сверка фиксации увидела бы её
    расхождением."""
    store.journal(conn, task_id, "operator", AMEND_ACTION, detail)
    store.record_fixation(conn, task_id)
    print(line)

    window_ids = _locked_window_task_ids(conn)
    count = _amend_events_in_window(conn, window_ids)
    if count > WINDOW_THRESHOLD:
        message = (
            f"планка девальвируется: {count} правок планки в скользящем "
            f"окне последних {len(window_ids)} задач(и), дошедших до "
            f"фиксации лока (порог — больше {WINDOW_THRESHOLD})")
        alerts.raise_alert(conn, None, "threshold", DEVALUATION_ALERT_SOURCE,
                           message)
        print(f"[{task_id}] ВНИМАНИЕ: {message}")


def _branch_tests_snapshot(rev: str, rel_tests_dir: str,
                           task_id: str) -> dict[str, str] | None:
    """{путь: текст} `rel_tests_dir` на git-ревизии `rev` — `rev` может
    быть именем ветки ИЛИ голым sha, `gitcmd.ls_tree_files`/`gitcmd.show`
    принимают любую git-ревизию одинаково (тот же приём, каким
    `fsm_advance._zones_gate` уже сравнивает дерево на разных точках
    истории). `None` — git не ответил на любой из двух вызовов.
    Чтение — в репозитории задачи (`artifact_branch`, ADR-0021 п.3)."""
    paths = artifact_branch.ls_tree(task_id, rev, rel_tests_dir)
    if paths is None:
        return None
    files = {}
    for rel in paths:
        text, _reason = artifact_branch.show(task_id, rev, rel)
        if text is None:
            return None
        files[rel] = text
    return files


def _branch_traceability_errors(task_id: str, rev: str,
                                tests_snapshot: dict[str, str],
                                extra_sources: list[str] = (),
                                rule=None, *, manual=None) -> list[str] | None:
    """Ошибки трассируемости AC (SPEC требование 2, AC-3) по SPEC.md и
    `acceptance_tests/` ГОЛОВЫ артефактной ветки — тем же ядром, что
    рабочая копия использует через `guard.acceptance_traceability_errors`
    (`guard.scan_ac_content`/`guard.traceability_errors_from_content`,
    тот же приём, каким `orchestrator/fsm.py::_tests_writing_ac_state`
    уже читает трассируемость с чужой ветки, SPEC T031), но без диска:
    `tests_snapshot` — уже прочитанный `_branch_tests_snapshot` того же
    `rev` (переиспользован вызывающим кодом, второй обход дерева не
    нужен). Только `test_*.py` (SPEC T081, тот же фильтр, что `guard.
    scan_acceptance_tests` применяет для рабочей копии) — вспомогательный
    файл каталога (например `_sandbox.py`) не должен читаться как
    настоящая AC-разметка. `None` — git не ответил на SPEC.md.

    `extra_sources` — тексты долгоживущих файлов задачи с головы кодовой
    ветки: их методы `test_ac<n>_…` покрывают критерии наравне с планкой
    (тот же контракт, что у `guard.acceptance_traceability_errors`).

    `rule` не по умолчанию — тестовые файлы планки по правилу (SPEC
    01M59KMPG2ZMK10V556VZVQD65, требование 7)."""
    spec_text, _reason = artifact_branch.show(task_id, rev,
                                              f"tasks/{task_id}/SPEC.md")
    if spec_text is None:
        return None
    meta = yamlmini.frontmatter(spec_text) or {}
    if rule is None or rule.is_default:
        sources = [text for rel, text in tests_snapshot.items()
                   if Path(rel).name.startswith("test_")]
    else:
        prefix = f"tasks/{task_id}/acceptance_tests/"
        sources = [(rel, text) for rel, text in tests_snapshot.items()
                   if rel.startswith(prefix) and rule.is_test(rel[len(prefix):])]
    tested, markers = guard.scan_ac_content(sources + list(extra_sources),
                                            rule=rule)
    markers = {**(manual or {}), **markers}
    return guard.traceability_errors_from_content(spec_text, meta, tested,
                                                   markers, rule=rule)


def _cmd_amend_tests_from_branch(conn, task_id: str, reason: str | None, *,
                                 accept_module_code: bool = False) -> None:
    """`amend-tests <id> --reason "<основание>" --from-branch` (SPEC
    01M287TPG0HAVXS8CHBCY679WN, требование 3): источник правки —
    расхождение содержимого `acceptance_tests/` МЕЖДУ `tests_locked_sha`
    и головой артефактной ветки, не worktree (AC-7/AC-8). Содержимое уже
    закоммичено на ветке (например автокоммитом шага роли, минуя
    `amend-tests`, — SPEC «Контекст») — новый коммит здесь не нужен,
    команда только сдвигает `tests_locked_sha` на уже существующий sha
    головы.

    Задача с непустым перечнем лока (SPEC 01M3NSZ4YWZW9SD5Y6H62ATGRV,
    требование 2): правка — и расхождение долгоживущих файлов головы
    кодовой ветки с перечнем лока (путь восстановления после сбоя между
    записями worktree-режима). Перечень нового лока — всегда пересчёт по
    голове кодовой ветки: не совпадающий с ним перечень головы ветки
    документов заменяется коммитом пересчитанного.

    Голова, сдвинутая мимо пульта, лок не получает: правку планки ролью
    узаконивает не эта команда, а `approve <id> <sha>`.

    Задача с общими файлами (SPEC 01M8RVD3ATST7NS041NSE3WMXF) — на обеих
    формах лока: расхождение общего файла головы кодовой ветки с локом
    (функции задачи, добавленные функции, код вне функций) — тоже правка;
    его проверки идут вне условия расхождения долгоживущих файлов."""
    _refuse_awaiting_human(conn, task_id)
    _refuse_in_flight(conn, task_id)
    profile = _profile_or_exit(conn, task_id)
    rule = _plank_rule_or_exit(conn, task_id)
    fixation.stop_on_ref_drift(conn, task_id, "operator", "amend-tests")
    t = store.get_task(conn, task_id)

    if not (reason or "").strip():
        sys.exit(f"[{task_id}] amend-tests: отказ — основание (--reason) "
                 f"пустое, правка планки требует непустой причины")

    old_locked = t["tests_locked_sha"]
    if not old_locked:
        sys.exit(f"[{task_id}] amend-tests: отказ — задача ещё не проходила "
                 f"фиксацию лока приёмочных тестов (tests_locked_sha пуст) "
                 f"— сверять правку не с чем")

    branch = artifact_branch.branch_name(task_id)
    rel_tests_dir = f"tasks/{task_id}/acceptance_tests"

    new_sha = artifact_branch.ref_head(task_id)
    if not new_sha:
        sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                 f"голову артефактной ветки {branch}")

    old_snapshot = _branch_tests_snapshot(old_locked, rel_tests_dir, task_id)
    new_snapshot = _branch_tests_snapshot(new_sha, rel_tests_dir, task_id)
    if old_snapshot is None or new_snapshot is None:
        sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                 f"содержимое {rel_tests_dir}/")

    # Долгоживущие файлы (SPEC 01M3NSZ4YWZW9SD5Y6H62ATGRV, требование 2):
    # расхождение головы кодовой ветки с перечнем лока — тоже правка, а
    # перечень на голове ветки документов в сравнение планки не входит:
    # его в новый лок всё равно пишет эта команда, пересчётом.
    manifest, manifest_reason = _lock_manifest(conn, task_id, t)
    if manifest is None:
        sys.exit(f"[{task_id}] amend-tests: отказ — перечень долгоживущих "
                 f"файлов лока не прочитан: {manifest_reason}")
    manifest_rel = acceptance_gates.long_lived_manifest_rel(task_id)
    # Перечень функций на голове ветки документов в сравнение планки не
    # входит и заменяется пересчитанным — как перечень файлов (SPEC
    # 01M8Q3Y2VWRMR3QRSP3RKVEBE4, требование 6), в обеих ветках ниже.
    functions = _lock_functions(conn, task_id, t)
    _refuse_foreign_functions_file(conn, task_id, functions, new_snapshot)
    functions_rel = acceptance_gates.long_lived_functions_manifest_rel(task_id)
    module_rel = module_code.module_code_manifest_rel(task_id)
    own_rels = ({functions_rel, module_rel} if functions is not None
                else set())
    shared = _shared_paths(conn, task_id, functions, manifest)
    head_files: dict[str, str] = {}
    head_digests: dict[str, str] = {}
    code_head = ""
    if manifest:
        code = _code_head_long_lived(t["branch"], task_id, profile)
        digests = _head_digests(code[0], task_id, profile) if code else None
        if code is None or digests is None:
            sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                     f"долгоживущие файлы головы кодовой ветки {t['branch']}")
        (code_head, head_files), head_digests = code, digests
        own_rels.add(manifest_rel)
    old_plank = {p: v for p, v in old_snapshot.items() if p not in own_rels}
    new_plank = {p: v for p, v in new_snapshot.items() if p not in own_rels}
    long_diverged = sorted(p for p in set(manifest) | set(head_digests)
                           if manifest.get(p) != head_digests.get(p))
    review = None
    if shared:
        if not code_head:
            code_head = gitcmd.branch_head_sha(
                t["branch"], repo=workspace.task_repo(task_id))
        if not code_head:
            sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                     f"голову {t['branch']}")
        review = _review_shared(conn, t, task_id, functions, shared, code_head,
                                wt_path=None,
                                accept_module_code=accept_module_code)
    shared_diverged = review is not None and review.diverged

    if old_plank == new_plank and not long_diverged and not shared_diverged:
        sys.exit(f"[{task_id}] amend-tests: отказ — нет расхождения в "
                 f"{rel_tests_dir}/ между {old_locked} и головой ветки "
                 f"{branch}" + (f" и долгоживущих файлов головы "
                                f"{t['branch']} с перечнем лока"
                                if manifest else ""))
    # Пересчёт перечня функций — до любой записи и до отправки головы
    # кодовой ветки в origin: неразбираемый файл задачи — отказ с путём.
    new_functions = None
    if functions is not None:
        new_functions, functions_reason = acceptance_gates.head_function_digests(
            code_head, head_digests, workspace.task_repo(task_id))
        if new_functions is None:
            _refuse(conn, task_id, "перечень функций по голове кодовой ветки",
                    [functions_reason])
        if review is not None:
            new_functions.update(review.functions)

    # AC-3: трассируемость AC по содержимому ГОЛОВЫ ветки — до сдвига
    # tests_locked_sha (копилка 11.09, тот же путь мимо проверки, что и
    # у worktree-пути AC-1).
    # Функции задачи общих файлов — тот же источник текста, что в форме из
    # рабочей копии (SPEC 01M8RVD3ATST7NS041NSE3WMXF, требование 5).
    manual, manual_errors = _command_manual_markers(
        t, task_id, new_snapshot, rule, files=head_files, shared=review,
        manifest=manifest, functions=functions, locked=old_snapshot,
        reference=new_snapshot, from_branch=True)
    trace_errors = _branch_traceability_errors(
        task_id, new_sha, new_snapshot,
        _trace_sources(head_files, rule) + (review.trace if review else []),
        rule, manual=manual)
    if trace_errors is None:
        sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                 f"tasks/{task_id}/SPEC.md")
    trace_errors = manual_errors + trace_errors
    if trace_errors:
        _refuse_traceability(conn, task_id, trace_errors)
    plank_files = _test_files(new_snapshot)
    by_rule = _by_rule(rule) and profile is not None
    if by_rule:
        rule_files = _snapshot_plank_files(new_snapshot, rel_tests_dir, rule)
        group_errors = _rule_plank_errors(task_id, rule_files, rule, profile)
    else:
        group_errors = _group_line_errors(t, rel_tests_dir, plank_files)
        if manifest:
            group_errors += guard.long_lived_plank_errors(
                plank_files, task_id, profile.long_lived_dir,
                profile.long_lived_name)
        group_errors += _plank_lint_errors(
            task_id, plank_files, _plank_lint_base(task_id, old_snapshot))
    if group_errors:
        _refuse_group_lines(conn, task_id, group_errors)
    long_rule = (project_profile.long_lived_rule(workspace.task_target(task_id),
                                                 profile)
                 if by_rule and manifest else None)
    # Залоченные тексты (база линта детерминизма) — по голове кодовой ветки,
    # как и проверяемые файлы.
    checked = bool(manifest) and (long_rule is not None or bool(long_diverged))
    locked_texts = (_locked_long_lived_texts(task_id, code_head, head_files,
                                             head_digests, manifest)
                    if checked else {})
    if long_rule is not None:
        # Статические проверки долгоживущих файлов с меткой — при каждом
        # вызове, и без расхождения с перечнем лока (перенос 7): правка
        # одного `.md` не проводит мимо них неизменённый файл.
        deleted = {rel: _deleted_file_text(code_head, rel,
                                             workspace.task_repo(task_id))
                   for rel in manifest if rel not in head_files}
        errors = _labelled_long_lived_errors(task_id, head_files, deleted,
                                             rule_files, long_rule, profile,
                                             lint_base=locked_texts)
        if errors:
            _refuse(conn, task_id, "долгоживущие файлы tests/", errors)
    if review is not None:
        # Незакоммиченная правка общего файла — отказ и без расхождения
        # долгоживущих файлов: прогон проверил бы её, а не голову ветки.
        _refuse_dirty_shared(task_id, t, shared)
    if long_diverged or shared_diverged:
        nodes = review.nodes if shared_diverged else {}
        if nodes and long_diverged and long_rule is None:
            # Статические проверки — только по долгоживущим файлам, узлы
            # общих файлов идут лишь в сбор и прогон.
            _refuse_code_head_static(conn, task_id, code_head, head_files,
                                     manifest, plank_files, profile,
                                     locked_texts)
        _check_code_head_long_lived(
            conn, t, task_id, branch, code_head, {**head_files, **nodes},
            manifest, plank_files, profile, rule,
            static=long_rule is None and not nodes,
            lint_base=locked_texts)
        _push_code_head(conn, t, task_id)

    recomputed: dict[str, str] = {}
    if manifest:
        recomputed[manifest_rel] = guard.render_long_lived_manifest(head_digests)
    if new_functions is not None:
        recomputed[functions_rel] = guard.render_long_lived_functions_manifest(
            new_functions)
    recomputed.update(_shared_docs_files(task_id, review))
    stale = {rel: text for rel, text in recomputed.items()
             if new_snapshot.get(rel) != text}
    if stale:
        new_sha = artifact_branch.commit_files(
            task_id, stale,
            f"{task_id}: перечень долгоживущих тестов по голове кодовой "
            f"ветки {code_head or t['branch']} — {reason}")
        if not new_sha:
            sys.exit(f"[{task_id}] amend-tests: коммит перечня в ветку "
                     f"документов не удался — ничего не записано")

    changed_files = sorted(
        p for p in set(old_plank) | set(new_plank)
        if old_plank.get(p) != new_plank.get(p)) + long_diverged
    if shared_diverged:
        changed_files += shared

    store.update_task(conn, task_id, tests_locked_sha=new_sha)

    detail = (f"старый sha={old_locked}, новый sha={new_sha}, "
             f"основание: {reason}\nотличаются файлы: "
             f"{', '.join(changed_files)}"
             + (_functions_note(functions, new_functions)
                if new_functions is not None else "")
             + _shared_note(review))
    _print_shared(review)
    _record_amend(conn, task_id, detail,
                  f"[{task_id}] {AMEND_ACTION}: {old_locked} -> {new_sha} "
                  f"(ветка {branch}, источник — голова артефактной ветки)")


def _check_code_head_long_lived(conn, t, task_id: str, docs_branch: str,
                                code_head: str, head_files: dict[str, str],
                                manifest: dict[str, str],
                                plank_files: list[tuple[str, str]],
                                profile=None, rule=None,
                                static: bool = True,
                                lint_base: dict[str, str] | None = None
                                ) -> None:
    """Проверки требования 1 по долгоживущим файлам головы кодовой ветки
    для `--from-branch` (SPEC 01M3NSZ4YWZW9SD5Y6H62ATGRV, требование 2):
    статические — по текстам из git; сухой сбор и прогон — в worktree
    задачи, куда планка материализуется с головы ветки документов, как на
    `in_dev -> verifying`. Незакоммиченная правка долгоживущих путей в
    worktree — отказ: прогон проверил бы её, а не голову ветки.

    `static=False` — статические проверки файлов с меткой вызывающий уже
    выполнил (`_labelled_long_lived_errors`), здесь — только сбор и
    прогон. `lint_base` — залоченные тексты долгоживущих файлов для линта
    детерминизма (`_locked_long_lived_texts`)."""
    profile = profile or _task_profile(task_id)
    if static:
        _refuse_code_head_static(conn, task_id, code_head, head_files,
                                 manifest, plank_files, profile, lint_base)
    wt_path, error = workspace.ensure(task_id, t["branch"])
    if error is not None:
        sys.exit(f"[{task_id}] amend-tests: отказ — worktree не готов: {error}")
    changed = _worktree_changed_paths(wt_path)
    if changed is None:
        sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                 f"статус worktree {wt_path}")
    dirty = sorted(p for p in changed if profile.is_long_lived(task_id, p))
    if dirty:
        sys.exit(f"[{task_id}] amend-tests: отказ — в worktree незакоммиченная "
                 f"правка {', '.join(dirty)}; --from-branch проверяет голову "
                 f"кодовой ветки — закоммить правку или верни файлы как были")
    with acceptance.plank_in_code_copy(task_id, docs_branch, wt_path) as acc_tdir:
        _collect_and_run(conn, task_id, acc_tdir, wt_path, head_files,
                         plank_files, rule)


def _refuse_code_head_static(conn, task_id: str, code_head: str,
                             head_files: dict[str, str],
                             manifest: dict[str, str],
                             plank_files: list[tuple[str, str]], profile,
                             lint_base: dict[str, str] | None) -> None:
    """Статические проверки долгоживущих файлов головы кодовой ветки для
    `--from-branch` — отказ до записей."""
    deleted = {rel: _deleted_file_text(code_head, rel,
                                         workspace.task_repo(task_id))
               for rel in manifest if rel not in head_files}
    errors = _long_lived_errors(task_id, head_files, deleted,
                                [text for _rel, text in plank_files],
                                profile, lint_base=lint_base)
    if errors:
        _refuse(conn, task_id, "долгоживущие файлы tests/", errors)


def _refuse_dirty_shared(task_id: str, t, shared: list[str]) -> None:
    """Незакоммиченная правка общего файла задачи в worktree при
    `--from-branch` — тот же отказ, что у долгоживущих файлов
    (`_check_code_head_long_lived`; SPEC 01M8RVD3ATST7NS041NSE3WMXF,
    требование 5)."""
    wt_path, error = workspace.ensure(task_id, t["branch"])
    if error is not None:
        sys.exit(f"[{task_id}] amend-tests: отказ — worktree не готов: {error}")
    changed = _worktree_changed_paths(wt_path)
    if changed is None:
        sys.exit(f"[{task_id}] amend-tests: отказ — git не ответил на "
                 f"статус worktree {wt_path}")
    dirty = sorted(p for p in changed if p in shared)
    if dirty:
        sys.exit(f"[{task_id}] amend-tests: отказ — в worktree незакоммиченная "
                 f"правка {', '.join(dirty)}; --from-branch проверяет голову "
                 f"кодовой ветки — закоммить правку или верни файлы как были")
