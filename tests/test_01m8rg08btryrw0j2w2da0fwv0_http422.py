"""Признак «GitHub не нашёл коммит» — по коду `HTTP 422` отдельным словом, а не по подстроке «422».

Группа: долгоживущий

Красен до реализации: публичного `ci.commit_not_found_in_origin` ещё нет — тесты AC-1 падают на атрибуте; признак сверяет подстроку «422», поэтому отказ 403 лимита запросов с «422» в идентификаторе пользователя `verifying_status` читает как «голова ветки не в origin», а `main_line_status` — как `MAIN_RUNNING` «GitHub ещё не видит коммит» (красны тесты AC-2 на лимите); `branch_status` и исходы на настоящем 422 держат нынешнее поведение и зелёны.

Сценарий: модульные тесты без песочницы. Вызов `gh` — подмена публичного
`ci.gh` (сеть не используется): чтение check-runs отвечает ненулевым кодом
с текстом отказа в stderr, `gh run list` — списком запусков по ветке.
Голова ветки — подмена публичного `ci.head_sha`, первая родительская линия
main — подмена публичного `ci.first_parent_line` (git не вызывается).
Ветка, sha и идентификаторы пользователя — из `random`; зерно печатается и
входит в текст провала.
"""
import json
import random
import string
from types import SimpleNamespace
from unittest import mock

import pytest

from orchestrator import ci

pytestmark = pytest.mark.size("small")

HEX = "0123456789abcdef"
LIMIT_TEXT = "API rate limit exceeded for user ID {uid}."


def new_rng() -> tuple[random.Random, int]:
    seed = random.randrange(2 ** 32)
    print(f"зерно: {seed}")
    return random.Random(seed), seed


def random_sha(rng: random.Random) -> str:
    return "".join(rng.choice(HEX) for _ in range(40))


def random_branch(rng: random.Random) -> str:
    word = "".join(rng.choice(string.ascii_lowercase) for _ in range(8))
    return f"task/{word}-{rng.randrange(10 ** 3)}"


def digits(rng: random.Random, n: int) -> str:
    return "".join(rng.choice("0123456789") for _ in range(n))


def user_id_with_422(rng: random.Random) -> str:
    """Идентификатор пользователя с «422» внутри, в случайной позиции."""
    left, right = rng.randrange(0, 4), rng.randrange(0, 4)
    uid = str(rng.randrange(1, 10)) + digits(rng, left) + "422" + digits(rng, right)
    return uid


def user_id_without_422(rng: random.Random) -> str:
    while True:
        uid = str(rng.randrange(10 ** 5, 10 ** 7))
        if "422" not in uid:
            return uid


def limit_stderr(uid: str) -> str:
    """Stderr `gh` на отказ 403 лимита запросов — форма настоящего `gh`."""
    return f"gh: {LIMIT_TEXT.format(uid=uid)} (HTTP 403)\n"


def gh_why(stderr: str) -> str:
    """Причина отказа чтения check-runs, как её называет `ci`."""
    return f"gh не ответил: {stderr.strip()}"


def answer(code: int, stdout: str, stderr: str) -> SimpleNamespace:
    """Ответ подменённого `gh` — поля `CompletedProcess`, которые читает `ci`."""
    return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


def fake_gh(check_runs_stderr: str, branch: str, listed: bool):
    """Подмена `ci.gh`: check-runs отказывают, `gh run list` — по `listed`."""
    def gh(*args, timeout=None, repo=None):
        if args[:1] == ("api",) and "/check-runs" in args[1]:
            return answer(1, "", check_runs_stderr)
        if args[:2] == ("run", "list"):
            payload = ([{"headBranch": branch, "status": "in_progress",
                         "conclusion": ""}] if listed else [])
            return answer(0, json.dumps(payload), "")
        return answer(1, "", "gh: нет ответа подмены\n")
    return gh


def branch_outcomes(check_runs_stderr: str, branch: str, sha: str,
                    listed: bool) -> tuple:
    """(исход `verifying_status`, исход `branch_status`) при подменённом `gh`."""
    with mock.patch.object(ci, "gh", fake_gh(check_runs_stderr, branch, listed)), \
            mock.patch.object(ci, "head_sha",
                              lambda b, repo=None: (sha, "")):
        return ci.verifying_status(branch), ci.branch_status(branch)


def main_outcome(check_runs_stderr: str, line: list) -> "ci.MainLineStatus":
    """Исход `main_line_status` опорного коммита `line[0]` при подменённом `gh`."""
    with mock.patch.object(ci, "gh", fake_gh(check_runs_stderr, "main", False)), \
            mock.patch.object(ci, "first_parent_line",
                              lambda sha, limit, repo=None: list(line)):
        return ci.main_line_status(line[0])


