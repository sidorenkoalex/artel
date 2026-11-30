"""Правила `doctor` о неотправленном: строка кодовой ветки (`branch_problem`) и решение о досылке ссылки документов (`ref_resend_decision`).

Группа: долгоживущий

Красен до реализации: модуля `orchestrator.doctor.unsent` ещё нет — импорт в теле каждого теста падает `ModuleNotFoundError`.

Планка провалидирована временным стабом модуля: все методы зелёные, стаб
удалён.

Поверхность решения — чистые функции `orchestrator.doctor.unsent`; git, БД
и процессы не нужны. Конечные варианты (исключения, исходы) перебираются
литералами `parametrize`; id задачи, имя ветки, sha и состояние незакрытой
задачи — из `random`, зерно печатается и входит в текст провала.
"""
import random

import pytest

from orchestrator import fsm

pytestmark = pytest.mark.size("small")

HEX = "0123456789abcdef"
ID_CHARS = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
SEND = "отправить"


@pytest.fixture
def rng():
    """Генератор входов теста; зерно печатается."""
    seed = random.randrange(2 ** 32)
    print(f"зерно: {seed}")
    gen = random.Random(seed)
    gen.seed_value = seed
    return gen


def sha(rng) -> str:
    return "".join(rng.choice(HEX) for _ in range(40))


def task_id(rng) -> str:
    return "01" + "".join(rng.choice(ID_CHARS) for _ in range(24))


def branch(rng, tid: str) -> str:
    return f"task/{tid.lower()}-" + "".join(rng.choice("abcdefghijk") for _ in range(6))


def open_state(rng) -> str:
    return rng.choice([s for s in fsm.STATES
                       if s not in fsm.TERMINAL_STATES and s != "awaiting_human"])


def why(rng, text: str) -> str:
    return f"{text} (зерно {rng.seed_value})"


def warn_input(rng, origin_kind: str, ahead) -> dict:
    """Вход, дающий предупреждение: незакрытая задача без lease, не канарейка, с локальной веткой."""
    tid = task_id(rng)
    local = sha(rng)
    origin = None if origin_kind == "absent" else sha(rng)
    return dict(task_id=tid, state=open_state(rng), canary=False,
                branch=branch(rng, tid), local=local, origin=origin,
                ahead=ahead, live_lease=False)


def expected_warn(i: dict) -> str:
    if i["origin"] is None:
        return (f"{i['task_id']}: ветка {i['branch']} не отправлена — "
                f"локально {i['local']}, в origin её нет")
    return (f"{i['task_id']}: ветка {i['branch']} расходится с origin — "
            f"локально {i['local']}, в origin {i['origin']}")


# --- AC-1: строка кодовой ветки ---------------------------------------------


@pytest.mark.parametrize("origin_kind", ["absent", "differs"])
def test_ac1_branch_problem_warn_texts(rng, origin_kind):
    """Незакрытая задача с веткой впереди базы: ветки в `origin` нет — текст «не отправлена», головы различаются — «расходится с origin», оба ровно по формуле.

    Ловит мутацию: случай «ветки в origin нет» не подключён (функция
    отдаёт `None` или текст расхождения с пустым sha) либо в тексте
    перепутаны локальный sha и sha в `origin` — строка не равна формуле.
    """
    i = warn_input(rng, origin_kind, ahead=rng.randint(1, 50))
    from orchestrator.doctor import unsent

    got = unsent.branch_problem(**i)

    assert got == expected_warn(i), why(rng, f"{i}: {got!r}")


def test_ac1_branch_problem_equal_heads_none(rng):
    """Голова ветки в `origin` равна локальной — строки нет.

    Ловит мутацию: сверяется наличие имени ветки в `origin`, а не равенство
    голов (или сравнение перевёрнуто) — совпадающая ветка даёт строку.
    """
    i = warn_input(rng, "differs", ahead=rng.randint(1, 50))
    i["origin"] = i["local"]
    from orchestrator.doctor import unsent

    assert unsent.branch_problem(**i) is None, why(rng, f"{i}")


@pytest.mark.parametrize("origin_kind", ["absent", "differs"])
def test_ac1_branch_problem_unknown_ahead_warns(rng, origin_kind):
    """`ahead=None` (число коммитов над базой не посчитано) — то же предупреждение, что при `ahead > 0` на том же входе.

    Ловит мутацию: `None` у `ahead` читается как ноль (`not ahead`) —
    задача молча исключается, функция отдаёт `None`.
    """
    i = warn_input(rng, origin_kind, ahead=rng.randint(1, 50))
    from orchestrator.doctor import unsent
    positive = unsent.branch_problem(**i)

    got = unsent.branch_problem(**{**i, "ahead": None})

    assert positive is not None, why(rng, f"{i}")
    assert got == positive, why(rng, f"{i}: {got!r} != {positive!r}")


@pytest.mark.parametrize("origin_kind", ["absent", "differs"])
@pytest.mark.parametrize("exclusion", ["done", "killed", "awaiting_human",
                                       "canary", "no_local", "ahead_zero",
                                       "live_lease"])
