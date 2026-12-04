"""Отметка исполнения manual-критерия планки: команда Оператора
`manual-check` и условие `approve` на приёмке и гейте мержа (SPEC
01M8Y1F3H4E1WSP8RGMMP0NA8V).

Отметка — запись журнала задачи `MARK_ACTION` исполнителем `operator`:
«AC-<n> pass|fail по sha <голова>: <итог>». Это заявление Оператора, не
доказательство проверки: механизм лишь не пускает `approve` без такого
заявления и привязывает его к текущему коду задачи. Отметка действует на
sha из цепочки головы кодовой ветки — головы и коммитов, от которых до неё
дошли только слияниями (подтяжками main); новый коммит-не-слияние её
снимает. Отметки прошлого визита приёмки (до последней записи
`VISIT_ACTION`) не учитываются.

`fsm_autogate` зовётся через атрибут модуля, `head_chain`, `approve_refusal`
и `pending` — через имя этого модуля: тесты подменяют их атрибутом.
"""
import re
import sys

from . import fsm_autogate, gitcmd, lease, runner, store, workspace

MARK_ACTION = "manual-check: отметка критерия"
VISIT_ACTION = "state -> acceptance"
REFUSED_ACTION = "approve отклонён"
_COMMAND = "manual-check"
_STATES = ("acceptance", "merge_gate")
_RESULTS = ("pass", "fail")
_MIN_SHA = 7
_CHAIN_LIMIT = 100
_AC_RE = re.compile(r"AC-(\d+)")
_MARK_RE = re.compile(r"AC-(\d+) (pass|fail) по sha ([0-9a-f]+): (.*)", re.S)


def mark_detail(number: int, result: str, sha: str, summary: str) -> str:
    return f"AC-{number} {result} по sha {sha}: {summary}"


def chain(rev_list: str) -> list[str]:
    """sha цепочки головы из вывода `git rev-list --first-parent --parents`:
    подряд с первой строки, пока коммит строки — слияние; первое
    не-слияние включается, и разбор останавливается."""
    shas = []
    for line in rev_list.splitlines():
        fields = line.split()
        if not fields:
            continue
        shas.append(fields[0])
        if len(fields) < 3:
            break
    return shas


def head_chain(task_id: str, branch: str) -> list[str]:
    """Цепочка головы кодовой ветки задачи; [] — git не ответил."""
    res = gitcmd.in_repo(workspace.task_repo(task_id), "rev-list",
                         "--first-parent", "--parents",
                         f"--max-count={_CHAIN_LIMIT}", branch)
    if res is None or res.returncode != 0:
        return []
    return chain(res.stdout)


def _last_marks(steps: list, heads: list[str]) -> dict:
    """{номер: (итог, sha, текст итога)} — последняя учтённая отметка
    каждого критерия: Оператора, после последнего входа в приёмку (если он
    был), по sha из цепочки."""
    start = 0
    for i, row in enumerate(steps):
        if row["action"] == VISIT_ACTION:
            start = i + 1
    marks = {}
    for row in steps[start:]:
        if row["action"] != MARK_ACTION or row["actor"] != "operator":
            continue
        match = _MARK_RE.fullmatch(row["detail"] or "")
        if match is None or match.group(3) not in heads:
            continue
        marks[int(match.group(1))] = (match.group(2), match.group(3),
                                      match.group(4))
    return marks


def _criteria(numbers) -> str:
    return ", ".join(f"AC-{n}" for n in numbers)


def refusal(manual_ns: list[int], steps: list, chain: list[str]) -> str | None:
    """Причина отказа `approve` по отметкам manual-критериев; `None` — все
    критерии отмечены `pass` на цепочке головы."""
    if not manual_ns:
        return None
    if not chain:
        return ("голова кодовой ветки не прочитана — отметки "
                "manual-критериев не сверены")
    marks = _last_marks(steps, chain)
    parts = []
    for n in manual_ns:
        if n in marks and marks[n][0] == "fail":
            _, sha, summary = marks[n]
            parts.append(f"manual-критерий AC-{n} отмечен fail по sha {sha}: "
                         f"{summary}")
    unmarked = [n for n in manual_ns if n not in marks]
    if unmarked:
        parts.append(f"manual-критерии без отметки pass на голове "
                     f"{chain[0]}: {_criteria(unmarked)}")
    return "; ".join(parts) or None


