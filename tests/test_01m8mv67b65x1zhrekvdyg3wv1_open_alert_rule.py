"""Правило «у проекта есть открытое оповещение о росте карты» — `map_growth.has_open_alert`.

Группа: долгоживущий
Красен до реализации: в модуле `orchestrator.doctor.map_growth` нет функции `has_open_alert` — каждый тест падает на атрибуте модуля.

Чистая функция без песочницы: на вход — список открытых оповещений и имя
проекта. Строки списка подаются в двух формах — словарями и строками
`sqlite3.Row` (так их отдаёт подключение, `store.open_alerts`): доступ к
полю, работающий только со словарём, ловится здесь же. Имена проектов,
посторонних источников и тексты оповещений — из `random`; зерно
печатается и входит в текст каждого провала.
"""
import random
import sqlite3

import pytest

from orchestrator.doctor import map_growth

pytestmark = pytest.mark.size("small")

SOURCE = "map.growth"
ALPHABET = "abcdefghijklmnopqrstuvwxyz"
COLUMNS = ("id", "target", "kind", "source", "message", "ts", "ack_ts")


def random_word(rng: random.Random, prefix: str) -> str:
    return prefix + "".join(rng.choice(ALPHABET) for _ in range(rng.randint(3, 8)))


def as_rows(dicts: list[dict]) -> list:
    """Те же оповещения строками `sqlite3.Row` таблицы с колонками `COLUMNS`."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE alerts (id INTEGER PRIMARY KEY, target TEXT,"
                 " kind TEXT, source TEXT, message TEXT, ts TEXT, ack_ts TEXT)")
    for number, entry in enumerate(dicts, start=1):
        conn.execute(
            "INSERT INTO alerts (id, target, kind, source, message, ts, ack_ts)"
            " VALUES (?,?,?,?,?,?,NULL)",
            (number, entry["target"], entry.get("kind", "trigger"),
             entry["source"], entry.get("message", ""),
             f"2026-01-01 00:00:{number:02d}Z"))
    rows = conn.execute("SELECT * FROM alerts ORDER BY id DESC").fetchall()
    conn.close()
    return rows


def build_alerts(case: str, rng: random.Random, target: str) -> list[dict]:
    """Список открытых оповещений состояния `case` для проекта `target`."""
    other_target = random_word(rng, "z") + target
    other_source = random_word(rng, "src.")
    message = random_word(rng, "рост карты: ")
    if case == "same_target_same_source":
        spec = [(target, SOURCE)]
    elif case == "other_target_same_source":
        spec = [(other_target, SOURCE)]
    elif case == "same_target_other_source":
        spec = [(target, other_source)]
    elif case == "empty":
        spec = []
    elif case == "others_around_same":
        spec = [(other_target, SOURCE), (target, other_source),
                (target, SOURCE), (other_target, other_source)]
    elif case == "only_strangers":
        spec = [(other_target, SOURCE), (target, other_source),
                (other_target, other_source)]
    else:
        raise ValueError(case)
    result = []
    for entry_target, entry_source in spec:
        entry = {"target": entry_target, "source": entry_source}
        if rng.random() < 0.7:
            entry["message"] = message if rng.random() < 0.5 else random_word(rng, "")
        if rng.random() < 0.5:
            entry["kind"] = "trigger"
        result.append(entry)
    rng.shuffle(result)
    return result


@pytest.mark.parametrize("form", ["dict", "row"])
@pytest.mark.parametrize("case, expected", [
    ("same_target_same_source", True),
    ("others_around_same", True),
    ("other_target_same_source", False),
    ("same_target_other_source", False),
    ("only_strangers", False),
    ("empty", False),
])
def test_ac1_open_alert_rule_keys_on_target_and_source(form, case, expected):
    """Ответ правила по проекту и источнику на нескольких случайных входах.

    Для каждого состояния списка (своё оповещение `map.growth`; только
    чужой проект того же источника; только чужой источник того же
    проекта; пусто; смесь) строятся несколько случайных списков — имена
    проектов, посторонние источники и тексты `message` случайны, порядок
    строк перемешан, — и подаются словарями либо строками `sqlite3.Row`.
    Ответ `has_open_alert(список, проект)` обязан равняться ожидаемому
    булеву значению состояния.

    Ловит мутацию: ключ без проекта — «только чужой проект» даёт `True`;
    ключ без источника — «только чужой источник» даёт `True`; сравнение
    по тексту `message` вместо ключа — ответ зависит от случайного текста
    и расходится с ожидаемым; доступ к полю через `row.get(...)` — на
    строках `sqlite3.Row` падает `AttributeError`.
    """
    seed = random.randrange(2**32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    for _ in range(5):
        target = random_word(rng, "p")
        dicts = build_alerts(case, rng, target)
        items = dicts if form == "dict" else as_rows(dicts)
        answer = map_growth.has_open_alert(items, target)
        assert answer is expected, (
            f"зерно: {seed}; проект {target!r}, оповещения {dicts!r}: "
            f"ответ {answer!r}, ожидался {expected!r}")


@pytest.mark.parametrize("form", ["dict", "row"])
def test_ac1_answer_does_not_depend_on_message(form):
    """Один и тот же ключ при разных текстах даёт один и тот же ответ.

    Оповещение того же проекта и источника `map.growth` подаётся с
    несколькими случайными текстами, с пустым текстом и с текстом, равным
    имени проекта; оповещение только чужого проекта — с теми же текстами.
    Ответ для своего — всегда `True`, для чужого — всегда `False`.

    Ловит мутацию: правило ищет оповещение по тексту (например, по
    подстроке «рост карты» или по равенству тексту прошлого срабатывания)
    — при пустом или случайном тексте своё оповещение не находится, либо
    чужое с «подходящим» текстом считается своим.
    """
    seed = random.randrange(2**32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    target = random_word(rng, "p")
    other = random_word(rng, "q")
    messages = ["", target, "рост карты кодовой базы: сильнее всего вырос каталог x"]
    messages += [random_word(rng, "") for _ in range(4)]
    for message in messages:
        own = [{"target": target, "source": SOURCE, "message": message}]
        foreign = [{"target": other, "source": SOURCE, "message": message}]
        own_items = own if form == "dict" else as_rows(own)
        foreign_items = foreign if form == "dict" else as_rows(foreign)
        assert map_growth.has_open_alert(own_items, target) is True, (
            f"зерно: {seed}; текст {message!r}: своё оповещение не найдено")
        assert map_growth.has_open_alert(foreign_items, target) is False, (
            f"зерно: {seed}; текст {message!r}: чужое оповещение принято за своё")
