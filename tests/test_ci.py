"""Распознавание проверок частей полного набора в `orchestrator/ci.py`: имя проверки части (`ci.full_suite_part`) и окно «части готовы, итога нет» (`ci.full_suite_pending`).

Группа: долгоживущий
Красен до реализации: функций `ci.full_suite_part` и `ci.full_suite_pending` нет — первая проверка каждого теста `hasattr(ci, ...)` падает утверждением.

Малые тесты чистых функций на фиксированных словарях проверок: без git,
без `gh` и без песочницы.
"""
import pytest

from orchestrator import ci

pytestmark = pytest.mark.size("small")


def check(name: str, status: str = "completed",
          conclusion: str | None = "success") -> dict:
    return {"name": name, "status": status, "conclusion": conclusion}


PARTS = [check(f"Часть полного набора {k}/4") for k in range(1, 5)]


@pytest.mark.parametrize("name, expected", [
    ("Часть полного набора 2/4", (2, 4)),
    ("Часть полного набора 5/4", None),
    ("Часть полного набора 2", None),
    (None, None),
])
def test_ac7_full_suite_part_parses_exact_form(name, expected):
    """Имя проверки части — префикс и «<часть>/<число частей>»; прочее — `None`.

    Сценарий: «Часть полного набора 2/4» — `(2, 4)`; часть больше числа
    частей («5/4»), имя без числа частей («2») и имя итогового задания
    `ci.FULL_SUITE_JOB` (вариант `None` в списке) — `None`.

    Ловит мутацию: граница `часть ≤ число` не проверяется — «5/4» даёт
    `(5, 4)`; имя без «/<число>» принимается; распознавание по одному
    префиксу без числа частей.
    """
    assert hasattr(ci, "full_suite_part"), "функции ещё нет"
    assert ci.full_suite_part(name if name is not None
                              else ci.FULL_SUITE_JOB) == expected


def test_ac8_full_suite_pending_window_parts_ready_final_absent():
    """Части 1–4 завершены, проверки итогового задания нет — полный набор не исполнен.

    Сценарий: первым случаем — проверки частей 1–4 зелёные, проверки
    «Синтаксис и тесты оркестратора» нет: `[ci.FULL_SUITE_JOB]`; затем
    проверка итогового задания есть — идёт (`in_progress`) или
    завершена — `[]`; частей нет и итогового нет — `[]`.

    Ловит мутацию: окно «части готовы, итога ещё нет» читается зелёным
    (`[]` при одних частях); итоговое задание ждётся и тогда, когда оно
    уже есть среди проверок.
    """
    assert hasattr(ci, "full_suite_pending"), "функции ещё нет"
    guard = check("guard")
    assert ci.full_suite_pending([guard, *PARTS]) == [ci.FULL_SUITE_JOB]
    running = check(ci.FULL_SUITE_JOB, status="in_progress", conclusion=None)
    assert ci.full_suite_pending([guard, *PARTS, running]) == []
    assert ci.full_suite_pending([guard, *PARTS,
                                  check(ci.FULL_SUITE_JOB)]) == []
    assert ci.full_suite_pending([guard]) == []


def test_ac1_check_name_matches_pattern_with_substitution():
    """Имя с подстановкой GitHub — образец по всему имени прогона.

    Группа: долгоживущий

    Сценарий: образец «Часть полного набора ${{ matrix.part }}/4»
    совпадает с «… 3/4» и с самим собой; не совпадает с хвостом после
    имени, с чужим именем, с пустой подстановкой и с переводом строки в
    ней. Буквальная часть «a.b» — не регулярное выражение. Две
    подстановки — две, буквальное « b » между ними держится. Имя с `${{`
    без `}}` — не образец, только точное равенство.

    Ловит мутацию: совпадение по началу имени, а не по всему («… 1/4 x» —
    `True`); подстановка совпадает с пустым текстом или с переводом
    строки; буквальная часть не экранирована («axb 1» — `True`);
    подстановка жадно до последних `}}` («a 1 c 2» — `True`); имя с `${{`
    без `}}` трактуется как образец («a 1» — `True`).
    """
    assert hasattr(ci, "check_name_matches"), "функции ещё нет"
    pattern = "Часть полного набора ${{ matrix.part }}/4"
    assert ci.check_name_matches(pattern, "Часть полного набора 3/4") is True
    assert ci.check_name_matches(pattern, pattern) is True
    assert ci.check_name_matches(pattern, "Часть полного набора 1/4 x") is False
    assert ci.check_name_matches(pattern,
                                 "Синтаксис и тесты оркестратора") is False
    assert ci.check_name_matches(pattern, "Часть полного набора /4") is False
    assert ci.check_name_matches(pattern,
                                 "Часть полного набора 1\n2/4") is False
    assert ci.check_name_matches("a.b ${{ x }}", "axb 1") is False
    two = "a ${{ x }} b ${{ y }}"
    assert ci.check_name_matches(two, "a 1 b 2") is True
    assert ci.check_name_matches(two, "a 1 c 2") is False
    unclosed = "a ${{ x"
    assert ci.check_name_matches(unclosed, unclosed) is True
    assert ci.check_name_matches(unclosed, "a 1") is False