def _read(conn, task_id: str, t) -> tuple[list[int], list, list[str],
                                          str | None]:
    """Одно прочтение состояния отметок: (номера manual-критериев, журнал,
    цепочка головы, причина чтения планки). Голова и журнал не читаются,
    если планка не прочитана или manual-критериев нет."""
    numbers, reason = fsm_autogate.acceptance_manual_numbers(conn, task_id, t)
    if reason is not None or not numbers:
        return numbers, [], [], reason
    return (numbers, store.task_steps(conn, task_id),
            head_chain(task_id, t["branch"]), None)


def pending(conn, task_id: str, t) -> tuple[list[int], str, str | None]:
    """(номера manual-критериев без последней учтённой отметки `pass`,
    полный sha головы или "", причина чтения планки)."""
    numbers, steps, heads, reason = _read(conn, task_id, t)
    if reason is not None:
        return [], "", reason
    if not numbers:
        return [], "", None
    if not heads:
        return sorted(numbers), "", None
    marks = _last_marks(steps, heads)
    return ([n for n in sorted(numbers)
             if n not in marks or marks[n][0] != "pass"], heads[0], None)


def approve_refusal(conn, task_id: str, t) -> str | None:
    """Причина отказа `approve` по отметкам; `None` — `approve` идёт дальше."""
    numbers, steps, heads, reason = _read(conn, task_id, t)
    if reason is not None:
        return f"manual-критерии планки не прочитаны: {reason}"
    if not numbers:
        return None
    return refusal(sorted(numbers), steps, heads)


def approve_refuses(conn, task_id: str, t) -> bool:
    """Первое условие `approve` на приёмке и гейте мержа: при причине —
    запись журнала, печать с готовыми к копированию подсказками и `True`;
    иначе `False` без записи."""
    reason = approve_refusal(conn, task_id, t)
    if reason is None:
        return False
    store.journal(conn, task_id, "operator", REFUSED_ACTION, reason)
    print(f"[{task_id}] {REFUSED_ACTION}: {reason}")
    numbers, head, read_reason = pending(conn, task_id, t)
    if head and read_reason is None:
        for n in numbers:
            print(f"  исполни критерий и отметь: artel.py {_COMMAND} "
                  f'{task_id} AC-{n} {head} pass "<итог>"')
    print(f'  либо верни задачу: artel.py reject {task_id} "<причина>"')
    return True


# ------------------------------------------------------- команда Оператора


def _refuse(task_id: str, text: str) -> None:
    sys.exit(f"[{task_id}] {_COMMAND}: отказ — {text}")


def cmd_manual_check(task_id: str, ac: str, sha: str, result: str,
                     summary: str, session_id: str | None = None) -> None:
    """`manual-check <id> AC-<n> <sha> pass|fail "<итог>"` — Оператор
    отмечает итог ручной проверки manual-критерия по текущей голове
    кодовой ветки. Признак роли — до блокировки задачи: процессу роли
    отказ без единой записи журнала."""
    if runner.in_role_environment():
        _refuse(task_id, "команда недоступна процессу роли")
    lease.run_task_command(
        task_id, session_id,
        lambda conn, tid: _manual_check(conn, tid, ac, sha, result, summary))


def _manual_check(conn, task_id: str, ac: str, sha: str, result: str,
                  summary: str) -> None:
    t = store.get_task(conn, task_id)
    if t["state"] not in _STATES:
        _refuse(task_id, f"применима только в acceptance и merge_gate "
                         f"(сейчас {t['state']})")
    criterion = _AC_RE.fullmatch(ac)
    if criterion is None:
        _refuse(task_id, "критерий задаётся как AC-<номер>")
    if result not in _RESULTS:
        _refuse(task_id, "итог — pass или fail")
    if not summary.strip():
        _refuse(task_id, "итог проверки пуст")
    numbers, reason = fsm_autogate.acceptance_manual_numbers(conn, task_id, t)
    if reason is not None:
        _refuse(task_id, f"manual-критерии планки не прочитаны: {reason}")
    number = int(criterion.group(1))
    if number not in numbers:
        known = (f"manual: {_criteria(sorted(numbers))}" if numbers
                 else "manual-критериев нет")
        _refuse(task_id, f"AC-{number} не manual-критерий планки ({known})")
    heads = head_chain(task_id, t["branch"])
    if not heads:
        _refuse(task_id, "голова кодовой ветки не прочитана")
    current = heads[0]
    given = sha.strip().lower()
    if len(given) < _MIN_SHA or not current.startswith(given):
        _refuse(task_id, f"отметка для другой головы: {sha} — текущая голова "
                         f"{current}")
    store.journal(conn, task_id, "operator", MARK_ACTION,
                  mark_detail(number, result, current, summary.strip()))
    print(f"[{task_id}] AC-{number} отмечен {result} по sha {current}")
