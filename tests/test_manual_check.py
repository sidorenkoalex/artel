"""Тесты `orchestrator/manual_check.py`: отметка исполнения manual-критерия
планки командой Оператора `manual-check` и решение, пускать ли `approve`
на приёмке и гейте мержа.

Группа: долгоживущий

Красен до реализации: модуля `orchestrator.manual_check` ещё нет — первая
строка каждого теста `assert importlib.util.find_spec(…) is not None`
падает провалом проверки.

Git и соседние модули подменяются через атрибуты модулей
(`manual_check.gitcmd.in_repo`, `manual_check.workspace.task_repo`,
`manual_check.fsm_autogate.acceptance_manual_numbers`,
`manual_check.head_chain`, `manual_check.store.task_steps`); БД — фикстура
`tmp_root` со схемой и задачей проекта по умолчанию. Подмену
`manual_check.approve_refuses`, которую ставит общая песочница
(требование 7 SPEC), тест снимает перезагрузкой модуля
(`load_manual_check`) до своих подмен: тесты модуля исполняют настоящие
функции. Входы — фиксированные: sha — 40 шестнадцатеричных знаков, H —
голова, M — слияние, X, W, Y, R, V — прочие коммиты.
"""
import importlib
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator import config, store

H = "7cf184f4c67ad58283ecb19349720b0cae756829"
M = "c63ae6dd4fc9f9dda66970e827d13f7c73fe841c"
X = "c032adc1ff629c9b66f22749ad667e6beadf144b"
W = "e2415cb7f63df0c9de23362326ad3c37a9adfc96"
Y = "23eb4d3f4155395a74e9d534f97ff4c1908f5aac"
R = "06576556d1ad802f247cad11ae748be47b70cd9c"
V = "c9ee5681d3c59f7541c27a38b67edf46259e187b"

TASK = "T001"
BRANCH = "task/t001-zadacha"
REV_LIST = f"{H} {M} {X}\n{M} {X} {Y}\n{X} {W}\n{W} {V}\n"


def load_manual_check():
    """Модуль `orchestrator.manual_check` с настоящими функциями: подмена
    атрибута модуля общей песочницей снимается перезагрузкой модуля."""
    import orchestrator.manual_check as manual_check
    return importlib.reload(manual_check)


def mark(mc, number: int, result: str, sha: str, actor: str = "operator",
         action: str | None = None) -> dict:
    """Запись журнала — отметка критерия `number` (поля `actor`, `action`,
    `detail`)."""
    return {"actor": actor, "action": action or mc.MARK_ACTION,
            "detail": mc.mark_detail(number, result, sha, "…")}


def visit(mc) -> dict:
    return {"actor": "fsm", "action": mc.VISIT_ACTION, "detail": ""}


def seed_task(state: str):
    """Схема БД песочницы и задача `TASK` проекта по умолчанию в `state`;
    соединение и строка задачи."""
    conn = store.db()
    store.create_schema(conn)
    store.insert_task(conn, TASK, "Задача", state, BRANCH,
                      config.DEFAULT_TARGET, 25.0)
    return conn, store.get_task(conn, TASK)


def patch_plank_and_head(monkeypatch, mc, numbers, chain) -> None:
    monkeypatch.setattr(mc.fsm_autogate, "acceptance_manual_numbers",
                        lambda conn, task_id, t: numbers)
    monkeypatch.setattr(mc, "head_chain", lambda task_id, branch: chain)


def mark_rows(mc, conn) -> list:
    return [row for row in store.task_steps(conn, TASK)
            if row["action"] == mc.MARK_ACTION]


def refused_text(excinfo) -> str:
    return str(excinfo.value)