def test_ac2_check_name_matches_plain_name_exact_equality():
    """Имя без подстановки сравнивается точным равенством.

    Группа: долгоживущий

    Сценарий: `ci.FULL_SUITE_JOB` совпадает с собой и не совпадает с тем
    же именем с хвостом « 2»; «a.b» не совпадает с «axb»; «Часть полного
    набора 1/4» не совпадает с «… 2/4».

    Ловит мутацию: имя без подстановки сравнивается как регулярное
    выражение («a.b» с «axb» — `True`) или по началу (`FULL_SUITE_JOB` с
    «… 2» — `True`).
    """
    assert hasattr(ci, "check_name_matches"), "функции ещё нет"
    assert ci.check_name_matches(ci.FULL_SUITE_JOB, ci.FULL_SUITE_JOB) is True
    assert ci.check_name_matches(
        ci.FULL_SUITE_JOB, "Синтаксис и тесты оркестратора 2") is False
    assert ci.check_name_matches("a.b", "axb") is False
    assert ci.check_name_matches("Часть полного набора 1/4",
                                 "Часть полного набора 2/4") is False


def test_ac3_main_line_pattern_resolved_by_expanded_parts_green(monkeypatch):
    """Нераскрытое имя на голове разрешается раскрытыми частями глубже — зелёный.

    Группа: долгоживущий

    Сценарий: голова — коммит без кода (образец и `ci.FULL_SUITE_JOB`
    пропущены, «Валидация артефактов» зелёная), глубже — коммит с кодом
    (части 1/4…4/4, `ci.FULL_SUITE_JOB`, «Валидация артефактов» —
    `success`), дальше — коммиты без проверок до
    `ci.MAIN_LINE_MAX_COMMITS`. `ci.gh` отвечает ненулевым кодом,
    `ci.gitcmd.in_repo` — `None`. Исход — `MAIN_GREEN` на голове.

    Ловит мутацию: `check_name_matches` есть, а `main_line_status` её не
    зовёт — исход `MAIN_UNKNOWN` «не исполнялись на 200 коммитах линии».
    """
    assert hasattr(ci, "check_name_matches"), "функции ещё нет"
    pattern = "Часть полного набора ${{ matrix.part }}/4"
    head, code = "a" * 40, "b" * 40
    line = [head, code] + [f"{k:040x}"
                           for k in range(ci.MAIN_LINE_MAX_COMMITS - 2)]
    runs = {
        head: [check(pattern, conclusion="skipped"),
               check(ci.FULL_SUITE_JOB, conclusion="skipped"),
               check("Валидация артефактов")],
        code: [check(f"Часть полного набора {k}/4") for k in range(1, 5)]
        + [check(ci.FULL_SUITE_JOB), check("Валидация артефактов")],
    }

    class Failed:
        returncode, stdout, stderr = 1, "", "нет сети"

    monkeypatch.setattr(ci, "first_parent_line", lambda sha, limit, **kw: line)
    monkeypatch.setattr(ci, "check_runs",
                        lambda sha, **kw: (list(runs.get(sha, [])), ""))
    monkeypatch.setattr(ci, "gh", lambda *a, **kw: Failed())
    monkeypatch.setattr(ci.gitcmd, "in_repo", lambda *a, **kw: None)
    status = ci.main_line_status(head)
    assert status.kind == ci.MAIN_GREEN, status.note
    assert status.sha == head


