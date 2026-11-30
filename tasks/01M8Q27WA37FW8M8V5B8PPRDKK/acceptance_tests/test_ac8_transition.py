"""Гейт формы тестов в переходе `in_dev -> verifying` целиком: место в
цепочке гейтов на настоящем git песочницы и её БД.

Группа: разовый
Красен до реализации: гейт формы не подключён к переходу in_dev — сценарий 1 доходит до подмены гейта по исходам без отказа «переход отклонён: форма тестов»; сценарии 2–4 держат прежнее старшинство и зелёные с рождения.

Разовый по ANSWER-1 п.2 и п.3: подмена
`fsm_advance._outcome_integrity_gate_refuses` — закрытое имя; место гейта
в цепочке держит эта планка на приёмке задачи. Безопасная форма: во всех
сценариях гейт неослабления по исходам подменён отказом, который
записывает факт вызова и останавливает переход, — полный набор `tests/`
внутри теста не запускается.

Песочница — `real_git` (`tests.sandbox.RealGitSandbox`): в `main` клона
артели закоммичены два файла тестов — файл A с чистой функцией и
функцией с `time.sleep(1)`, файл B с одной функцией; `origin` синхронен с
`main`. Каждый сценарий — своя задача артели в `in_dev` (зона `tests/`),
своя рабочая копия (`workspace.ensure`), правка закоммичена в ветку
задачи, PLAN.md `ready` и SPEC.md — в ссылке документов автокоммитом шага.
Переход — `fsm.cmd_advance`; наблюдаются новые записи журнала задачи, её
состояние, вывод и вызовы подмены гейта по исходам. Имена функций — от
зерна; зерно печатается и входит в текст провала.

Провалидировано временным стабом гейта формы, подключённым в цепочку
`in_dev` за гейтом неослабления по тексту: все сценарии зелёные; стаб
удалён, не закоммичен.
"""
import contextlib
import io
import os
import random
from unittest import mock

import pytest

# `fsm` — первым: прямой первый импорт `checkpoint` упирается в цикл
# импорта пакета (`fixation` — `workspace` — `lease` — `artifact_branch`).
from orchestrator import fsm, fsm_advance  # noqa: I001
from orchestrator import (checkpoint, config, github_adapter, idgen, store,
                          workspace)
from orchestrator.advance_gates.test_integrity import (
    TEST_INTEGRITY_REFUSAL_ACTION)

pytestmark = pytest.mark.size("medium")

FORM_ACTION = "переход отклонён: форма тестов"
FORM_GIT_ACTION = "переход отклонён: форма тестов — git не ответил"
MUTATION_ACTION = "переход отклонён: гейт заявки мутации"
OUTCOME_STUB_ACTION = "подмена гейта по исходам"
CLAIM = "Ловит мутацию: фикстура сценария — исход теста другой."
ALPHABET = "abcdefghijklmnopqrstuvwxyz"

PLAN_TEXT = """---
task: {task}
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: фикстура гейта формы

## Подход
Фикстура сценария.

## Шаги
1. Правка.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |

## Влияние на систему
Нет.
"""

SPEC_TEXT = """---
task: {task}
type: spec
author_role: analyst
status: ready
schema_version: 1
---

# SPEC: фикстура гейта формы

## Контекст

## Требования

## Критерии приёмки

## Не входит
"""


def function(name: str, body: str, claim: bool = True) -> str:
    doc = f'    """{CLAIM}"""\n' if claim else ""
    return f"\n\ndef {name}():\n{doc}    {body}\n"


class Stand:
    """Песочница `real_git` с файлами A и B в `main` и подменами сценария."""

    def __init__(self, sandbox):
        self.sb = sandbox
        self.seed = random.randrange(1 << 30)
        print(f"зерно: {self.seed}")
        self.rng = random.Random(self.seed)
        self.used: set = set()
        self.conn = store.db()
        self.outcome_calls: list = []
        self.file_a = f"tests/test_zf{self.word()}.py"
        self.file_b = f"tests/test_zg{self.word()}.py"
        self.clean_name = f"test_{self.word()}"
        self.slow_name = f"test_{self.word()}"
        self.text_a = ('"""Тесты фикстуры."""\nimport time\n'
                       + function(self.clean_name, "assert 1")
                       + function(self.slow_name, "time.sleep(1)"))
        self.text_b = ('"""Тесты фикстуры."""\n'
                       + function(f"test_{self.word()}", "assert 1"))

    def word(self) -> str:
        while True:
            value = "".join(self.rng.choice(ALPHABET) for _ in range(7))
            if value not in self.used:
                self.used.add(value)
                return value

    def explain(self, text: str) -> str:
        return f"зерно: {self.seed}; {text}"

    def seed_main(self) -> None:
        for rel, text in ((self.file_a, self.text_a), (self.file_b, self.text_b)):
            path = self.sb.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.sb.git("add", "-A")
        self.sb.git("commit", "-q", "-m", "тесты фикстуры")
        self.sb.add_synced_origin()

    def outcome_stub(self, conn, task_id, t, branch):
        self.outcome_calls.append(task_id)
        store.journal(conn, task_id, "fsm", OUTCOME_STUB_ACTION, task_id)
        return True

    def new_task(self, code: dict) -> str:
        """Задача артели в `in_dev`: правка `code` ({путь: текст или `None`
        — удалить}) закоммичена в ветку, PLAN и SPEC — в ссылке документов."""
        task_id = idgen.new_task_id()
        branch = f"task/{task_id.lower()}-form"
        store.insert_task(self.conn, task_id, f"Фикстура {self.word()}",
                          "in_dev", branch, config.DEFAULT_TARGET,
                          config.DEFAULT_BUDGET_USD)
        store.update_task(self.conn, task_id, zones="tests/")
        wt, error = workspace.ensure(task_id, branch)
        if error is not None:
            raise RuntimeError(self.explain(f"рабочая копия не заведена: {error}"))
        for rel, text in code.items():
            path = wt / rel
            if text is None:
                path.unlink()
            else:
                path.write_text(text, encoding="utf-8")
        self.sb.git("-C", str(wt), "add", "-A")
        self.sb.git("-C", str(wt), "commit", "-q", "-m", f"{task_id}: код задачи")
        docs = config.PROJECTS / config.DEFAULT_TARGET / "tasks" / task_id
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "PLAN.md").write_text(PLAN_TEXT.format(task=task_id),
                                      encoding="utf-8")
        (docs / "SPEC.md").write_text(SPEC_TEXT.format(task=task_id),
                                      encoding="utf-8")
        checkpoint.commit_step_artifacts(self.conn, task_id, "developer")
        return task_id

    def advance(self, task_id: str) -> tuple:
        """(новые записи журнала задачи, вывод `advance`)."""
        rows = store.task_steps(self.conn, task_id)
        before = rows[-1]["id"] if rows else 0
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                fsm.cmd_advance(task_id)
            except SystemExit as exc:
                if exc.code not in (None, 0):
                    buf.write(f"\n{exc.code}")
        new_rows = [dict(r) for r in store.task_steps(self.conn, task_id)
                    if r["id"] > before]
        return new_rows, buf.getvalue()

    @staticmethod
    def text_of(rows: list, out: str) -> str:
        return "\n".join(f"{r['action']} | {r['detail'] or ''}"
                         for r in rows) + "\n--- вывод:\n" + out


