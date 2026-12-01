"""Гейт кода вне тестовых функций в общем файле задачи на переходе
`in_dev -> verifying` (SPEC 01M8RMM0E4VHEF5CDCE1NREY70; ADR-0033 пп.8, 10;
решения Оператора Т6-1, Т6-2).

Общий файл задачи — файл, где лежит хотя бы одна функция перечня функций
задачи и которого нет в перечне файлов: сумма перечня файлов его целиком не
покрывает, а сверка перечня функций видит только функции задачи. Код вне
тестовых функций такого файла сравнивается с базой ветки (вклад ветки, не
подтяжка main) по сумме `guard.code_outside_tests_digest`, либо с суммой,
принятой при локе действующей строкой перечня кода вне функций; добавленные
веткой тестовые функции и повторные определения — находки того же гейта.
"""
from collections import Counter

from scripts import guard

from .. import gitcmd, store, workspace
from . import acceptance
from ._base import GateRefusal

# Находки чинит разработчик; сбой git — Оператор. Обе константы повторены
# литералами в `refusal_classes.REFUSAL_CLASSES`.
MODULE_CODE_ACTION = "переход отклонён: код вне тестовых функций"
MODULE_CODE_GIT_ACTION = ("переход отклонён: код вне тестовых функций — "
                          "git не ответил")

CHANGED = "код вне тестовых функций изменён веткой против базы"
STALE_LINE = ("строка перечня кода вне функций записана при иной базе — "
              "нужна правка через amend-tests")


def module_code_manifest_rel(task_id: str) -> str:
    return (f"tasks/{task_id}/acceptance_tests/"
            f"{guard.LONG_LIVED_MODULE_CODE_MANIFEST_NAME}")


def module_code_manifest(task_id: str, t, target: str
                         ) -> tuple[dict[str, tuple[str, str | None]] | None, str]:
    """({путь: (сумма принятого кода, сумма базы или None для `-`)}, "")
    перечня кода вне функций из дерева коммита лока — тем же приёмом, что
    перечень файлов: правку головы ветки документов ловит лок каталога
    приёмочных тестов. Файла в дереве лока нет (или лока нет) — пустой
    словарь; файл испорчен или git не ответил — (None, причина)."""
    locked = t["tests_locked_sha"]
    if not locked:
        return {}, ""
    rel = module_code_manifest_rel(task_id)
    repo = workspace.task_repo(task_id)
    listed = gitcmd.ls_tree_files(locked, rel, repo=repo)
    if listed is None:
        return None, f"git не ответил на дерево лока {locked}"
    if not listed:
        return {}, ""
    text, reason = gitcmd.show(locked, rel, repo=repo)
    if text is None:
        return None, (f"перечень кода вне функций в дереве лока {locked} "
                      f"не прочитан: {reason}")
    lines, reason = guard.parse_long_lived_module_code_manifest(text)
    if lines is None:
        return None, (f"перечень кода вне функций в дереве лока {locked} "
                      f"испорчен: {reason}")
    return lines, ""


def _shared_scope(task_id: str, t, target: str
                  ) -> tuple[dict[str, str] | None, list[str], str]:
    """(перечень функций задачи, общие файлы по пути, причина сбоя). Только
    чтение дерева лока: кодовую ветку и базу ветки область не трогает.
    Перечень файлов, который не читается, — сбой, а не пустой перечень:
    иначе каждый файл перечня функций стал бы «общим» или ни один."""
    functions, reason = acceptance.long_lived_functions_manifest(task_id, t, target)
    if functions is None:
        return None, [], reason
    if not functions:
        return functions, [], ""
    files, reason = acceptance.long_lived_manifest(task_id, t, target)
    if files is None:
        return None, [], f"сверка невозможна: {reason}"
    paths = {ident.split(guard.TEST_NAME_SEP, 1)[0] for ident in functions}
    return functions, sorted(paths - set(files)), ""


def module_code_findings(task_id: str, t, target: str, head: str
                         ) -> tuple[list[str] | None, str]:
    """Находки по общим файлам задачи на коммите `head` кодовой ветки,
    отсортированные по пути; (None, причина) — сбой git, испорченный перечень
    или непрочитанный перечень файлов. Ни журнала, ни записи: тот же ответ
    для той же головы и того же лока у гейта и у `amend-tests`."""
    functions, shared, reason = _shared_scope(task_id, t, target)
    if functions is None:
        return ([], "") if not reason else (None, reason)
    if not shared:
        return [], ""
    return _findings(task_id, t, target, head, functions, shared)


