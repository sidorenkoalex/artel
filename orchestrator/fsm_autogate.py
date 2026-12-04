"""Автогейт acceptance по политике gates.yaml (ADR-0007, SPEC T066).
Перенесено из orchestrator/fsm.py без изменения поведения (T091,
декомпозиция диспетчеров fsm/runner). Условие «а» (планка и её
AC-пометки) переведено на чтение через источник артефактов задачи
(SPEC 01M1NBWWPJMHKJMYXRDCM0W0C5) — каталог `tasks/<id>/acceptance_tests/`
на диске рабочей копии после переноса артефактов в артефактную ветку
(A7) остаётся пустым, автогейт видел только это и не мог отличить
«планки нет» от «планка живёт в ветке».
"""
from pathlib import Path

from scripts import guard

from . import (acceptance, appendix_tree, artifact_branch, artifact_source,
              budget, ci, config, fixation, gates, gitcmd, models,
              project_profile, store, workspace, yamlmini)
from .advance_gates import acceptance as acceptance_gates

AUTOGATE_PASS_MESSAGE = "acceptance пройден автогейтом (политика gates.yaml)"

# Требование 1 (01M2B6K76EAFDF5X1B3Z9XK30Q): единственная точка входа
# задачи в acceptance (эта функция, зовётся ровно один раз из
# `fsm_advance._review_approved`) журналирует и печатает ОДНОЙ записью,
# что approve/автогейт проверят автоматически, а что остаётся сверить
# Оператору — вместо устаревшего протокола `docs/operator-gates.md`.
# `config.AUTO_STOP["acceptance"]` ссылается на это действие (требование
# 3, AC-6).
ACCEPTANCE_CHECKLIST_ACTION = "приёмка: что проверит approve"

# Требование 1 (AC-4/AC-8): планка без единого manual/skip/escalate
# критерия — ПОСЛЕДНЯЯ группа записи («остаётся человеку») заменяется
# целиком этой фразой, поведение автогейта (переход без Оператора) не
# меняется.
_ACCEPTANCE_AUTOPASS_NOTE = "автогейт пройдёт сам"

# Требование 3 (AC-3) — литеральный факт: дифф уже сверен с зонами
# гейтом `in_dev -> review` (`fsm_advance._zones_gate`), задолго до
# входа в acceptance — здесь только констатация для Оператора.
_ZONES_ALREADY_CHECKED_FACT = "дифф сверен с зонами — уже сделано гейтом"

# Класс отказа автогейта «окружение» (SPEC 01M5KBGF184B07SVXMD4R1NXXC):
# таймаут прогона и занятая машина — вина пульта, качество задачи ими не
# оценено. Отказ этого класса получает вторую запись журнала и строку
# подсказки; первая запись и поведение гейта остаются прежними.
ENV_REFUSAL_CLASS = "окружение"
AUTOGATE_ENV_REFUSAL_ACTION = "автогейт acceptance: отказ окружения"

# Начало текста `acceptance._full_suite_timeout_note` до числа секунд —
# число и источник предела меняются, начало нет; сверку с производителем
# держит tests/test_fsm_autogate_env_refusal.py.
_TIMEOUT_NOTE_START = "прогон полного набора tests/ превысил "


_TESTS_WRITING_ENTRY_ACTION = "state -> tests_writing"


def green_birth_stop_reason(conn, task_id: str) -> str | None:
    """Причина остановки автогейта (SPEC 01M8W8RT0K7WCHN46FJC6WQEMT,
    требование 6; ADR-0033 п.14, А7в): последняя после последнего входа в
    `tests_writing` запись гейта честного FAIL_TO_PASS о засчитанных
    зелёными долгоживущих тестах несёт узлы — приёмку решает Оператор с
    прогоном мутаций. Запись «нет» или её отсутствие — `None`."""
    # Отложенный импорт: модуль гейта тянет цепочку, ведущую обратно в
    # переходы FSM, которые импортируют этот модуль.
    from .advance_gates import tests_writing
    detail = None
    for row in store.task_steps(conn, task_id):
        if row["action"] == _TESTS_WRITING_ENTRY_ACTION:
            detail = None
        elif row["action"] == tests_writing.GREEN_LONG_LIVED_COUNTED_ACTION:
            detail = row["detail"] or ""
    if not detail or detail == tests_writing.GREEN_LONG_LIVED_NONE:
        return None
    return (f"{models.AUTOGATE_REFUSAL_PREFIX}тесты засчитаны зелёным с "
            f"рождения — нужна приёмка с прогоном мутаций: {detail}")