@pytest.mark.parametrize("why, expected", [
    ("gh не ответил: HTTP 422: No commit found for SHA: abc", True),
    ("gh не ответил: No commit found for SHA: abc (HTTP 422)", True),
    ("API rate limit exceeded for user ID 1422567.", False),
    ("gh не ответил: gh: API rate limit exceeded for user ID 1422567. (HTTP 403)",
     False),
    ("No commit found for SHA: 4224a6f0", False),
    ("gh не ответил: HTTP 4220", False),
    ("gh не ответил: HTTP 1422", False),
    ("gh не ответил: XHTTP 422", False),
    ("gh не ответил: _HTTP 422", False),
    ("gh не ответил: 1HTTP 422", False),
    ("gh не ответил: gh молчал дольше 10 с", False),
])
def test_ac1_public_sign_by_http_422_word(why, expected):
    """Публичный признак на входах критерия: истинен только у `HTTP 422` отдельным словом.

    Формы `HTTP 422:` и `(HTTP 422)` — истина; лимит 403 с «422» в
    идентификаторе, sha с «422», `HTTP 4220`, `HTTP 1422`, буква,
    подчёркивание или цифра вплотную перед `HTTP` и таймаут — ложь.

    Ловит мутацию: признак оставлен подстрокой «422» (лимит 403 и sha
    `4224a6f0` дают истину); граница слова справа от 422 не проверяется
    (`HTTP 4220` — истина); граница слева от `HTTP` не проверяется
    (`XHTTP 422`, `_HTTP 422`, `1HTTP 422` — истина).
    """
    assert ci.commit_not_found_in_origin(why) is expected, why


def test_ac1_public_sign_on_random_texts():
    """Случайные тексты: «422» в идентификаторе и sha — ложь, `HTTP 422` словом — истина.

    Идентификатор пользователя с «422» в случайной позиции в тексте лимита
    403, sha с «422» внутри в тексте «No commit found» без кода и та же
    фраза с кодом в формах `HTTP 422: …` и `… (HTTP 422)`.

    Ловит мутацию: признак сверяет подстроку «422» или `HTTP 42` без
    границы слова — лимит 403 со случайным идентификатором, содержащим
    «422», читается как HTTP 422.
    """
    rng, seed = new_rng()
    for _ in range(50):
        uid = user_id_with_422(rng)
        limit = gh_why(limit_stderr(uid))
        assert ci.commit_not_found_in_origin(limit) is False, \
            f"зерно {seed}: {limit}"
        sha = random_sha(rng)
        cut = rng.randrange(0, 37)
        sha = sha[:cut] + "422" + sha[cut + 3:]
        bare = f"gh не ответил: No commit found for SHA: {sha}"
        assert ci.commit_not_found_in_origin(bare) is False, \
            f"зерно {seed}: {bare}"
        for real in (f"gh не ответил: HTTP 422: No commit found for SHA: {sha}",
                     f"gh не ответил: gh: No commit found for SHA: {sha} "
                     f"(HTTP 422)"):
            assert ci.commit_not_found_in_origin(real) is True, \
                f"зерно {seed}: {real}"


@pytest.mark.parametrize("listed", [True, False])
def test_ac2_verifying_status_rate_limit_with_422_in_user_id(listed):
    """`verifying_status` на лимите 403 с «422» в идентификаторе — исход и текст как без «422».

    Чтение check-runs головы ветки артели отказывает текстом лимита 403;
    `gh run list` по ветке показывает запуск (`listed`) либо нет. Исход с
    идентификатором `1422567` и со случайным, содержащим «422», равен
    исходу с идентификатором без «422» (с той же заменой текста причины):
    `VERIFYING_RUNNING` / `VERIFYING_NONE` с текстом «статус check-runs
    коммита <sha[:8]> неизвестен (<причина>)…».

    Ловит мутацию: в `verifying_status` признак сверяет подстроку «422» —
    лимит возвращает `VERIFYING_NONE` с «голова ветки не в origin», и пульт
    толкает голову в origin вместо ожидания CI.
    """
    rng, seed = new_rng()
    sha, branch = random_sha(rng), random_branch(rng)
    short = sha[:8]
    control_uid = user_id_without_422(rng)
    control, _ = branch_outcomes(limit_stderr(control_uid), branch, sha, listed)
    kind = ci.VERIFYING_RUNNING if listed else ci.VERIFYING_NONE
    for uid in ("1422567", user_id_with_422(rng)):
        why = gh_why(limit_stderr(uid))
        got, _ = branch_outcomes(limit_stderr(uid), branch, sha, listed)
        expected = (control[0], control[1].replace(
            LIMIT_TEXT.format(uid=control_uid), LIMIT_TEXT.format(uid=uid)))
        assert got == expected, f"зерно {seed}, id {uid}"
        assert got[0] == kind, f"зерно {seed}, id {uid}: {got}"
        assert got[1].startswith(
            f"статус check-runs коммита {short} неизвестен ({why})"), \
            f"зерно {seed}, id {uid}: {got}"