def test_ac1_chain_stops_after_first_non_merge():
    """Разбор `git rev-list --first-parent --parents` идёт по слияниям до
    первого не-слияния включительно.

    Сценарий: H и M — слияния, X — не-слияние с родителем W; коммит без
    родителей; голова — не-слияние; пустой вывод.

    Ловит мутацию: разбор не останавливается на первом не-слиянии (W
    оказывается в списке); первое не-слияние не включается (X нет);
    берутся все строки вывода.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()

    assert mc.chain(REV_LIST) == [H, M, X]
    assert mc.chain(f"{R}\n") == [R]
    assert mc.chain(f"{X} {W}\n{W} {V}\n") == [X]
    assert mc.chain("") == []


def test_ac2_mark_on_sha_reached_by_merges_counts():
    """Отметка `pass` по sha, от которого до головы дошли только
    слияниями, засчитана так же, как отметка по самой голове.

    Ловит мутацию: отметка действует только на точной голове цепочки —
    отметка AC-1 по X не засчитана, отказ вместо `None`.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    steps = [visit(mc), mark(mc, 1, "pass", X), mark(mc, 3, "pass", H)]

    assert mc.refusal([1, 3], steps, [H, X]) is None


def test_ac3_marks_outside_visit_head_operator_or_action_ignored():
    """Отметки прошлого визита приёмки, по чужому sha, не Оператора и
    записи с другим действием не засчитываются.

    Сценарий: для каждого журнала причина отказа — оба критерия без
    отметки на голове H.

    Ловит мутацию: в счёт идут отметки до последнего входа в приёмку,
    отметки другой головы, отметки исполнителя `developer` или записи с
    действием, отличным от `MARK_ACTION`.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    expected = f"manual-критерии без отметки pass на голове {H}: AC-1, AC-3"
    journals = {
        "пустой журнал": [],
        "отметки до последнего входа в приёмку": [
            visit(mc), mark(mc, 1, "pass", H), mark(mc, 3, "pass", H),
            visit(mc)],
        "отметки по sha вне цепочки": [
            visit(mc), mark(mc, 1, "pass", W), mark(mc, 3, "pass", W)],
        "отметки исполнителя developer": [
            visit(mc), mark(mc, 1, "pass", H, actor="developer"),
            mark(mc, 3, "pass", H, actor="developer")],
        "запись Оператора с другим действием": [
            visit(mc), mark(mc, 1, "pass", H, action="lease взят")],
    }
    for label, steps in journals.items():
        assert mc.refusal([1, 3], steps, [H, X]) == expected, label


def test_ac4_last_mark_decides_and_fail_part_goes_first():
    """Решает последняя учтённая отметка критерия; `fail` — отказ с итогом
    отметки, и часть про `fail` стоит раньше части про критерии без
    отметки.

    Ловит мутацию: решает первая отметка, а не последняя (после `pass`
    поверх `fail` отказ остаётся); `fail` считается отметкой `pass`.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    failed = {"actor": "operator", "action": mc.MARK_ACTION,
              "detail": mc.mark_detail(1, "fail", H, "не воспроизвелось")}
    steps = [visit(mc), mark(mc, 1, "pass", H), failed]
    fail_part = f"manual-критерий AC-1 отмечен fail по sha {H}: не воспроизвелось"

    assert mc.refusal([1], steps, [H]) == fail_part
    assert mc.refusal([1], steps + [mark(mc, 1, "pass", H)], [H]) is None
    assert mc.refusal([1, 2], steps, [H]) == (
        f"{fail_part}; manual-критерии без отметки pass на голове {H}: AC-2")


def test_ac5_empty_chain_refuses_only_with_manual_criteria():
    """Пустая цепочка без manual-критериев не отказывает, с критерием —
    отказ «голова не прочитана».

    Ловит мутацию: пустая цепочка без manual-критериев отказывает; пустая
    цепочка при manual-критерии пропускает `approve`.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()

    assert mc.refusal([], [], []) is None
    assert mc.refusal([1], [], []) == (
        "голова кодовой ветки не прочитана — отметки manual-критериев не "
        "сверены")


def test_ac6_without_visit_record_all_marks_count():
    """Журнал без записи входа в приёмку: отметки задачи засчитываются все
    (задача, заведённая сразу на `merge_gate`).

    Ловит мутацию: без записи `VISIT_ACTION` не засчитывается ни одна
    отметка — отказ вместо `None`; либо без такой записи `approve`
    пропускается и без отметки.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()

    assert mc.refusal([1], [mark(mc, 1, "pass", H)], [H]) is None
    assert mc.refusal([1], [], [H]) == (
        f"manual-критерии без отметки pass на голове {H}: AC-1")