def _green_birth_stop(task_id: str) -> str | None:
    """`green_birth_stop_reason` по журналу БД пульта, не по `conn`
    вызывающего — тот же приём, что `_plank_rule`; БД нет или она
    непригодна — нет и журнала задачи."""
    if not store.db_usable():
        return None
    return green_birth_stop_reason(store.db(), task_id)


def autogate_refusal_class(reason: str) -> str | None:
    """Вид отказа класса «окружение» (`acceptance.FULL_SUITE_TIMEOUT` —
    «таймаут прогона», «машина занята») по причине отказа автогейта;
    `None` — отказ другого класса. «прогон не начат» без «: машина
    занята» (файлы БД пульта в дереве прогона) — не окружение: там
    чинится дерево, а не ожидается машина."""
    if reason.startswith(models.AUTOGATE_REFUSAL_PREFIX):
        reason = reason[len(models.AUTOGATE_REFUSAL_PREFIX):]
    reason = " ".join(reason.split())
    if reason.startswith(_TIMEOUT_NOTE_START):
        return acceptance.FULL_SUITE_TIMEOUT
    if reason.startswith(f"{acceptance.FULL_SUITE_NOT_STARTED}: машина занята"):
        return "машина занята"
    return None


def acceptance_checklist_measurement(reports: list[str]) -> str:
    """Последний замер для записи о приёмке."""
    return reports[-1] if reports else ""


def _acceptance_pull_merge_commits(branch: str, repo: Path) -> list[str]:
    """Требование 3/AC-3: «родители подтяжек» — merge-коммиты main в
    кодовую ветку задачи за её жизнь. В этой системе единственный вид
    merge-коммита на кодовой ветке задачи — автослияние подтяжки main
    (docstring `orchestrator/fsm_advance.py::_PULL_MAIN_COMMIT_INFIX`:
    «единственный вид коммита на кодовой ветке, не являющийся работой
    developer'а») — сам факт `--merges` уже и есть искомый список, без
    текстового фильтра по сообщению коммита (который распознавал бы
    только автослияние настоящего пульта, но не любой ручной `git merge
    --no-ff main` — а оба случая одинаково остаются подтяжкой main,
    которую Оператору полезно увидеть на приёмке).

    Полный sha (`%H`), не сокращённый: длина сокращения git выбирает
    сама и не гарантирует конкретное число знаков — печать обязана
    называть значение, однозначно узнаваемое Оператором в `git log`
    независимо от этого выбора.

    Пустой список — merge-коммитов не было (легитимно, требование 3:
    «если такие были») либо git не ответил: оба случая означают одно и
    то же для печати — эту строку факта просто не включать.

    `repo` (ADR-0021 п.1-2) — клон проекта задачи, в котором живёт
    `branch`."""
    res = gitcmd.in_repo(repo, "log", "--merges", "--format=%H", branch)
    if res is None or res.returncode != 0:
        return []
    return [line for line in res.stdout.splitlines() if line.strip()]