def _findings(task_id: str, t, target: str, head: str,
              functions: dict[str, str], shared: list[str]
              ) -> tuple[list[str] | None, str]:
    lines, reason = module_code_manifest(task_id, t, target)
    if lines is None:
        return None, reason
    repo = workspace.task_repo(task_id)
    base = gitcmd.diff_base(head, repo=repo)
    if base is None:
        return None, f"база ветки {t['branch']} не определена"
    findings: list[str] = []
    for path in shared:
        on_head = gitcmd.ls_tree_files(head, path, repo=repo)
        if on_head is None:
            return None, f"git не ответил на дерево головы {head}"
        # Файла на голове нет — удаление функций задачи уже отклонила сверка
        # перечня функций.
        if path not in on_head:
            continue
        in_base = gitcmd.ls_tree_files(base, path, repo=repo)
        if in_base is None:
            return None, f"git не ответил на дерево базы ветки {base}"
        head_data = acceptance.blob_bytes(head, path, repo)
        if head_data is None:
            return None, f"{path} не прочитан на голове {head}"
        base_data = None
        if path in in_base:
            base_data = acceptance.blob_bytes(base, path, repo)
            if base_data is None:
                return None, f"{path} не прочитан в базе ветки {base}"
        findings += _file_findings(path, head_data, base_data,
                                   lines.get(path), functions)
    return findings, ""


def _file_findings(path: str, head_data: bytes, base_data: bytes | None,
                   line: tuple[str, str | None] | None,
                   functions: dict[str, str]) -> list[str]:
    """Находки одного общего файла: `base_data` — байты файла в базе ветки
    (`None` — файла в базе нет), `line` — строка перечня кода вне функций."""
    head_digest, reason = guard.code_outside_tests_digest(head_data)
    if head_digest is None:
        return [f"{path}: {reason}"]
    base_digest, base_reason = (guard.code_outside_tests_digest(base_data)
                                if base_data is not None else (None, ""))
    # Строка действует, только пока база ветки та же, при которой её
    # записали: иначе ветка возвратом к принятому снимку отменила бы правку
    # кода вне функций, пришедшую из main.
    active = line is not None and (
        (line[1] is None and base_data is None)
        or (line[1] is not None and base_digest is not None
            and line[1] == base_digest))
    findings: list[str] = []
    if not ((active and line[0] == head_digest)
            or (base_digest is not None and base_digest == head_digest)):
        finding = f"{path}: {CHANGED}"
        if base_data is not None and base_digest is None:
            finding += f" (сумма базы не считается: {base_reason})"
        if line is not None and not active:
            finding += f"; {STALE_LINE}"
        findings.append(finding)

    head_names = Counter(guard.test_function_occurrences(head_data)[0])
    base_names: Counter = Counter()
    if base_data is not None:
        # База, которая не разбирается, функций не даёт: всё на голове —
        # «добавлено», и ветка не прячет добавление за сломанной базой.
        base_names = Counter(guard.test_function_occurrences(base_data)[0] or [])
    for name in sorted(head_names):
        ident = f"{path}{guard.TEST_NAME_SEP}{name}"
        if ident in functions:
            if head_names[name] > 1:
                findings.append(f"{ident} определён дважды")
        elif name not in base_names:
            findings.append(f"{ident}: тестовая функция добавлена веткой вне "
                            f"перечня задачи")
        elif head_names[name] > 1 and head_names[name] > base_names[name]:
            # Второе `def` функции базы вне перечня подменяет её имя, а сумма
            # кода вне функций вычитает оба определения — правка уровня
            # модуля, не тест (решение Оператора 3 на гейте SPEC).
            findings.append(f"{path}: {CHANGED} — {ident} определён повторно")
    return findings


def _hint(task_id: str) -> str:
    return (f"верни код вне тестовых функций названного файла (помощники, "
            f"фикстуры, импорты, код уровня модуля и `pytestmark`, код уровня "
            f"класса) к базе ветки, убери объявление кодировки, отличное от "
            f"utf-8, добавленные тобой тестовые функции и повторные "
            f"определения функций из файла с функциями задачи и повтори "
            f"artel.py advance {task_id}; если правка нужна залоченным тестам "
            f"задачи, нужен новый тест в этом файле или строка перечня "
            f"записана при иной базе — эскалируй: правку вносит Оператор "
            f"командой amend-tests или отдельной задачей с мандатом")


def module_code_gate(conn, task_id: str, t) -> GateRefusal | None:
    """Проверка `module_code_findings` на голове кодовой ветки задачи.
    Перечня функций нет или общих файлов нет — `None` без обращения к
    кодовой ветке и базе ветки. Сбой — отказ, а не пропуск (ADR-0002)."""
    target = store.task_target(conn, task_id)
    git_hint = (f"разберись, почему git не отвечает, и повтори artel.py "
                f"advance {task_id}")
    functions, shared, reason = _shared_scope(task_id, t, target)
    if functions is None and not reason:
        return None
    if functions is not None and not shared:
        return None
    findings: list[str] | None = None
    if functions is not None:
        repo = workspace.task_repo(task_id)
        head = gitcmd.branch_head_sha(t["branch"], repo=repo)
        if not head:
            reason = f"голова кодовой ветки {t['branch']} не прочитана"
        else:
            findings, reason = _findings(task_id, t, target, head, functions,
                                         shared)
    if findings is None:
        return GateRefusal(MODULE_CODE_GIT_ACTION,
                           f"{reason} — проверка кода вне тестовых функций "
                           f"невозможна", git_hint)
    if not findings:
        return None
    return GateRefusal(MODULE_CODE_ACTION, "; ".join(findings), _hint(task_id))