def test_ac7_head_chain_asks_first_parent_rev_list_of_branch(monkeypatch):
    """`head_chain` спрашивает git `rev-list --first-parent --parents`
    ветки задачи в репозитории задачи и разбирает ответ; git не ответил —
    пустая цепочка.

    Ловит мутацию: вызов без `--first-parent` (в цепочку попадают коммиты
    main) или не по ветке задачи; ошибка git (`None`, код 1) разобрана как
    вывод, а не пустая цепочка.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    calls = []
    answer = {"value": SimpleNamespace(returncode=0, stdout=REV_LIST)}

    def fake_in_repo(*args, **kwargs):
        calls.append(args)
        return answer["value"]

    monkeypatch.setattr(mc.workspace, "task_repo",
                        lambda task_id: Path("/clone"))
    monkeypatch.setattr(mc.gitcmd, "in_repo", fake_in_repo)

    assert mc.head_chain(TASK, BRANCH) == [H, M, X]
    assert len(calls) == 1, calls
    for item in ("rev-list", "--first-parent", "--parents", BRANCH):
        assert item in calls[0], calls[0]

    answer["value"] = None
    assert mc.head_chain(TASK, BRANCH) == []
    answer["value"] = SimpleNamespace(returncode=1, stdout=REV_LIST)
    assert mc.head_chain(TASK, BRANCH) == []


def test_ac8_approve_refusal_reads_plank_reason_and_journal(tmp_root,
                                                            monkeypatch):
    """`approve_refusal`: причина чтения планки — отказ; manual-критериев
    нет — `None` без чтения головы; отметки читаются из журнала задачи в
    БД.

    Ловит мутацию: причина чтения планки не отказывает; голова читается и
    без manual-критериев; журнал не читается из БД — отметка, записанная
    `store.journal`, не снимает отказ.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    conn, t = seed_task("acceptance")

    def no_head(task_id, branch):
        raise AssertionError("голова прочитана без manual-критериев")

    monkeypatch.setattr(mc.fsm_autogate, "acceptance_manual_numbers",
                        lambda conn, task_id, t: ([], None))
    monkeypatch.setattr(mc, "head_chain", no_head)
    assert mc.approve_refusal(conn, TASK, t) is None

    patch_plank_and_head(monkeypatch, mc, ([], "перечень не прочитан"), [H])
    assert mc.approve_refusal(conn, TASK, t) == (
        "manual-критерии планки не прочитаны: перечень не прочитан")

    patch_plank_and_head(monkeypatch, mc, ([1], None), [H])
    assert mc.approve_refusal(conn, TASK, t) == (
        f"manual-критерии без отметки pass на голове {H}: AC-1")

    store.journal(conn, TASK, "fsm", mc.VISIT_ACTION, "")
    store.journal(conn, TASK, "operator", mc.MARK_ACTION,
                  mc.mark_detail(1, "pass", H, "проверил"))
    assert mc.approve_refusal(conn, TASK, t) is None