def _plank_sources(task_id: str, branch: str, *, conn=None, t=None,
                   rule=None, strict: bool = False
                   ) -> tuple[list, bool, str | None]:
    """Тексты разовой и долгоживущей планки, наличие файлов и ошибка чтения.

    Перечень берётся из дерева лока тем же узлом, что прогон планки на
    переходе `in_dev`; содержимое долгоживущих файлов — из кодовой ветки,
    а не из незакоммиченного рабочего дерева.

    `rule` не по умолчанию (SPEC 01M59KMPG2ZMK10V556VZVQD65, требование 8)
    — файлы планки по правилу: тестовые — парами (путь, текст) для
    `guard.scan_ac_content(…, rule=…)`; долгоживущие — текстом, как прежде.

    `strict` (SPEC 01M8Y1F3H4E1WSP8RGMMP0NA8V, требование 1) — чтение
    закрыто на отказ: неответ `ls_tree` и непрочитанный файл планки — ошибка
    чтения, а не пустой перечень и не пропуск файла. Прочие вызывающие
    `strict` не передают, и для них поведение прежнее.
    """
    tests_rel = f"tasks/{task_id}/acceptance_tests"
    listed = artifact_branch.ls_tree(task_id, branch, tests_rel)
    if listed is None:
        if strict:
            return [], False, (f"перечень файлов {tests_rel} ветки {branch} "
                               f"не прочитан")
        listed = []
    by_rule = rule is not None and not rule.is_default
    if by_rule:
        py_paths = [p for p in listed if rule.owns(p[len(tests_rel) + 1:])]
    else:
        py_paths = [p for p in listed
                    if p.endswith(".py")]
    sources = []
    unread = []
    for path in py_paths:
        if by_rule and not rule.is_test(path[len(tests_rel) + 1:]):
            continue
        text, _ = artifact_branch.show(task_id, branch, path)
        if text is not None:
            sources.append((path, text) if by_rule else text)
        else:
            unread.append(path)
    if strict and unread:
        return sources, bool(py_paths), (f"файлы планки ветки {branch} не "
                                         f"прочитаны: {', '.join(unread)}")

    if (t is None or "tests_locked_sha" not in t.keys()
            or not t["tests_locked_sha"]):
        return sources, bool(py_paths), None
    # Тексты долгоживущих тестов — файлы перечня целиком и функции общих
    # файлов только своими строками (SPEC 01M8RMM649BJKFCAQ894XBYFW5,
    # требование 5): пометки чужих функций файла приёмку задачи не держат.
    pairs, reason = acceptance_gates.long_lived_texts(
        task_id, t, store.task_target(conn, task_id))
    if pairs is None:
        return sources, bool(py_paths), reason
    sources.extend(text for _target, text in pairs)
    return sources, bool(py_paths or pairs), None


def _acceptance_manual_criteria(task_id: str, branch: str, *, conn=None,
                                t=None) -> list[str]:
    """Требование 3/AC-3, вычислено требованием 2/AC-5 через
    `guard.scan_ac_content` целиком (не через `_autogate_conditions`,
    чьё короткое замыкание на первом отказе не даёт увидеть остальные
    критерии планки, docstring `_autogate_conditions`) — каждый
    manual/skip/escalate критерий планки, номером AC и первой строкой
    его пометки. Критерий `ci` не входит (требование 3: он не остаётся
    человеку — уже автоматика, `_autogate_conditions` условие «а»).

    Чтение планки — тем же общим сборщиком, что и условие «а»: все
    разовые `*.py` из артефактной ветки и записи перечня из кодовой."""
    rule = _plank_rule(task_id)
    sources, _, error = _plank_sources(task_id, branch, conn=conn, t=t,
                                       rule=rule)
    _, markers = guard.scan_ac_content(sources, rule=rule)
    items = [f"AC-{n}: {kind}" + (f" — {reason}" if reason else "")
             for n, (kind, reason) in sorted(markers.items())
             if kind in ("manual", "skip", "escalate")]
    if error is not None:
        items.append(error)
    return items


