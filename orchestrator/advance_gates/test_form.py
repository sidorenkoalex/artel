"""Гейт формы тестов на переходе `in_dev -> verifying` (SPEC
01M8Q27WA37FW8M8V5B8PPRDKK; ADR-0033 п.13): ожидание по часам, чтение
живых файлов и стиль pytest у добавленных и изменённых функций файлов
`tests/**/*.py`, которые тронула ветка задачи.

Правила — реализации guard (`guard.lint_errors_from_files`,
`guard.pytest_style_errors_from_files`) с базой файла в `lint_base`: «какая
функция изменена» решает guard, пары «база — голова» — разбор записей диффа
гейта неослабления (`test_integrity._pair`). Своих копий правил и перечня
живых файлов здесь нет. Правила случайного входа и предмета теста
(настоящие файлы набора, SPEC 01M8XRC92XWVHVVWW1T4Q6B2R8) — из `test_lint`
с той же базой файла.
"""
import ast

from scripts import guard

from .. import gitcmd, repo_context, store, test_lint, workspace
from ._base import GateRefusal
from .test_integrity import _pair

# Нарушение формы чинит разработчик; сбой git — Оператор. Обе константы
# повторены литералами в `refusal_classes.REFUSAL_CLASSES`.
FORM_REFUSAL_ACTION = "переход отклонён: форма тестов"
FORM_GIT_REFUSAL_ACTION = "переход отклонён: форма тестов — git не ответил"

# Модуль помощников песочницы — единственное место, где пауза и чтение
# живого документа законны (как в обходе дерева `tests/`); стилю он подлежит.
SANDBOX_HELPERS = "tests/sandbox.py"


def _in_scope(path) -> bool:
    return bool(path) and path.startswith("tests/") and path.endswith(".py")


def form_findings(triples: list[tuple[str, str | None, str]]) -> list[str]:
    """Находки формы по тройкам (путь головы, текст базы или `None`, текст
    головы) текстом guard. Голова, которая не разбирается, — находка «файл
    не разбирается» с текстом ошибки разбора; база, которая не разбирается,
    — базы нет (так её читает сам guard)."""
    errors: list[str] = []
    for path, base, head in triples:
        try:
            ast.parse(head)
        except SyntaxError as exc:
            errors.append(f"{path}: файл не разбирается: {exc.msg} "
                          f"(строка {exc.lineno})")
            continue
        lint_base = None if base is None else {path: base}
        if path != SANDBOX_HELPERS:
            errors += guard.lint_errors_from_files([(path, head)],
                                                   lint_base=lint_base)
        errors += guard.pytest_style_errors_from_files([(path, head)],
                                                       lint_base=lint_base)
        # Правила случайного входа и предмета теста — у всех путей, и у
        # помощников песочницы.
        for rule in (test_lint.random_input_findings,
                     test_lint.suite_subject_findings):
            errors += [f"{key}: {text}" for key, texts
                       in rule(head, path, base).items() for text in texts]
    return errors


def applies(conn, task_id: str, t) -> bool:
    """Гейт формы судит задачу: артель и не канарейка — как у гейта
    сетевых адресов. Это же условие снимает повторы долгоживущих файлов с
    зерном на рубеже приёмки (SPEC 01M8W8S2RTQNM3BG6YGGKM585K, требование
    5): случайный вход у такой задачи судит правило узла."""
    return not t["is_canary"] and repo_context.is_artel(
        store.task_target(conn, task_id))


def _hint(task_id: str) -> str:
    return (f"ожидание — событием или подменённым временем; пауза — "
            f"помощником tests/sandbox.py (например wait_processes_gone, "
            f"patch_sleep); живой файл — копией в песочнице; чтение живого "
            f"документа, который сам предмет теста, — помощником "
            f"tests/sandbox.py; предмет теста — настоящие файлы набора: "
            f"разовая проверка — в документы задачи (ADR-0033 п.11); "
            f"стиль — по разделу «Стиль pytest» скила "
            f"автора тестов; находка в залоченном долгоживущем файле задачи — "
            f"эскалация (правку делает amend-tests), не правка; затем повтори "
            f"artel.py advance {task_id}")


def form_gate(conn, task_id: str, t) -> GateRefusal | None:
    """Форма добавленных и изменённых функций `tests/**/*.py` ветки задачи
    против её базы сравнения. Только артель и не канарейка — как у гейта
    сетевых адресов. Сбой git — отказ, а не пропуск (ADR-0002)."""
    if not applies(conn, task_id, t):
        return None
    branch = t["branch"]
    repo = workspace.task_repo(task_id)
    git_hint = (f"разберись, почему git не отвечает, и повтори artel.py "
                f"advance {task_id}")

    def git_failure(what: str) -> GateRefusal:
        return GateRefusal(FORM_GIT_REFUSAL_ACTION,
                           f"{what} — git не ответил, проверка формы tests/ "
                           f"невозможна", git_hint)

    base = gitcmd.diff_base(branch, repo=repo)
    if base is None:
        return git_failure(f"база сравнения ветки {branch} не определена")
    entries = gitcmd.diff_name_status(base, branch, "tests", repo=repo)
    if entries is None:
        return git_failure(f"дифф ветки {branch} против базы {base} не прочитан")
    triples: list[tuple[str, str | None, str]] = []
    for status, first, second in entries:
        base_path, head_path, _renamed = _pair(status, first, second)
        if not _in_scope(head_path):
            continue
        head, reason = gitcmd.show(branch, head_path, repo=repo)
        if head is None:
            return git_failure(f"{head_path} не прочитан на голове {branch}: "
                               f"{reason}")
        base_text = None
        if base_path is not None:
            base_text, reason = gitcmd.show(base, base_path, repo=repo)
            if base_text is None:
                return git_failure(f"{base_path} не прочитан в базе {base}: "
                                   f"{reason}")
        triples.append((head_path, base_text, head))
    errors = form_findings(triples)
    if not errors:
        return None
    return GateRefusal(FORM_REFUSAL_ACTION,
                       f"нарушения формы tests/ ({len(errors)}): "
                       + "; ".join(errors), _hint(task_id))