def test_ac9_manual_check_records_full_head_sha_and_stripped_summary(
        tmp_root, monkeypatch):
    """`cmd_manual_check` по префиксу sha головы пишет одну отметку с
    полным sha головы и итогом без крайних пробелов; после неё
    `approve_refusal` пропускает.

    Ловит мутацию: в деталь записывается префикс sha из аргумента — отметка
    не сверится с цепочкой, `approve_refusal` откажет; итог пишется без
    `strip()`.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    conn, t = seed_task("acceptance")
    patch_plank_and_head(monkeypatch, mc, ([1], None), [H])

    mc.cmd_manual_check(TASK, "AC-1", H[:7], "pass", "  проверил вручную  ")

    rows = mark_rows(mc, conn)
    assert len(rows) == 1, [dict(r) for r in rows]
    assert rows[0]["actor"] == "operator"
    assert rows[0]["detail"] == mc.mark_detail(1, "pass", H, "проверил вручную")
    assert mc.approve_refusal(conn, TASK, store.get_task(conn, TASK)) is None


def refuse_case(monkeypatch, *, state="acceptance", ac="AC-1", sha=None,
                result="pass", summary="итог", numbers=([1], None),
                chain=(H,)) -> tuple[str, list]:
    """Отказ `cmd_manual_check` при подготовке AC-9 с заменой одного входа:
    (текст `SystemExit`, записи `MARK_ACTION` журнала)."""
    mc = load_manual_check()
    conn, _ = seed_task(state)
    patch_plank_and_head(monkeypatch, mc, numbers, list(chain))
    with pytest.raises(SystemExit) as excinfo:
        mc.cmd_manual_check(TASK, ac, H[:7] if sha is None else sha, result,
                            summary)
    return refused_text(excinfo), mark_rows(mc, conn)


def prefix(reason: str) -> str:
    return f"[{TASK}] manual-check: отказ — {reason}"


def test_ac10_refuses_outside_acceptance_and_merge_gate(tmp_root, monkeypatch):
    """Задача в `in_dev` — отказ без отметки.

    Ловит мутацию: отметка ставится вне приёмки и гейта мержа.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch, state="in_dev")

    assert prefix("применима только в acceptance и merge_gate (сейчас in_dev)") in text
    assert rows == []


def test_ac10_refuses_criterion_not_in_ac_form(tmp_root, monkeypatch):
    """Критерий «1» вместо «AC-1» — отказ без отметки.

    Ловит мутацию: голый номер принят — запись отметки появляется.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch, ac="1")

    assert prefix("критерий задаётся как AC-<номер>") in text
    assert rows == []


def test_ac10_refuses_result_other_than_pass_or_fail(tmp_root, monkeypatch):
    """Итог «ok» — отказ без отметки.

    Ловит мутацию: любой итог принимается — в журнале появляется отметка
    «ok», которую решение не распознаёт.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch, result="ok")

    assert prefix("итог — pass или fail") in text
    assert rows == []


def test_ac10_refuses_blank_summary(tmp_root, monkeypatch):
    """Итог проверки из одних пробелов — отказ без отметки.

    Ловит мутацию: пустой итог принимается — отметка без описания
    проверки.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch, summary="   ")

    assert prefix("итог проверки пуст") in text
    assert rows == []


def test_ac10_refuses_criterion_outside_plank_manual_list(tmp_root, monkeypatch):
    """AC-2 при manual-критериях планки [AC-1] — отказ без отметки.

    Ловит мутацию: отметка ставится по критерию не из планки.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch, ac="AC-2")

    assert prefix("AC-2 не manual-критерий планки (manual: AC-1)") in text
    assert rows == []


def test_ac10_refuses_sha_of_other_commit(tmp_root, monkeypatch):
    """Префикс sha другого коммита — отказ «отметка для другой головы».

    Ловит мутацию: sha не сверяется с головой — отметка ставится по чужому
    коммиту.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch, sha=X[:7])

    assert prefix(f"отметка для другой головы: {X[:7]} — текущая голова {H}") in text
    assert rows == []


def test_ac10_refuses_too_short_head_prefix(tmp_root, monkeypatch):
    """Префикс головы короче 7 знаков — отказ «отметка для другой головы».

    Ловит мутацию: короткий префикс принят — отметка по неоднозначному
    sha.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch, sha=H[:6])

    assert prefix(f"отметка для другой головы: {H[:6]} — текущая голова {H}") in text
    assert rows == []