def test_ac4_main_line_pattern_red_by_any_matched_part(monkeypatch):
    """Красная третья часть делает образец красным с коммита с кодом.

    Группа: долгоживущий

    Сценарий: линия AC-3, но «Часть полного набора 3/4» на коммите с
    кодом — `failure` (третий прогон коммита). Исход — `MAIN_RED`,
    `failed` — ровно одна запись с именем образца головы, заключением
    `failure` и коммитом с кодом; `red_since` — коммит с кодом.

    Ловит мутацию: исход образца — по первому совпавшему прогону (часть
    1/4 зелёная — исход `MAIN_GREEN`); совпадения не ищутся (исход
    `MAIN_UNKNOWN`); в `failed` — раскрытое имя части вместо образца.
    """
    assert hasattr(ci, "check_name_matches"), "функции ещё нет"
    pattern = "Часть полного набора ${{ matrix.part }}/4"
    head, code = "a" * 40, "b" * 40
    line = [head, code] + [f"{k:040x}"
                           for k in range(ci.MAIN_LINE_MAX_COMMITS - 2)]
    runs = {
        head: [check(pattern, conclusion="skipped"),
               check(ci.FULL_SUITE_JOB, conclusion="skipped"),
               check("Валидация артефактов")],
        code: [check("Часть полного набора 1/4"),
               check("Часть полного набора 2/4"),
               check("Часть полного набора 3/4", conclusion="failure"),
               check("Часть полного набора 4/4"),
               check(ci.FULL_SUITE_JOB), check("Валидация артефактов")],
    }

    class Failed:
        returncode, stdout, stderr = 1, "", "нет сети"

    monkeypatch.setattr(ci, "first_parent_line", lambda sha, limit, **kw: line)
    monkeypatch.setattr(ci, "check_runs",
                        lambda sha, **kw: (list(runs.get(sha, [])), ""))
    monkeypatch.setattr(ci, "gh", lambda *a, **kw: Failed())
    monkeypatch.setattr(ci.gitcmd, "in_repo", lambda *a, **kw: None)
    status = ci.main_line_status(head)
    assert status.kind == ci.MAIN_RED, status.note
    assert list(status.failed) == [(pattern, "failure", code)]
    assert status.red_since == code


def test_ac5_main_line_red_pattern_note_names_run(monkeypatch):
    """Подпись красного образца несёт номер прогона из ссылки части.

    Группа: долгоживущий

    Сценарий: линия AC-4; у красной «Часть полного набора 3/4» ссылка
    `details_url` на прогон 4242, `ci.gh` отвечает ненулевым кодом —
    событие не узнано, номер прогона берётся из ссылки. `note` исхода
    содержит «прогон 4242». Хост ссылки — localhost вместо github.com
    критерия (инвариант 35: в tests/ только адреса localhost); номер
    прогона берётся из пути `/actions/runs/<id>/`, хост в нём не участвует.

    Ловит мутацию: `_main_line_runs` отбирает прогоны для подписи точным
    равенством имени — подпись «событие не определено» без номера
    прогона.
    """
    assert hasattr(ci, "check_name_matches"), "функции ещё нет"
    pattern = "Часть полного набора ${{ matrix.part }}/4"
    head, code = "a" * 40, "b" * 40
    line = [head, code] + [f"{k:040x}"
                           for k in range(ci.MAIN_LINE_MAX_COMMITS - 2)]
    red_part = check("Часть полного набора 3/4", conclusion="failure")
    red_part["details_url"] = "http://localhost/o/r/actions/runs/4242/job/1"
    runs = {
        head: [check(pattern, conclusion="skipped"),
               check(ci.FULL_SUITE_JOB, conclusion="skipped"),
               check("Валидация артефактов")],
        code: [check("Часть полного набора 1/4"),
               check("Часть полного набора 2/4"), red_part,
               check("Часть полного набора 4/4"),
               check(ci.FULL_SUITE_JOB), check("Валидация артефактов")],
    }

    class Failed:
        returncode, stdout, stderr = 1, "", "нет сети"

    monkeypatch.setattr(ci, "first_parent_line", lambda sha, limit, **kw: line)
    monkeypatch.setattr(ci, "check_runs",
                        lambda sha, **kw: (list(runs.get(sha, [])), ""))
    monkeypatch.setattr(ci, "gh", lambda *a, **kw: Failed())
    monkeypatch.setattr(ci.gitcmd, "in_repo", lambda *a, **kw: None)
    status = ci.main_line_status(head)
    assert status.kind == ci.MAIN_RED, status.note
    assert "прогон 4242" in status.note, status.note


