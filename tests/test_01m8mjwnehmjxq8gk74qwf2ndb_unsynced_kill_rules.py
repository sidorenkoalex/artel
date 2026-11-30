"""Правила `kill` при неотправленных документах задачи: допуск признака расхождения в переходе, деталь записи журнала, проблема и досылка `doctor`.

Группа: долгоживущий

Красен до реализации: функций `store.unsynced_kill_refusal`, `cleanup.unsynced_kill_detail`, `artifact_branches.unsynced_kill_problem` и `artifact_branches.unsynced_kill_resend` ещё нет (тесты падают на атрибуте), а `cleanup.KILL_UNSYNCED_JOURNAL_ACTION` несёт прежнее значение «kill отклонён: …».

Чистые функции без песочницы: sha и id задач — из `random`, зерно
печатается и входит в текст провала.
"""
import random
import string

import pytest

from orchestrator import cleanup, store
from orchestrator.doctor import artifact_branches

pytestmark = pytest.mark.size("small")

REF_PREFIX = "refs/artifacts/"
ALL_STATES = ("spec_writing", "spec_audit", "spec_gate", "tests_writing",
              "in_dev", "review", "verifying", "acceptance", "merge_gate",
              "awaiting_human", "escalated", "done", "killed")
GIT_REASONS = ("fatal: '/нет/такого/origin.git' does not appear to be a git "
               "repository", "fatal: unable to access origin: Could not "
               "resolve host", "ls-remote не удался")


def seeded() -> tuple[random.Random, int]:
    seed = random.randrange(2 ** 32)
    print(f"зерно: {seed}")
    return random.Random(seed), seed


def sha(rng: random.Random) -> str:
    return f"{rng.getrandbits(160):040x}"


def task_id(rng: random.Random) -> str:
    alphabet = string.digits + string.ascii_uppercase
    return "01" + "".join(rng.choice(alphabet) for _ in range(18))


@pytest.mark.parametrize("state", ALL_STATES)
def test_ac7_flag_off_never_refuses(state):
    """Признак расхождения выключен — правило допускает переход в любое состояние.

    Ловит мутацию: правило отказывает по одному целевому состоянию, не
    глядя на признак (`state != "killed"` без `docs_unsynced`), — обычный
    переход `set_state` без признака получил бы отказ.
    """
    assert store.unsynced_kill_refusal(state, False) is None


@pytest.mark.parametrize("state", ALL_STATES)
def test_ac7_flag_on_admits_only_killed(state):
    """Признак включён — допускается только `killed`, любое другое состояние даёт непустую строку отказа.

    Ловит мутацию: правило при включённом признаке возвращает `None` для
    всех состояний (проверка снята) — признак становится обходом паспорта
    для `escalated`/`done`/`in_dev`; либо отказывает и для `killed` — `kill`
    с расходящейся ссылкой не закрывает задачу.
    """
    refusal = store.unsynced_kill_refusal(state, True)

    if state == "killed":
        assert refusal is None
    else:
        assert isinstance(refusal, str) and refusal.strip(), (
            f"нет отказа для {state}: {refusal!r}")


def test_ac11_problem_none_only_when_heads_equal():
    """Проблема `doctor` — `None` только при равных головах; иначе строка называет задачу и ссылку, а без локальной ссылки — и `docs --fetch-all`.

    Сценарий: на случайных id и sha — головы равны; обе есть и разные;
    в `origin` ссылки нет (`origin == ""`); локальной ссылки нет.

    Ловит мутацию: `origin == ""` читается как совпадение (проверка
    только «оба sha непусты и разные») — задача без ссылки в `origin` не
    предупреждается; либо текст без локальной ссылки не называет
    `docs --fetch-all` — Оператор не видит хода восстановления.
    """
    rng, seed = seeded()
    for _ in range(20):
        task = task_id(rng)
        ref = REF_PREFIX + task
        local, origin = sha(rng), sha(rng)
        cases = {
            "равны": (local, local),
            "разные": (local, origin),
            "нет в origin": (local, ""),
            "нет локально": ("", origin),
        }
        for name, (loc, org) in cases.items():
            problem = artifact_branches.unsynced_kill_problem(task, ref, loc, org)
            why = f"{name}: {problem!r} (зерно {seed})"
            if name == "равны":
                assert problem is None, why
                continue
            assert isinstance(problem, str) and problem.strip(), why
            assert task in problem, why
            assert ref in problem, why
            if name == "нет локально":
                assert "docs --fetch-all" in problem, why


def test_ac11_resend_only_from_anchor_not_yet_in_origin():
    """Досылка разрешена только при непустой опорной точке, локальной голове, равной ей, и голове в `origin`, отличной от локальной.

    Сценарий: полный перебор опорной точки, локальной головы и головы в
    `origin` из пустой строки и случайных sha; отдельно —
    `unsynced_kill_resend("", "", X)`.

    Ловит мутацию: досылка не сверяет локальную голову с опорной точкой —
    ссылка, сдвинутая после `kill`, уезжает в `origin`; либо пустая
    опорная точка разрешает досылку пустой локальной головы.
    """
    rng, seed = seeded()
    a, b, c = sha(rng), sha(rng), sha(rng)
    for anchor in ("", a, b):
        for local in ("", a, b):
            for origin in ("", a, b, c):
                expected = bool(anchor) and local == anchor and local != origin
                got = artifact_branches.unsynced_kill_resend(anchor, local, origin)
                assert bool(got) == expected, (
                    f"anchor={anchor!r} local={local!r} origin={origin!r}: "
                    f"{got!r} (зерно {seed})")
    for origin in ("", a):
        assert artifact_branches.unsynced_kill_resend("", "", origin) is False


def test_ac13_journal_action_value():
    """Константа действия журнала сохраняет имя и несёт действие «kill: документы задачи не отправлены».

    Ловит мутацию: константа оставлена с прежним значением «kill
    отклонён: документы не совпадают с origin» — журнал называет отказ,
    которого не было.
    """
    assert cleanup.KILL_UNSYNCED_JOURNAL_ACTION == "kill: документы задачи не отправлены"


def test_ac13_detail_names_both_sides_and_absence():
    """Деталь записи журнала несёт локальный sha и sha в `origin`, причину отказа `origin`, а отсутствие ссылки с любой стороны называет словом «нет».

    Сценарий: на случайных sha и причинах — обе головы известны; `origin`
    не ответил (непустая причина); ссылки в `origin` нет; локальной
    ссылки нет.

    Ловит мутацию: при непустой причине деталь теряет локальный sha (или
    причину); пустой sha в `origin` выводится пустым местом вместо «в
    origin: нет»; пустой локальный sha не называется «локально: нет».
    """
    rng, seed = seeded()
    for _ in range(20):
        local, origin = sha(rng), sha(rng)
        reason = f"{rng.choice(GIT_REASONS)} #{rng.randrange(10 ** 6)}"

        both = cleanup.unsynced_kill_detail(local, origin, "")
        assert local in both and origin in both, f"{both!r} (зерно {seed})"

        silent = cleanup.unsynced_kill_detail(local, "", reason)
        assert local in silent and reason in silent, f"{silent!r} (зерно {seed})"

        absent = cleanup.unsynced_kill_detail(local, "", "")
        assert local in absent and "в origin: нет" in absent, (
            f"{absent!r} (зерно {seed})")

        no_local = cleanup.unsynced_kill_detail("", origin, "")
        assert "локально: нет" in no_local and origin in no_local, (
            f"{no_local!r} (зерно {seed})")
