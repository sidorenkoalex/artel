"""Правило пропуска пробной отправки `doctor`: причина `skip` у записи под белым списком отправок, `None` у записи с `merge_gate: operator`.

Группа: долгоживущий
Красен до реализации: функции `project_checks.artifacts_push_skip_reason` ещё нет — обращение к атрибуту модуля падает `AttributeError`.

Малый тест поверхности решения без песочницы: словарь записи проекта
строится в памяти, ни `targets.yaml`, ни git, ни БД пульта не читаются.
Имена проектов, адреса, слоты и посторонние поля записи порождаются
модулем `random` при каждом запуске; зерно печатается и входит в текст
провала.
"""
import random

import pytest

from orchestrator import targets
from orchestrator.doctor import project_checks

pytestmark = pytest.mark.size("small")

SKIP_TEXT = ("не проверено: пробная отправка с --dry-run не проходит белый "
             "список отправок проекта; право отправки показывает первая "
             "отправка документов задачи")
LETTERS = "abcdefghijkmnopqrstuvwxyz"
MISSING = object()
ROUNDS = 20


def word(rng: random.Random, prefix: str, size: int = 7) -> str:
    return prefix + "".join(rng.choice(LETTERS) for _ in range(size))


def random_entry(rng: random.Random, gate) -> dict:
    """Запись проекта со случайными полями; `gate` — `MISSING` — без ключа `merge_gate`."""
    name = word(rng, "p")
    entry = {"forge": rng.choice(["github", "gitlab"]),
             "url": f"https://localhost/{word(rng, 'team-', 4)}/{name}",
             "base": word(rng, "base-", 5),
             "token_slot": f"{name}-token",
             "no_paths": [word(rng, "dir-", 4) + "/"] if rng.random() < 0.5 else [],
             "project_skills": []}
    if gate is not MISSING:
        entry["merge_gate"] = gate
    keys = list(entry)
    rng.shuffle(keys)
    return {k: entry[k] for k in keys}


@pytest.fixture
def seed():
    value = random.randrange(1 << 30)
    print(f"зерно: {value}")
    return value


@pytest.mark.parametrize("gate,expected", [
    ("target-human", SKIP_TEXT),
    (MISSING, SKIP_TEXT),
    ("operator", None),
], ids=["target-human", "без ключа merge_gate", "operator"])
def test_ac1_artifacts_push_skip_reason(seed, gate, expected):
    """Причина пропуска пробной отправки следует белому списку отправок записи.

    Сценарий: на каждой из `ROUNDS` случайных записей проекта функция
    `artifacts_push_skip_reason` получает запись с `merge_gate:
    target-human`, запись без ключа `merge_gate` и запись с `merge_gate:
    operator`. У первых двух белый список отправок действует
    (`targets.push_whitelisted` истинно) — функция возвращает ровно текст
    требования 2, и он равен значению строковой константы модуля
    `project_checks`; у записи `operator` — `None`. Решение функции всегда
    совпадает с `targets.push_whitelisted` на той же записи.

    Ловит мутацию: условие перевёрнуто (`target-human` даёт `None`,
    `operator` — текст); причина возвращается любой записи (у `operator`
    не `None`); причина не возвращается никакой (у `target-human` —
    `None`); текст причины расходится с требованием 2 или не вынесен в
    константу модуля; решение строки берётся из
    `merged_by_project_people(entry)` или из сравнения
    `entry["merge_gate"] == "target-human"`, а не из `push_whitelisted`
    (запись без ключа `merge_gate` получит `None` вместо текста, а
    `entry["merge_gate"]` на ней упадёт `KeyError`).
    """
    rng = random.Random(seed)
    for _ in range(ROUNDS):
        entry = random_entry(rng, gate)
        note = f"зерно: {seed}; запись {entry}"
        got = project_checks.artifacts_push_skip_reason(entry)
        assert got == expected, f"{note}; получено {got!r}"
        assert (got is not None) == targets.push_whitelisted(entry), f"{note}; получено {got!r}"
    constants = [value for key, value in vars(project_checks).items()
                 if not key.startswith("_") and isinstance(value, str)]
    assert SKIP_TEXT in constants, f"зерно: {seed}; текста требования 2 нет среди констант модуля"
