"""Потолок задачи сравнивается с тратами в целых центах.

Группа: долгоживущий
Красен до реализации: `budget_block` и `enforce_budget` сравнивают траты с потолком в дробных долларах — три шага $19,99 + $0,15 + $4,86 дают 24.999999999999996 < 25, и первый случай каждой функции падает провалом assert.

`budget_block` — малый тест без песочницы, строка задачи — словарь.
`enforce_budget` — песочница `light_transition` ради базы: решение
неотделимо от записи в неё (смена состояния, `escalated_from`, журнал).
Входы — литералы: все случаи — граница центов, на которой неверно
сравнение в дробных долларах; первым идёт случай, неверный на базе.
"""

from orchestrator import budget, config, store


def _row(task_id, spent, estimate, ceiling):
    return {"id": task_id, "budget_usd": ceiling, "spent_usd": spent,
            "spent_estimate_usd": estimate}


def test_ac1_budget_block_compares_rounded_cents():
    """Траты ровно в потолок дают отказ запуска, на долю цента меньше — нет.

    Случаи по порядку (траты; оценка; потолок; ожидание): три шага
    19,99 + 0,15 + 4,86, накопленные слева направо от 0.0, при потолке 25
    — отказ с текстом «бюджет исчерпан: $25.00 из $25.00»; 24,996 —
    отказ; 24,99 и 24,994 — нет отказа; 20,14 трат + 4,86 оценки — отказ;
    потолок 0 при тратах 30 — потолка нет.

    Ловит мутацию: сравнение в дробных долларах без округления или «>»
    вместо «≥» — случай 1 не даёт отказа; округление трат вниз (`int`
    центов) — случай 2 без отказа; округление вверх — случай 4 даёт
    отказ; оценка `spent_estimate_usd` не входит в траты — случай 5 без
    отказа; потолок 0 считается потолком — случай 6 даёт отказ.
    """
    spent = 0.0
    for step in (19.99, 0.15, 4.86):
        spent += step

    refusal = budget.budget_block(_row("T-AC1-1", spent, 0.0, 25.0))
    assert refusal is not None, (
        f"траты {spent!r} ровно в потолок $25 не дали отказа")
    assert "бюджет исчерпан: $25.00 из $25.00" in refusal, refusal

    cases = [
        ("T-AC1-2", 24.996, 0.0, 25.0, True),
        ("T-AC1-3", 24.99, 0.0, 25.0, False),
        ("T-AC1-4", 24.994, 0.0, 25.0, False),
        ("T-AC1-5", 20.14, 4.86, 25.0, True),
        ("T-AC1-6", 30.0, 0.0, 0.0, False),
    ]
    for task_id, spent, estimate, ceiling, refused in cases:
        got = budget.budget_block(_row(task_id, spent, estimate, ceiling))
        assert (got is not None) == refused, (
            f"{task_id}: траты {spent} + оценка {estimate} при потолке "
            f"{ceiling} — ожидался {'отказ' if refused else 'None'}, "
            f"получено {got!r}")


def test_ac2_enforce_budget_escalates_and_warns_in_cents(light_transition):
    """Эскалация ровно на потолке и предупреждение ровно на 70 % — в центах.

    Каждый случай — своя задача, заведённая `store.insert_task` в
    `in_dev`, траты — `store.charge`. Случай 1: потолок $25, траты
    $19,99, $0,15, $4,86 — эскалация из `in_dev`. Случай 2: одна трата
    $24,994 — задача остаётся в `in_dev`. Случаи 3–6 (потолок; трата;
    предупреждение): 8,30; 5,81; да — 8,30; 5,80; нет — 2,90; 2,03; да —
    7,33; 5,13; нет; во всех `enforce_budget` возвращает ложь, задача в
    `in_dev`, записей «бюджет: предупреждение» ровно одна либо ни одной.

    Ловит мутацию: исчерпание в дробных долларах без округления —
    случай 1 возвращает ложь и задача остаётся в `in_dev`; округление трат
    вверх до цента или сравнение с потолком минус цент — случай 2
    эскалирует; порог в дробных долларах или «>» вместо «≥» у порога —
    случай 3 без записи предупреждения; перевод в центы через `int` —
    случай 5 без записи; порог, округлённый до цента, — случай 6 пишет
    предупреждение.
    """
    conn = store.db()

    def seed(task_id, ceiling, charges):
        store.insert_task(conn, task_id, "Потолок в центах", "in_dev",
                          f"task/{task_id.lower()}", config.DEFAULT_TARGET, ceiling)
        for usd in charges:
            store.charge(conn, task_id, usd)

    def warnings(task_id):
        return [r for r in store.task_steps(conn, task_id)
                if r["action"] == budget.BUDGET_WARNING_ACTION]

    seed("T-AC2-1", 25.0, (19.99, 0.15, 4.86))
    assert budget.enforce_budget(conn, "T-AC2-1", "in_dev") is True, (
        "траты ровно в потолок $25 не эскалировали задачу")
    row = store.get_task(conn, "T-AC2-1")
    assert row["state"] == "escalated", row["state"]
    assert row["escalated_from"] == "in_dev", row["escalated_from"]

    seed("T-AC2-2", 25.0, (24.994,))
    assert budget.enforce_budget(conn, "T-AC2-2", "in_dev") is False, (
        "траты $24,994 из $25 эскалировали задачу")
    assert store.get_task(conn, "T-AC2-2")["state"] == "in_dev"

    cases = [
        ("T-AC2-3", 8.30, 5.81, True),
        ("T-AC2-4", 8.30, 5.80, False),
        ("T-AC2-5", 2.90, 2.03, True),
        ("T-AC2-6", 7.33, 5.13, False),
    ]
    for task_id, ceiling, spent, warned in cases:
        seed(task_id, ceiling, (spent,))
        got = budget.enforce_budget(conn, task_id, "in_dev")
        assert got is False, (
            f"{task_id}: траты {spent} из {ceiling} эскалировали задачу")
        assert store.get_task(conn, task_id)["state"] == "in_dev", task_id
        assert len(warnings(task_id)) == (1 if warned else 0), (
            f"{task_id}: траты {spent} из {ceiling} — предупреждение "
            f"{'ожидалось' if warned else 'не ожидалось'}, записей "
            f"{len(warnings(task_id))}")