def acceptance_manual_numbers(conn, task_id: str,
                              t) -> tuple[list[int], str | None]:
    """(отсортированные номера manual-критериев планки, причина, по которой
    планку не удалось прочитать полностью) — для проверки отметок
    `manual-check` (SPEC 01M8Y1F3H4E1WSP8RGMMP0NA8V, требование 1).

    Чтение — тем же путём, что условие «а» автогейта, но закрыто на отказ:
    непрочитанный SPEC.md, неответ git, непрочитанный файл и пустая планка
    дают причину, а не «manual-критериев нет». Законно пустая планка — тот
    же предикат `guard.requires_ac_markup`, что держат подтяжка main и
    гейт SPEC: `([], None)` без чтения планки."""
    rule = _plank_rule(task_id)
    if rule.refusal:
        return [], rule.refusal
    branch, _ = artifact_source.resolve(conn, task_id)
    spec_rel = f"tasks/{task_id}/SPEC.md"
    spec_text, why = artifact_branch.show(task_id, branch, spec_rel)
    if spec_text is None:
        return [], f"{spec_rel} не прочитан из ветки {branch}: {why}"
    if not guard.requires_ac_markup(yamlmini.frontmatter(spec_text) or {}):
        return [], None
    by_rule = None if rule.is_default else rule
    sources, has_files, error = _plank_sources(
        task_id, branch, conn=conn, t=t, rule=by_rule, strict=True)
    _, markers = guard.scan_ac_content(sources, rule=by_rule)
    numbers = sorted(n for n, (kind, _) in markers.items() if kind == "manual")
    if error is not None and not error.strip():
        error = "тексты долгоживущих тестов не прочитаны"
    elif error is None and not has_files:
        error = (f"каталог приёмочных тестов пуст или отсутствует (ветка "
                 f"{branch})")
    return numbers, error


def _acceptance_checklist_detail(conn, task_id: str, t, iteration: int) -> str:
    """Содержимое единой записи «приёмка: что проверит approve»
    (требования 1-3, AC-1..AC-4): группа «а» — что approve/автогейт
    исполняют автоматически (AC-2); группа «уже проверено» — проверки,
    место которых не `approve`; группа «б» — что остаётся Оператору
    (AC-3), либо, если у планки нет ни одного manual/skip/escalate
    критерия, литеральная фраза «автогейт пройдёт сам» вместо всей группы
    целиком (AC-4).

    Состав группы «а» приведён в соответствие с фактом (SPEC
    01M3FQ3JVC3DGGM33XCX8TC7ME, требование 9): `approve` в `acceptance`
    гоняет полный набор tests/ в worktree и сверяет свежесть кодовой
    ветки — и только это. Прогон планки приёмочных тестов гонялся раньше,
    на переходе `review -> verifying` (`fsm_advance.review`), а потолок
    бюджета проверяет `budget.budget_block` на старте шага роли — оба
    названы там, где проверяются, а не там, где о них удобно упомянуть:
    до этой правки запись обещала четыре автоматические проверки
    `approve`, а делал он одну (26.09 красный полный набор прошёл приёмку
    молча).

    Группа «а» стоит ПЕРВОЙ, до разделителя ` | `: запись читают сверху,
    и первым Оператору нужно то, что случится по его команде, а не
    история проверок.

    Источник планки (артефактная ветка + sha) — те же
    `artifact_source.resolve`/`gitcmd.branch_head_sha`, что несёт
    условие «а» `_autogate_conditions` (требование 2/AC-5) — значение
    не может разойтись с тем, что реально видит автогейт. Подтяжки/
    свежесть — про КОДОВУЮ ветку `t["branch"]`, отдельно от
    артефактной, тем же разделением, что и остальной модуль.
    """
    artifact_branch_name, _ = artifact_source.resolve(conn, task_id)
    artifact_sha = artifact_branch.rev_sha(task_id, artifact_branch_name)
    group_a = (
        "полный набор tests/ в worktree ветки задачи; "
        f"свежесть кодовой ветки против origin/{config.MAIN_BRANCH}"
    )
    already_checked = (
        f"прогон планки приёмочных тестов — на переходе review -> "
        f"verifying (источник: артефактная ветка {artifact_branch_name}, "
        f"sha {artifact_sha}); "
        f"потолок бюджета задачи (${t['budget_usd'] or 0.0:.2f}) — "
        f"budget.budget_block на старте шага роли"
    )
    header = (f"автоматически при approve: {group_a} | уже проверено: "
              f"{already_checked}")
    manual_items = _acceptance_manual_criteria(
        task_id, artifact_branch_name, conn=conn, t=t)
    if not manual_items:
        return f"{header} | {_ACCEPTANCE_AUTOPASS_NOTE}"
    group_b_items = list(manual_items)
    group_b_items.append(_ZONES_ALREADY_CHECKED_FACT)
    merges = _acceptance_pull_merge_commits(
        t["branch"], workspace.task_repo(task_id))
    if merges:
        group_b_items.append(f"родители подтяжек: {'; '.join(merges)}")
    group_b_items.append(f"вердикт ревью: tasks/{task_id}/REVIEW.md, "
                         f"итерация {iteration}")
    return f"{header} | остаётся человеку: {'; '.join(group_b_items)}"