@pytest.fixture
def stand(real_git):
    with mock.patch.dict(os.environ, {config.ARTEL_ROLE_ENV: ""}), \
         mock.patch.object(github_adapter, "ensure_draft_mr",
                           lambda conn, task_id, t: None):
        result = Stand(real_git)
        result.seed_main()
        with mock.patch.object(fsm_advance, "_outcome_integrity_gate_refuses",
                               result.outcome_stub):
            yield result


def form_rows(rows: list) -> list:
    return [r for r in rows if r["action"] in (FORM_ACTION, FORM_GIT_ACTION)]


def test_ac8_form_gate_in_in_dev_chain(stand):
    """Гейт формы стоит в цепочке `in_dev` за гейтами заявки мутации и неослабления по тексту и перед гейтом по исходам; проверяет только добавленные функции.

    Сценарии, каждый — своя задача от того же `main`:
    (1) в файл A добавлена функция с `time.sleep(1)` и заявкой — отказ
    «форма тестов», деталь называет добавленную функцию, задача в `in_dev`,
    подмена гейта по исходам не вызвана;
    (2) в файл A добавлена чистая функция с заявкой (неизменённая функция с
    паузой остаётся) — подмена гейта по исходам вызвана, отказа гейта формы
    среди новых записей нет;
    (3) в файл A добавлена функция с `time.sleep(1)` без заявки — отказ
    гейта заявки мутации, отказа гейта формы нет;
    (4) файл B удалён, в файл A добавлена функция с `time.sleep(1)` и
    заявкой — отказ гейта неослабления по тексту, отказа гейта формы нет.

    Ловит мутацию: гейт формы не подключён к переходу (сценарий 1 доходит до
    гейта по исходам); подключён до гейта заявки мутации или неослабления
    по тексту и перебивает их отказ (сценарии 3, 4); поставлен после гейта
    по исходам (сценарий 1: подмена вызвана); гейт формы проверяет весь
    файл, а не добавленные функции (сценарий 2 останавливается на гейте
    формы, подмена не вызвана).
    """
    s = stand
    slow_added = f"test_{s.word()}"
    task = s.new_task({s.file_a: s.text_a + function(slow_added, "time.sleep(1)")})
    rows, out = s.advance(task)
    text = s.explain("сценарий 1: " + s.text_of(rows, out))
    refusals = [r for r in rows if r["action"] == FORM_ACTION]
    assert refusals and slow_added in (refusals[0]["detail"] or ""), text
    assert store.get_task(s.conn, task)["state"] == "in_dev", text
    assert task not in s.outcome_calls, text

    task = s.new_task({s.file_a: s.text_a + function(f"test_{s.word()}",
                                                     "assert 2")})
    rows, out = s.advance(task)
    text = s.explain("сценарий 2: " + s.text_of(rows, out))
    assert task in s.outcome_calls, text
    assert form_rows(rows) == [], text

    task = s.new_task({s.file_a: s.text_a + function(
        f"test_{s.word()}", "time.sleep(1)", claim=False)})
    rows, out = s.advance(task)
    text = s.explain("сценарий 3: " + s.text_of(rows, out))
    assert [r for r in rows if r["action"] == MUTATION_ACTION], text
    assert form_rows(rows) == [], text
    assert task not in s.outcome_calls, text

    task = s.new_task({s.file_b: None, s.file_a: s.text_a + function(
        f"test_{s.word()}", "time.sleep(1)")})
    rows, out = s.advance(task)
    text = s.explain("сценарий 4: " + s.text_of(rows, out))
    assert [r for r in rows if r["action"] == TEST_INTEGRITY_REFUSAL_ACTION], text
    assert form_rows(rows) == [], text
    assert task not in s.outcome_calls, text
