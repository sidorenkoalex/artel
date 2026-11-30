"""Отказ гейта формы тестов проходит через каркас `_run_gates`: запись
журнала с действием класса «чинит роль», деталь в журнале, подсказка
строкой «дальше:».

Группа: разовый
Красен до реализации: модуля orchestrator.advance_gates.test_form с функцией form_gate ещё нет — импорт в теле теста падает ImportError.

Разовый по ANSWER-1 п.2: каркас `_run_gates` — закрытое имя, долгоживущему
файлу guard его не разрешает; состав отказа держит долгоживущий файл
`tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py`. Git не запускается —
`gitcmd` подменён; БД — временная песочницы `tmp_root`.

Провалидировано временным стабом `form_gate` и записями перечня классов:
тест зелёный; стаб удалён, не закоммичен.
"""
import contextlib
import io
import random
from unittest import mock

import pytest

from orchestrator import config, fsm_advance, gitcmd, idgen, store
from orchestrator.advance_gates import refusal_classes

pytestmark = pytest.mark.size("small")

FORM_ACTION = "переход отклонён: форма тестов"
BASE_REV = "zbase0000rev"
ALPHABET = "abcdefghijklmnopqrstuvwxyz"


def test_ac4_refusal_goes_through_run_gates(tmp_root):
    """Добавленный файл `tests/` с паузой — `_run_gates` со списком из гейта формы останавливает переход, пишет одну запись журнала «форма тестов» класса «чинит роль» с находкой `form_findings` в детали и печатает подсказку строкой «дальше:».

    Ловит мутацию: гейт формы возвращает не `GateRefusal`, а печатает и
    журналирует сам (каркас не видит отказа, переход идёт дальше); действие
    отказа вне перечня `refusal_classes` — `auto` останавливается на
    Операторе; деталь находки уходит в `hint`, журнал её теряет.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    word = "".join(rng.choice(ALPHABET) for _ in range(7))
    from orchestrator.advance_gates import test_form
    store.create_schema(store.db())
    conn = store.db()
    task_id = idgen.new_task_id()
    store.insert_task(conn, task_id, "Задача гейта формы", "in_dev",
                      f"task/{task_id.lower()}-form", config.DEFAULT_TARGET, 25.0)
    t = store.get_task(conn, task_id)
    path = f"tests/test_{word}.py"
    head = (f"import time\n\n\ndef test_{word}():\n"
            f"    time.sleep({rng.randint(1, 9)})\n")

    def show(rev, rel, *, repo=None):
        if rev != BASE_REV and rel == path:
            return head, ""
        return None, "git не ответил"

    out = io.StringIO()
    with mock.patch.object(gitcmd, "diff_base", return_value=BASE_REV), \
         mock.patch.object(gitcmd, "diff_name_status",
                           return_value=[("A", path, None)]), \
         mock.patch.object(gitcmd, "show", show), \
         contextlib.redirect_stdout(out):
        refused = fsm_advance._run_gates(
            conn, task_id, [lambda: test_form.form_gate(conn, task_id, t)])
    note = f"зерно: {seed}; вывод: {out.getvalue()}"
    assert refused is True, note
    rows = [r for r in store.task_steps(conn, task_id)
            if r["action"] == FORM_ACTION]
    assert len(rows) == 1, note
    assert refusal_classes.refusal_class(rows[0]["action"]) == \
        refusal_classes.ROLE_FIXES, note
    findings = test_form.form_findings([(path, None, head)])
    assert findings, note
    for finding in findings:
        assert finding in rows[0]["detail"], f"{note}; деталь: {rows[0]['detail']}"
    assert "дальше:" in out.getvalue() and \
        f"artel.py advance {task_id}" in out.getvalue(), note