def _log_acceptance_checklist(conn, task_id: str, t, iteration: int) -> None:
    """Журналирует и печатает `_acceptance_checklist_detail` (AC-1) —
    одна и та же запись, независимо от исхода `_autogate_conditions`
    (эта задача не меняет, что и как автогейт проверяет — только
    сообщает об этом заранее)."""
    detail = _acceptance_checklist_detail(conn, task_id, t, iteration)
    measurement = ""
    if "tests_locked_sha" in t.keys() and t["tests_locked_sha"]:
        measurement = acceptance_checklist_measurement(
            acceptance.long_lived_file_reports(store.task_steps(conn, task_id)))
    if measurement:
        before_last, separator, last = detail.rpartition(" | ")
        summary = measurement.replace("\n", "; ")
        detail = (f"{before_last}{separator}время долгоживущих файлов "
                  f"последнего прогона: {summary} | {last}")
    store.journal(conn, task_id, "fsm", ACCEPTANCE_CHECKLIST_ACTION, detail)
    print(f"[{task_id}] {ACCEPTANCE_CHECKLIST_ACTION}")
    print(f"  {detail}")


def _plank_rule(task_id: str):
    """Правило планки проекта задачи (SPEC 01M59KMPG2ZMK10V556VZVQD65,
    требование 2); при отказе построения — умолчание с причиной. Проект —
    по БД пульта (`workspace.task_target`), не по `conn` вызывающего."""
    return project_profile.plank_rule(workspace.task_target(task_id))


def _plank_rule_refusal(rule, t) -> str | None:
    """Причина fail-closed автогейта по правилу планки (требование 8): при
    отказе построения правила — его причина. Правило не по умолчанию
    снимает отказ только у задачи в границе гейта исходов — той же, что у
    его ядра (`outcome_integrity._bounds`: профиль в `in_outcome_bounds`,
    не канарейка; SPEC 01M5J0JYW3GZSSHHK3TYCYTQ3J, требование 10): там
    полный гейт исходов уже судил правки тестов. Вне границы — прежний
    отказ «до G3б», приёмку решает Оператор (SPEC
    01M5AQH8M2DKBV30NBY86J34A7, требование 8). `None` — условия идут
    дальше."""
    if rule.refusal:
        return f"автогейт: {rule.refusal}"
    if rule.is_default:
        return None
    # Отложенный импорт: гейт исходов тянет прогоны и выписки, которые
    # модулю автогейта нужны только здесь.
    from .advance_gates.outcome_integrity import _bounds, in_outcome_bounds
    target = t["target"] or config.DEFAULT_TARGET
    if project_profile.is_multi(target):
        # Запись из нескольких компонентов: граница — компонент задачи
        # (`for_task` по строке), не канарейка (SPEC
        # 01M5JGSAANR1NZYQD4FCSVE48Y, требование 2).
        if not t["is_canary"]:
            decision = project_profile.for_row(t)
            if decision.refusal:
                return f"автогейт: {decision.refusal}"
            if in_outcome_bounds(decision.profile):
                return None
    elif _bounds(t["is_canary"], t["target"]) is not None:
        return None
    names = ", ".join(rule.labelled_components())
    return (f"автогейт: прогон планки компонента {names} по правилу — до "
            f"гейта неослабления по исходам (G3б) не исполняется; приёмку "
            f"решает Оператор")