def test_ac6_main_line_pattern_without_matches_stays_unknown(monkeypatch):
    """Образец без совпадений на всей линии — «неизвестен», не зелёный.

    Группа: долгоживущий

    Сценарий: голова как в AC-3, коммит с кодом несёт только
    `ci.FULL_SUITE_JOB` и «Валидация артефактов» (`success`), частей нет
    нигде на линии длиной `ci.MAIN_LINE_MAX_COMMITS`. Исход —
    `MAIN_UNKNOWN`, `note` называет образец и «не исполнялись на 200
    коммитах линии».

    Ловит мутацию: образец без совпадений считается зелёным (исход
    `MAIN_GREEN`) или пропущенным (снят из ожидаемых — исход
    `MAIN_GREEN` без строки о неисполнении).
    """
    assert hasattr(ci, "check_name_matches"), "функции ещё нет"
    pattern = "Часть полного набора ${{ matrix.part }}/4"
    head, code = "a" * 40, "b" * 40
    line = [head, code] + [f"{k:040x}"
                           for k in range(ci.MAIN_LINE_MAX_COMMITS - 2)]
    runs = {
        head: [check(pattern, conclusion="skipped"),
               check(ci.FULL_SUITE_JOB, conclusion="skipped"),
               check("Валидация артефактов")],
        code: [check(ci.FULL_SUITE_JOB), check("Валидация артефактов")],
    }

    class Failed:
        returncode, stdout, stderr = 1, "", "нет сети"

    monkeypatch.setattr(ci, "first_parent_line", lambda sha, limit, **kw: line)
    monkeypatch.setattr(ci, "check_runs",
                        lambda sha, **kw: (list(runs.get(sha, [])), ""))
    monkeypatch.setattr(ci, "gh", lambda *a, **kw: Failed())
    monkeypatch.setattr(ci.gitcmd, "in_repo", lambda *a, **kw: None)
    status = ci.main_line_status(head)
    assert status.kind == ci.MAIN_UNKNOWN, status.note
    assert pattern in status.note, status.note
    assert (f"не исполнялись на {ci.MAIN_LINE_MAX_COMMITS} коммитах линии"
            in status.note), status.note


def test_ac7_main_line_pattern_event_divergence_phrase(monkeypatch):
    """Расхождение исхода части по событиям попадает в текст красного main.

    Группа: долгоживущий

    Сценарий: линия AC-4, но «Часть полного набора 3/4» на коммите с
    кодом записана двумя прогонами — `success` в прогоне 4241 (push) и
    `failure` в прогоне 4242 (pull_request); `ci.gh` с кодом 0 отдаёт эти
    прогоны на запрос `actions/runs`. Исход — `MAIN_RED`, `note` несёт
    фразу «исход по событиям расходится: Часть полного набора 3/4 на
    <8 знаков коммита> — зелёная в push, красная в pull_request».

    Ловит мутацию: отбор для подписи переведён на `check_name_matches`, а
    отбор прогонов для фразы о расхождении (`in names`) оставлен точным
    равенством — фразы в `note` нет.
    """
    assert hasattr(ci, "check_name_matches"), "функции ещё нет"
    pattern = "Часть полного набора ${{ matrix.part }}/4"
    head, code = "a" * 40, "b" * 40
    line = [head, code] + [f"{k:040x}"
                           for k in range(ci.MAIN_LINE_MAX_COMMITS - 2)]
    green_part = check("Часть полного набора 3/4")
    green_part["details_url"] = "http://localhost/o/r/actions/runs/4241/job/1"
    red_part = check("Часть полного набора 3/4", conclusion="failure")
    red_part["details_url"] = "http://localhost/o/r/actions/runs/4242/job/1"
    runs = {
        head: [check(pattern, conclusion="skipped"),
               check(ci.FULL_SUITE_JOB, conclusion="skipped"),
               check("Валидация артефактов")],
        code: [check("Часть полного набора 1/4"),
               check("Часть полного набора 2/4"), green_part, red_part,
               check("Часть полного набора 4/4"),
               check(ci.FULL_SUITE_JOB), check("Валидация артефактов")],
    }

    class Answer:
        def __init__(self, returncode, stdout):
            self.returncode, self.stdout, self.stderr = returncode, stdout, ""

    def fake_gh(*args, **kw):
        if any("actions/runs" in str(a) for a in args):
            return Answer(0, '{"workflow_runs": [{"id": 4241, "event": "push"}'
                             ', {"id": 4242, "event": "pull_request"}]}')
        return Answer(1, "")

    monkeypatch.setattr(ci, "first_parent_line", lambda sha, limit, **kw: line)
    monkeypatch.setattr(ci, "check_runs",
                        lambda sha, **kw: (list(runs.get(sha, [])), ""))
    monkeypatch.setattr(ci, "gh", fake_gh)
    monkeypatch.setattr(ci.gitcmd, "in_repo", lambda *a, **kw: None)
    status = ci.main_line_status(head)
    assert status.kind == ci.MAIN_RED, status.note
    phrase = (f"исход по событиям расходится: Часть полного набора 3/4 на "
              f"{code[:8]} — зелёная в push, красная в pull_request")
    assert phrase in status.note, status.note
