"""AC-8: тело гейта мержа `_cmd_approve_merge_gate` с аргументом `t`, несущим
только ветку, отдаёт новой проверке строку задачи из базы.

Группа: разовый
Красен до реализации: в теле гейта мержа ещё нет проверки формы и сетевых адресов — ветка с паузой в `tests/` не эскалирует задачу.

Разовая группа — решение Оператора (ANSWER-2, п.2): тест зовёт закрытое
`_cmd_approve_merge_gate` и подменяет закрытые шаги тела гейта до новой
проверки и следующий за ней `_ensure_branch_head_published`; долгоживущему
файлу закрытые имена недоступны.

Git не запускается: `orchestrator.gitcmd.diff_base`, `diff_name_status` и
`show` подменены; `show` отдаёт текст базы по ревизии, которую вернула
подмена `diff_base`, иначе — текст головы. Строка задачи — во временной БД
песочницы `tmp_root`. Имена — от зерна; зерно печатается и входит в текст
каждого провала.

Провалидировано временным стабом новой проверки (строка задачи из базы,
цепочка `_run_gates` «сетевые адреса — форма», эскалация находки) и её
вызовом за гейтом неослабления: тест зелёный; стаб удалён, не закоммичен.
"""
import contextlib
import io
import random
from unittest import mock

import pytest

from orchestrator import config, fsm_merge_gate, idgen, store

pytestmark = pytest.mark.size("small")

GIT_ACTION = "approve отклонён: проверка формы невозможна: git не ответил"
ESCALATED = "-> escalated"
BASE_REV = "zbase0000rev"
HEADER = "import time\n\nimport pytest\n\n\n"
ALPHABET = "abcdefghijklmnopqrstuvwxyz"
# Шаги тела гейта мержа до новой проверки (подменены проходом).
EARLIER_STEPS = (("_profile_refusal_exit", None), ("_docs_ref_unsynced", False),
                 ("_protected_path_diff_gate", False),
                 ("_test_integrity_diff_gate", False))


@pytest.fixture
def seed():
    value = random.randrange(1 << 30)
    print(f"зерно: {value}")
    return value


@pytest.fixture
def task(tmp_root):
    """(соединение временной БД, id задачи артели на `merge_gate`)."""
    store.create_schema(store.db())
    conn = store.db()
    task_id = idgen.new_task_id()
    store.insert_task(conn, task_id, "Задача гейта мержа", "merge_gate",
                      f"task/{task_id.lower()}-form", config.DEFAULT_TARGET,
                      25.0)
    return conn, task_id


def git_patches(path: str, head: str, base: str) -> contextlib.ExitStack:
    def show(rev, rel, *, repo=None):
        text = base if rev == BASE_REV else head
        return (text, "") if rel == path else (None, "git не ответил")

    stack = contextlib.ExitStack()
    stack.enter_context(mock.patch("orchestrator.gitcmd.diff_base",
                                   return_value=BASE_REV))
    stack.enter_context(mock.patch("orchestrator.gitcmd.diff_name_status",
                                   return_value=[("M", path, None)]))
    stack.enter_context(mock.patch("orchestrator.gitcmd.show", show))
    return stack


def steps(conn, task_id: str) -> list:
    return [(r["action"], r["detail"] or "")
            for r in store.task_steps(conn, task_id)]


def test_ac8_body_reads_task_row_not_branch_only_argument(seed, task):
    """Тело гейта мержа с `t={"branch": …}` эскалирует ветку с паузой без `KeyError`, на чистой ветке доходит до публикации головы.

    Сценарий: `_cmd_approve_merge_gate(conn, id, "merge_gate", {"branch":
    <ветка>})`; шаги тела до новой проверки подменены проходом, следующий
    шаг `_ensure_branch_head_published` подменён и отвечает отказом.
    Ветка с добавленной функцией `time.sleep(1)` в существующем файле
    `tests/` — исключения нет, задача в `escalated`, деталь называет
    функцию. Чистая ветка — в журнале нет эскалации и записи «approve
    отклонён: проверка формы невозможна: git не ответил», задача не в
    `escalated`, подменённый следующий шаг вызван.

    Ловит мутацию: гейтам передаётся аргумент `t` тела гейта мержа —
    `KeyError: 'is_canary'`; на чистой ветке маршрут обрывается после
    новых проверок (следующий шаг не вызван); проверка не подключена к
    телу гейта мержа (ветка с паузой не эскалирует).
    """
    rng = random.Random(seed)

    def word() -> str:
        return "".join(rng.choice(ALPHABET) for _ in range(7))

    def note(text) -> str:
        return f"зерно: {seed}; {text}"

    conn, task_id = task
    branch = store.get_task(conn, task_id)["branch"]
    path = f"tests/test_{word()}.py"
    slow = f"test_{word()}_slow"
    base = HEADER + f"def test_{word()}_base():\n    assert {rng.randint(1, 9)} > 0\n"
    dirty = base + "\n\n" + f"def {slow}():\n    time.sleep(1)\n"
    clean = base + "\n\n" + (f"def test_{word()}_new():\n"
                             f"    assert {rng.randint(1, 9)} > 0\n")

    def run(head: str):
        publish = mock.Mock(return_value="refused")
        with contextlib.ExitStack() as stack:
            stack.enter_context(git_patches(path, head, base))
            for name, value in EARLIER_STEPS:
                stack.enter_context(mock.patch.object(
                    fsm_merge_gate, name, return_value=value))
            stack.enter_context(mock.patch.object(
                fsm_merge_gate, "_ensure_branch_head_published", publish))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                fsm_merge_gate._cmd_approve_merge_gate(
                    conn, task_id, "merge_gate", {"branch": branch})
        return publish, buf.getvalue()

    publish, out = run(dirty)
    assert store.get_task(conn, task_id)["state"] == "escalated", note(
        f"{out}\n{steps(conn, task_id)}")
    escalations = [d for a, d in steps(conn, task_id) if ESCALATED in a]
    assert escalations and slow in escalations[-1], note(steps(conn, task_id))

    store.update_task(conn, task_id, state="merge_gate")
    before = len(steps(conn, task_id))
    publish, out = run(clean)
    new = steps(conn, task_id)[before:]
    assert store.get_task(conn, task_id)["state"] != "escalated", note(new)
    assert not [a for a, _d in new if ESCALATED in a or a == GIT_ACTION], \
        note(new)
    assert publish.called, note(
        f"_ensure_branch_head_published не вызван: {out}\n{new}")