def _autogate_conditions(conn, task_id: str, t, acc_tdir: Path,
                         iteration: int) -> tuple[list[str], str | None]:
    """(выполненные условия, причина первого невыполненного).

    Короткое замыкание на первом несовпадении — SPEC требование 4 просит
    ОДНУ строку причины, не собранный список всех отказов сразу. Условие
    "б" (приёмочные тесты задачи зелёные) сюда не входит отдельной
    проверкой: к этой точке код уже гарантированно прошёл `acceptance.run`
    зелёным (иначе переход не добрался бы до состояния `acceptance`
    вообще) — только записывается в перечень как выполненное.

    Условие "а" читает разовые `*.py` из источника артефактов задачи
    (`artifact_source.resolve` + `gitcmd.ls_tree_files`/`gitcmd.show`,
    SPEC 01M1NBWWPJMHKJMYXRDCM0W0C5) и файлы перечня из кодовой ветки.
    Разбор AC-пометок — общее ядро `guard.scan_ac_content`.
    `acc_tdir` (диск рабочей копии) условия "а" больше не касается —
    параметр сохранён ради сигнатуры, которую использует остальной код
    функции (условия б/в/г/д, эта задача их не меняет) и вызывающий код.

    Пометка `ci` (01M1SHJTT0V516BWHYXWS50F3G) — отдельная от
    manual/skip категория: не блокирует автогейт самим фактом
    присутствия, а исполняется по зелёному CI ГОЛОВЫ КОДОВОЙ ветки
    задачи (`t["branch"]`, не той `branch` артефактов чуть выше) —
    `ci.verifying_status`, та же функция, что уже опрашивает
    `orchestrator/fsm_advance.py::verifying`.
    """
    ok: list[str] = []

    # Пробный период набора (SPEC 01M3YCHVVEK14SK8GT4R0H7M2C, требования
    # 1-2; ADR-0019 п.5): первые три настоящие задачи набора — ручной гейт
    # Оператора, дальше — общие условия. Первым условием: остальные
    # (полный набор tests/) решения не меняют, а прогон стоит минут.
    try:
        trial = models.set_trial_reason(conn, t)
    except models.ModelsError as exc:
        return ok, f"автогейт: {exc}"
    if trial is not None:
        return ok, f"автогейт: {trial}"
    green_birth = _green_birth_stop(task_id)
    if green_birth is not None:
        return ok, green_birth

    # Правило планки — до чтения планки: `.jsx`-планка иначе получила бы
    # прежнюю причину «каталог пуст» (SPEC 01M59KMPG2ZMK10V556VZVQD65,
    # требование 8).
    rule = _plank_rule(task_id)
    refusal = _plank_rule_refusal(rule, t)
    if refusal is not None:
        return ok, refusal
    # Правило не по умолчанию — пометки планки по правилу (`//` у файлов с
    # меткой); по умолчанию — прежние вызовы без правила.
    by_rule = None if rule.is_default else rule

    branch, _ = artifact_source.resolve(conn, task_id)
    branch_sha = artifact_branch.rev_sha(task_id, branch)
    source_note = f"источник планки: ветка {branch}, sha {branch_sha}"

    sources, has_files, error = _plank_sources(task_id, branch, conn=conn, t=t,
                                               rule=by_rule)
    if error is not None:
        return ok, f"автогейт: {error} ({source_note})"
    if not has_files:
        return ok, ("автогейт: каталог приёмочных тестов пуст или "
                    f"отсутствует ({source_note})")
    _, markers = guard.scan_ac_content(sources, rule=by_rule)
    manual_ns = sorted(n for n, (kind, _) in markers.items() if kind == "manual")
    skip_ns = sorted(n for n, (kind, _) in markers.items() if kind == "skip")
    if manual_ns:
        return ok, (f"автогейт: критерии manual — "
                    f"{', '.join(f'AC-{n}' for n in manual_ns)} "
                    f"({source_note})")
    if skip_ns:
        return ok, (f"автогейт: критерии skip — "
                    f"{', '.join(f'AC-{n}' for n in skip_ns)} "
                    f"({source_note})")
    # Пометка `ci` (01M1SHJTT0V516BWHYXWS50F3G, требования 2-3): не
    # manual/skip — отдельная категория (fail-closed: не смешивается со
    # списками выше). Исполнена, если CI ГОЛОВЫ КОДОВОЙ ветки задачи
    # (`t["branch"]`, не артефактной) зелёный — `ci.verifying_status`
    # сама берёт sha из головы этой ветки и спрашивает CI именно этого
    # sha, так что «sha головы обязан совпасть со sha, для которого CI
    # зелёный» (требование 2) — свойство самой этой функции, не
    # отдельная проверка здесь.
    ci_ns = sorted(n for n, (kind, _) in markers.items() if kind == "ci")
    if ci_ns:
        ci_kind, ci_note = ci.verifying_status(
            t["branch"], repo=workspace.task_repo(task_id))
        if ci_kind != ci.VERIFYING_GREEN:
            return ok, (f"автогейт: критерий ci не пройден — "
                        f"{', '.join(f'AC-{n}' for n in ci_ns)} "
                        f"({ci_note}; {source_note})")
        ok.append(f"критерии ci подтверждены зелёным CI кодовой ветки — "
                  f"{', '.join(f'AC-{n}' for n in ci_ns)} ({ci_note})")
    ok.append("каталог приёмочных тестов: 0 manual, 0 skip критериев")
    ok.append("приёмочные тесты задачи зелёные")
    ok.append(source_note)

    if config.CANARY_SKIP_FULL_SUITE:
        skip_reason = ("полный набор пропущен: канарейка проверяет конвейер, "
                       "код целевого sha проверяет CI main")
        store.journal(conn, task_id, "fsm", "полный набор пропущен", skip_reason)
        ok.append(skip_reason)
    else:
        wt_root = (workspace.path(task_id)
                  if workspace.on_task_branch(task_id, t["branch"]) is True
                  else None)
        if wt_root is None:
            return ok, ("автогейт: полный набор tests/ не проверен — worktree "
                        "задачи не заведён")
        # Разбор вывода прогона — общий узел `acceptance.full_suite` (SPEC
        # 01M3FQ3JVC3DGGM33XCX8TC7ME, требования 3-4): причина отказа
        # различает красный прогон, таймаут и отсутствие tests/ в worktree,
        # несёт имена упавших тестов с итоговой строкой pytest и путь к файлу
        # с полным выводом прогона. До этой задачи все три исхода писались
        # одной фразой «полный набор tests/ красный», а вывод отбрасывался —
        # 26.09 причину красноты восстанавливали по времени событий.
        #
        # Набор идёт на голове ветки с наложенными приложениями PLAN (SPEC
        # 01M46C776SZEMYPBQGPNJN1TXY): код задачи вправе краснеть без них, и
        # прогон рабочей копии судил бы не то дерево, что ляжет в main.
        with appendix_tree.suite_tree(conn, task_id, wt_root,
                                      branch=t["branch"]) as tree:
            if tree.root is None:
                return ok, f"автогейт: {tree.refusal}"
            run = acceptance.acceptance_suite(
                conn, tree.root, task_id, t["branch"],
                workspace.task_repo(task_id), actor="fsm")
        if not run.green:
            return ok, f"автогейт: {tree.mark(run.detail)}"
        ok.append(tree.mark((run.detail if acceptance.is_ci_result(run)
                            else "полный набор tests/ в worktree ветки зелёный")
                            + (f" — {run.digest}" if run.digest else "")
                            + (f" (лог прогона: {run.log_path})"
                               if run.log_path is not None else "")
                            + (f" — {run.detail}" if "использован повторно" in
                               run.detail else "")))

    if budget.budget_block(t) is not None:
        return ok, "автогейт: бюджет задачи исчерпан"
    ok.append(f"бюджет задачи не превышен (${t['spent_usd'] or 0.0:.2f} из "
              f"${t['budget_usd'] or 0.0:.2f})")

    ok.append(f"вердикт REVIEW approved текущей итерации ({iteration})")
    return ok, None