def test_ac1_branch_problem_each_exclusion_none(rng, exclusion, origin_kind):
    """Каждое исключение требования 2 по отдельности на входе, который без него дал бы предупреждение, — `None`.

    Исключения: закрытое состояние из `fsm.TERMINAL_STATES` (`done`,
    `killed`), `awaiting_human`, канарейка, нет локальной ветки
    (`local=""`), `ahead=0`, живой lease.

    Ловит мутацию: одно из исключений снято (например, проверка
    `awaiting_human` или живого lease выпала) — задача даёт предупреждение.
    """
    i = warn_input(rng, origin_kind, ahead=rng.randint(1, 50))
    from orchestrator.doctor import unsent
    assert unsent.branch_problem(**i) is not None, why(rng, f"без исключения: {i}")
    if exclusion in ("done", "killed"):
        assert exclusion in fsm.TERMINAL_STATES
        i["state"] = exclusion
    elif exclusion == "awaiting_human":
        i["state"] = "awaiting_human"
    elif exclusion == "canary":
        i["canary"] = True
    elif exclusion == "no_local":
        i["local"] = ""
    elif exclusion == "ahead_zero":
        i["ahead"] = 0
    else:
        i["live_lease"] = True

    got = unsent.branch_problem(**i)

    assert got is None, why(rng, f"{exclusion}: {i} -> {got!r}")


# --- AC-4: решение о досылке ссылки документов ----------------------------------


def sendable(rng, kind: str) -> dict:
    """Вход, дающий «отправить»: ссылки в `origin` нет либо её голова — предок локальной."""
    local = sha(rng)
    if kind == "absent":
        return dict(canary=False, local=local, origin=None,
                    origin_is_ancestor=False, live_lease=False)
    return dict(canary=False, local=local, origin=sha(rng),
                origin_is_ancestor=True, live_lease=False)


@pytest.mark.parametrize("kind", ["absent", "ancestor"])
def test_ac4_resend_decision_sends(rng, kind):
    """Ссылки в `origin` нет либо голова `origin` — предок локальной — решение ровно «отправить».

    Ловит мутацию: проверка предка перевёрнута или отсутствие ссылки в
    `origin` читается как «нечего отправлять» — решение не «отправить».
    """
    i = sendable(rng, kind)
    from orchestrator.doctor import unsent

    assert unsent.ref_resend_decision(**i) == SEND, why(rng, f"{i}")


def refused(decision) -> bool:
    return isinstance(decision, str) and decision.strip() != "" and decision != SEND


@pytest.mark.parametrize("ancestor", [True, False])
def test_ac4_resend_decision_equal_heads_refused(rng, ancestor):
    """Головы равны — непустая причина, не «отправить» (нечего отправлять).

    Ловит мутацию: равенство голов не проверяется, а голова считается
    своим предком — совпадающая ссылка получает «отправить».
    """
    local = sha(rng)
    i = dict(canary=False, local=local, origin=local,
             origin_is_ancestor=ancestor, live_lease=False)
    from orchestrator.doctor import unsent

    got = unsent.ref_resend_decision(**i)

    assert refused(got), why(rng, f"{i}: {got!r}")


def test_ac4_resend_decision_diverged_refused(rng):
    """В `origin` коммиты, которых нет локально (головы различны, голова `origin` не предок), — непустая причина.

    Ловит мутацию: признак предка не учитывается (`origin != local` —
    «отправить») — расходящаяся ссылка отправляется.
    """
    i = dict(canary=False, local=sha(rng), origin=sha(rng),
             origin_is_ancestor=False, live_lease=False)
    from orchestrator.doctor import unsent

    got = unsent.ref_resend_decision(**i)

    assert refused(got), why(rng, f"{i}: {got!r}")


@pytest.mark.parametrize("kind", ["absent", "ancestor"])
@pytest.mark.parametrize("flag", ["live_lease", "canary"])
def test_ac4_resend_decision_lease_or_canary_refused(rng, kind, flag):
    """Живой lease либо канареечная задача на входе, который без этого признака дал бы «отправить», — непустая причина.

    Ловит мутацию: признак живого lease или канарейки не проверяется —
    ссылка задачи с идущим циклом или канареечной задачи отправляется.
    """
    i = sendable(rng, kind)
    from orchestrator.doctor import unsent
    assert unsent.ref_resend_decision(**i) == SEND, why(rng, f"без признака: {i}")
    i[flag] = True

    got = unsent.ref_resend_decision(**i)

    assert refused(got), why(rng, f"{flag}: {i} -> {got!r}")


@pytest.mark.parametrize("ancestor", [False, True])
def test_ac4_resend_decision_no_local_ref_refused(rng, ancestor):
    """Локальной ссылки нет (`local=""`, ссылки в `origin` нет) — непустая причина, не «отправить».

    Ловит мутацию: отбор без проверки локальной ссылки — «ссылки в origin
    нет» даёт «отправить» и задаче без локальной ссылки.
    """
    i = dict(canary=False, local="", origin=None,
             origin_is_ancestor=ancestor, live_lease=False)
    from orchestrator.doctor import unsent

    got = unsent.ref_resend_decision(**i)

    assert refused(got), why(rng, f"{i}: {got!r}")