def test_ac11_role_process_refused_before_lease(tmp_root, monkeypatch):
    """С признаком роли прямой вызов `cmd_manual_check` отказывает, и в
    журнале задачи не появляется ни одной записи.

    Ловит мутацию: признак роли проверяется только диспетчером (прямой
    вызов пишет отметку) или после взятия блокировки (в журнале
    «lease взят»).
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    conn, _ = seed_task("acceptance")
    patch_plank_and_head(monkeypatch, mc, ([1], None), [H])
    before = [dict(row) for row in store.task_steps(conn, TASK)]
    monkeypatch.setenv(config.ARTEL_ROLE_ENV, "developer")

    with pytest.raises(SystemExit) as excinfo:
        mc.cmd_manual_check(TASK, "AC-1", H, "pass", "итог")

    assert "недоступна процессу роли" in refused_text(excinfo)
    assert [dict(row) for row in store.task_steps(conn, TASK)] == before


def test_ac14_refusal_hints_name_full_id_criteria_and_head(tmp_root, monkeypatch,
                                                           capsys):
    """`approve_refuses` при критерии без отметки и критерии с отметкой
    `fail` печатает готовые к копированию подсказки по каждому из них и
    подсказку `reject`; `pending` даёт те же номера и голову.

    Ловит мутацию: подсказка собрана разбором строки причины (критерий с
    отметкой fail выпадает из подсказки); подсказка печатается шаблоном
    с «<id>»/«<sha>», и её нельзя скопировать.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    conn, t = seed_task("acceptance")
    steps = [visit(mc), {"actor": "operator", "action": mc.MARK_ACTION,
                         "detail": mc.mark_detail(2, "fail", H,
                                                  "не воспроизвелось")}]
    monkeypatch.setattr(mc.fsm_autogate, "acceptance_manual_numbers",
                        lambda conn, task_id, t: ([1, 2], None))
    monkeypatch.setattr(mc.store, "task_steps", lambda conn, task_id: steps)
    monkeypatch.setattr(mc, "head_chain", lambda task_id, branch: [H])

    assert mc.approve_refuses(conn, TASK, t) is True
    lines = capsys.readouterr().out.splitlines()

    for number in (1, 2):
        hint = [line for line in lines if "manual-check" in line
                and TASK in line and f"AC-{number} " in line and H in line]
        assert hint, (number, lines)
    assert [line for line in lines if "reject" in line and TASK in line], lines
    assert not [line for line in lines if "<id>" in line or "<sha" in line], lines
    assert mc.pending(conn, TASK, t) == ([1, 2], H, None)


def test_ac19_refuses_when_plank_not_read(tmp_root, monkeypatch):
    """Причина чтения планки — отказ без отметки.

    Ловит мутацию: непрочитанная планка превращена в запись отметки или
    пропущена.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch,
                             numbers=([], "перечень не прочитан"))

    assert prefix("manual-критерии планки не прочитаны: перечень не прочитан") in text
    assert rows == []


def test_ac19_refuses_when_plank_has_no_manual_criteria(tmp_root, monkeypatch):
    """У планки нет manual-критериев — отказ без отметки.

    Ловит мутацию: пустой перечень manual-критериев пропускает отметку
    любого номера.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch, numbers=([], None))

    assert prefix("AC-1 не manual-критерий планки (manual-критериев нет)") in text
    assert rows == []


def test_ac19_refuses_when_head_not_read(tmp_root, monkeypatch):
    """Голова кодовой ветки не прочитана — отказ без отметки.

    Ловит мутацию: пустая цепочка превращена в отметку по sha аргумента
    или пропущена.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    text, rows = refuse_case(monkeypatch, chain=())

    assert prefix("голова кодовой ветки не прочитана") in text
    assert rows == []