@pytest.mark.parametrize("uid_kind", ["literal", "random_422", "without_422"])
def test_ac2_branch_status_rate_limit_unknown(uid_kind):
    """`branch_status` на лимите 403 — «статус CI коммита <sha[:8]> неизвестен: <причина>» с «422» и без.

    Ловит мутацию: `branch_status` начинает звать признак прежней
    подстрокой и на лимите с «422» в идентификаторе отвечает иным текстом,
    чем без «422» (например «голова ветки не в origin»).
    """
    rng, seed = new_rng()
    sha, branch = random_sha(rng), random_branch(rng)
    uid = {"literal": "1422567", "random_422": user_id_with_422(rng),
           "without_422": user_id_without_422(rng)}[uid_kind]
    stderr = limit_stderr(uid)
    _, got = branch_outcomes(stderr, branch, sha, False)
    assert got == (False, f"статус CI коммита {sha[:8]} неизвестен: "
                          f"{gh_why(stderr)}"), f"зерно {seed}, id {uid}"


@pytest.mark.parametrize("form", ["code_first", "code_last"])
def test_ac2_real_422_outcomes_unchanged(form):
    """Настоящий 422 «No commit found»: `verifying_status` — «голова ветки не в origin», `branch_status` — «неизвестен».

    Ловит мутацию: новый признак не узнаёт настоящий отказ `HTTP 422: No
    commit found for SHA: …` (например, ждёт только форму `(HTTP 422)` или
    требует границу, которой после «422:» нет) — `verifying_status` уходит в
    «проверок нет» по `gh run list`, и пульт не отправляет голову в origin.
    """
    rng, seed = new_rng()
    sha, branch = random_sha(rng), random_branch(rng)
    stderr = {"code_first": f"HTTP 422: No commit found for SHA: {sha}\n",
              "code_last": f"gh: No commit found for SHA: {sha} (HTTP 422)\n"}[form]
    for listed in (True, False):
        verifying, branch_res = branch_outcomes(stderr, branch, sha, listed)
        assert verifying[0] == ci.VERIFYING_NONE, f"зерно {seed}: {verifying}"
        assert verifying[1].startswith(ci.HEAD_NOT_IN_ORIGIN_NOTE), \
            f"зерно {seed}: {verifying}"
        assert branch_res == (False, f"статус CI коммита {sha[:8]} "
                                     f"неизвестен: {gh_why(stderr)}"), \
            f"зерно {seed}: {branch_res}"


@pytest.mark.parametrize("uid_kind", ["literal", "random_422"])
def test_ac2_main_line_status_rate_limit_with_422_is_unknown(uid_kind):
    """`main_line_status` на лимите 403 с «422» в идентификаторе — `MAIN_UNKNOWN`, как без «422».

    Чтение check-runs опорного коммита (первого коммита линии) отказывает
    текстом лимита 403. `kind == MAIN_UNKNOWN`, `note` — «CI main
    <sha[:8]> не подтверждён: статус CI коммита <sha[:8]> неизвестен:
    <причина>», и исход равен исходу на идентификаторе без «422» с той же
    заменой текста причины.

    Ловит мутацию: в `main_line_status` признак проверяется прежней
    подстрокой — лимит даёт `MAIN_RUNNING` «GitHub ещё не видит коммит».
    """
    rng, seed = new_rng()
    line = [random_sha(rng) for _ in range(3)]
    short = line[0][:8]
    uid = "1422567" if uid_kind == "literal" else user_id_with_422(rng)
    control_uid = user_id_without_422(rng)
    control = main_outcome(limit_stderr(control_uid), line)
    stderr = limit_stderr(uid)
    got = main_outcome(stderr, line)
    assert got.kind == ci.MAIN_UNKNOWN, f"зерно {seed}: {got}"
    assert got.note == (f"CI main {short} не подтверждён: статус CI коммита "
                        f"{short} неизвестен: {gh_why(stderr)}"), \
        f"зерно {seed}: {got.note}"
    assert control.kind == got.kind, f"зерно {seed}: {control}"
    assert got.note == control.note.replace(
        LIMIT_TEXT.format(uid=control_uid), LIMIT_TEXT.format(uid=uid)), \
        f"зерно {seed}: {control.note}"


@pytest.mark.parametrize("form", ["code_first", "code_last"])
def test_ac2_main_line_status_real_422_is_running(form):
    """`main_line_status` на настоящем 422 опорного коммита — `MAIN_RUNNING` «GitHub ещё не видит коммит».

    Ловит мутацию: новый признак не узнаёт настоящий отказ `HTTP 422: No
    commit found for SHA: …` — `main_line_status` отвечает `MAIN_UNKNOWN`
    «статус CI коммита … неизвестен» сразу после push в main.
    """
    rng, seed = new_rng()
    line = [random_sha(rng) for _ in range(3)]
    short = line[0][:8]
    stderr = {"code_first": f"HTTP 422: No commit found for SHA: {line[0]}\n",
              "code_last": f"gh: No commit found for SHA: {line[0]} "
                           f"(HTTP 422)\n"}[form]
    got = main_outcome(stderr, line)
    assert got.kind == ci.MAIN_RUNNING, f"зерно {seed}: {got}"
    assert got.note.startswith(f"CI main {short} не подтверждён: GitHub ещё "
                               f"не видит коммит {short}"), \
        f"зерно {seed}: {got.note}"