def _maybe_autogate_acceptance(conn, task_id: str, t, acc_tdir: Path,
                               iteration: int) -> None:
    """После входа в `acceptance` (с SPEC T079 — из `verifying`, раньше —
    напрямую из `review`) — попытка автогейта.

    Политика гейта acceptance не `auto` (включая неизвестное значение,
    отсутствие секции или нечитаемый `gates.yaml` — `gates.policy`
    вырождает всё это в `manual`) — функция не журналирует и не печатает
    НИЧЕГО: поведение обязано остаться байт-в-байт прежним (SPEC AC-5).

    Условие не выполнено — задача остаётся в `acceptance` (уже
    установлено вызывающим кодом) и ждёт Оператора; причина — одной
    строкой в журнале и в выводе (SPEC AC-4). Все условия выполнены —
    гейт проходится автогейтом: переход `acceptance -> merge_gate` тем
    же действием, `actor=autogate`, перечень условий в детали журнала
    (SPEC AC-1..AC-3).

    Сверка свежести ветки (T051) здесь намеренно не повторяется: между
    входом в `acceptance` (только что, этим же вызовом) и этим решением
    не проходит времени, в отличие от ручного approve после ожидания
    Оператора — второй такой же проверкой без временнóго окна нечего
    ловить.

    Требование 1 (01M2B6K76EAFDF5X1B3Z9XK30Q): единственная точка входа
    в acceptance во всей кодовой базе — эта функция журналирует и
    печатает «приёмка: что проверит approve» ОДНОЙ записью, до решения
    самого автогейта (ниже) и независимо от его исхода — печать
    описывает, что approve/автогейт проверят, не то, что уже проверено.
    """
    if gates.policy("acceptance") != gates.AUTO:
        return
    _log_acceptance_checklist(conn, task_id, t, iteration)
    ok_conditions, reason = _autogate_conditions(conn, task_id, t, acc_tdir,
                                                 iteration)
    if reason is not None:
        store.journal(conn, task_id, "fsm", "автогейт acceptance не пройден",
                      reason)
        print(f"[{task_id}] {reason} — жду Оператора")
        kind = autogate_refusal_class(reason)
        if kind is not None:
            hint = (f"{ENV_REFUSAL_CLASS} ({kind}) — качество задачи не оценено; "
                    f"повторить проверку: artel.py approve {task_id}")
            store.journal(conn, task_id, "fsm", AUTOGATE_ENV_REFUSAL_ACTION,
                          f"класс: {hint}")
            print(f"[{task_id}] класс отказа: {hint}")
        # Отказ по вине роли приостанавливает пару набора виновной роли
        # (SPEC 01M3YCHVVEK14SK8GT4R0H7M2C, требование 4).
        models.suspend_on_autogate_refusal(conn, t, reason)
        return
    print(f"[{task_id}] {AUTOGATE_PASS_MESSAGE}")
    store.set_state(conn, task_id, "merge_gate", "autogate",
                    expected_state="acceptance",
                    detail="; ".join(ok_conditions))
    # Sha, зафиксированный ЭТИМ переходом (SPEC «approve: полный sha в
    # подсказках», требование 1) — тот же приём, что и ручной вход в
    # merge_gate из `fsm._cmd_approve`.
    sha_hint = fixation.approve_sha_hint(task_id, store.task_target(conn, task_id))
    print(f"  дальше: artel.py approve {task_id}{sha_hint}  (выполнит merge)"
          f"{models.task_set_hint(t)}")
