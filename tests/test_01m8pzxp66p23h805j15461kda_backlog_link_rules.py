"""Правила связи строки бэклога с задачей: проверка ключа и применение записи с ожидаемым началом ячейки.

Группа: долгоживущий
Красен до реализации: функций `notes.backlog_link_check`, `notes.apply_expected_state` и `notes.closing_backlog_state` ещё нет — обращение к атрибуту модуля в теле теста падает `AttributeError`.

Малые тесты на чистых функциях модуля `orchestrator.notes`: документ
бэклога — текст из трёх таблиц с разным числом колонок (копилка — пять,
бэклог — шесть, очередь Оператора — три), собранный в самом тесте; git,
БД пульта и процессов нет. Метки строк и идентификаторы задач — от зерна
`random`; зерно печатается и входит в текст провала.
"""
import random

import pytest

from orchestrator import notes

pytestmark = pytest.mark.size("small")

CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
TABLES = ("копилка", "бэклог", "очередь")
HEADERS = {
    "копилка": ["## Копилка", "", "| П | Дата | Наблюдение | Где | Состояние |",
                "|---|---|---|---|---|"],
    "бэклог": ["## Бэклог", "",
               "| П | Кандидат | Суть | Рамка | Зоны | Условие старта |",
               "|---|---|---|---|---|---|"],
    "очередь": ["## Очередь Оператора", "", "| П | Действие | Условие |",
                "|---|---|---|"],
}


def ulid(rng) -> str:
    return "01" + "".join(rng.choice(CROCKFORD) for _ in range(24))


def tag(rng) -> str:
    return f"{rng.randrange(16 ** 8):08x}"


def front_cells(table: str, name: str) -> list:
    """Ячейки строки таблицы `table` до последней; `name` — текст, по которому строку ищет ключ."""
    if table == "копилка":
        return ["2", "01.12", name, "orchestrator/x.py"]
    if table == "бэклог":
        return ["3", name, "суть  строки", "$10", "orchestrator/a.py"]
    return ["1", name]


def row(table: str, name: str, last: str) -> str:
    return "| " + " | ".join(front_cells(table, name) + [last]) + " |"


def document(rows: list, rng) -> str:
    """Документ из трёх таблиц: `rows` — (таблица, строка) в порядке файла.

    В каждую таблицу добавлена посторонняя строка с неровными пробелами
    вокруг черт — её байты обязаны пережить применение записи к соседней.
    """
    body = {table: list(lines) for table, lines in HEADERS.items()}
    for table, line in rows:
        body[table].append(line)
    for table in TABLES:
        body[table].append(f"|2|  посторонняя {tag(rng)}  |открыто:  без  правки |")
    lines = ["# Бэклог пульта", "", "Шапка: состояние — в начале последней ячейки.", ""]
    for table in TABLES:
        lines += [*body[table], ""]
    return "\n".join(lines)


@pytest.fixture
def rng():
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    generator = random.Random(seed)
    generator.seed_value = seed
    return generator


def why(rng, text: str) -> str:
    return f"зерно: {rng.seed_value}; {text}"


# --------------------------------------------------------------------- AC-1

@pytest.mark.parametrize("table", ["копилка", "бэклог", "очередь"])
@pytest.mark.parametrize("cell, word", [
    ("открыто", "открыто"),
    ("открыто: пояснение к строке", "открыто"),
    ("отложено: слияние соседней задачи", "отложено"),
    ("отложено", "отложено"),
    ("наблюдение", "наблюдение"),
    ("наблюдение повторилось дважды", "наблюдение"),
])
def test_ac1_key_in_one_row_with_open_state_is_valid(rng, table, cell, word):
    """Ключ в одной строке любой таблицы, ячейка начинается словом словаря — годен: слово без двоеточия и пустая причина.

    Сценарий: в документе по строке в каждой таблице с разными
    состояниями (в том числе «в задаче» и «закрыто»), ключ — метка
    второй ячейки ровно одной строки таблицы `table`, последняя ячейка
    которой — `cell`. `backlog_link_check` возвращает `(word, "")`.

    Ловит мутацию: поиск ключа только в первой таблице документа
    (копилке) — строка бэклога и очереди не находится; слово состояния
    берётся `split()[0]` вместе с двоеточием — для «отложено: …» вернётся
    «отложено:».
    """
    key = f"строка-{tag(rng)}"
    others = [(t, row(t, f"соседняя {tag(rng)}", last)) for t, last in (
        ("копилка", f"в задаче {ulid(rng)}"), ("бэклог", f"закрыто {ulid(rng)}"),
        ("очередь", "открыто"))]
    text = document(others + [(table, row(table, key, cell))], rng)

    result = notes.backlog_link_check(text, key)

    assert tuple(result) == (word, ""), why(rng, f"{table}: {cell!r} -> {result!r}")


@pytest.mark.parametrize("case, start", [
    ("ключа нет ни в одной строке", ""),
    ("две строки одной таблицы", ""),
    ("строки двух таблиц", ""),
    ("ключ только в последней ячейке", ""),
    ("ключ захватывает черту и начало последней ячейки", ""),
    ("ячейка «в задаче»", "в задаче"),
    ("ячейка «закрыто»", "закрыто"),
    ("ячейка с иным текстом", "сразу"),
    ("ячейка «открытое …»", "открытое"),
])
def test_ac1_refusals_name_reason_and_no_word(rng, case, start):
    """Негодный ключ — слово пустое, причина непуста; у ячейки не по словарю причина называет начало ячейки.

    Сценарий: документ из трёх таблиц, в котором ключ либо не встречается
    вовсе, либо встречается в двух строках (одной таблицы или двух),
    либо только в последней ячейке строки, либо захватывает черту перед
    последней ячейкой и её начало; либо найден ровно в одной строке,
    чья последняя ячейка начинается «в задаче <id>», «закрыто <id>»,
    словом «сразу» или словом «открытое». `backlog_link_check` отдаёт
    пустое слово и непустую причину; в четырёх последних случаях причина
    несёт начало ячейки.

    Ловит мутацию: принятие первой из двух найденных строк; строка, уже
    стоящая «в задаче», принята; сравнение по началу слова, а не целым
    словом («открытое» принято как «открыто»); ключ, пересекающийся с
    последней ячейкой, принят.
    """
    table = rng.choice(TABLES)
    mark = tag(rng)
    key = f"строка-{mark}"
    rows = [(t, row(t, f"соседняя {tag(rng)}", "открыто")) for t in TABLES]
    if case == "ключа нет ни в одной строке":
        pass
    elif case == "две строки одной таблицы":
        rows += [(table, row(table, f"{key} первая", "открыто")),
                 (table, row(table, f"{key} вторая", "отложено: потом"))]
    elif case == "строки двух таблиц":
        second = rng.choice([t for t in TABLES if t != table])
        rows += [(table, row(table, f"{key} первая", "открыто")),
                 (second, row(second, f"{key} вторая", "наблюдение"))]
    elif case == "ключ только в последней ячейке":
        rows.append((table, row(table, f"другое {tag(rng)}", f"отложено: ждёт {key}")))
    elif case == "ключ захватывает черту и начало последней ячейки":
        line = row(table, f"кандидат {mark}", "отложено: слияние соседней задачи")
        rows.append((table, line))
        key = f"{front_cells(table, f'кандидат {mark}')[-1]} | отложено"
        assert key in line
    else:
        cell = {"ячейка «в задаче»": f"в задаче {ulid(rng)}",
                "ячейка «закрыто»": f"закрыто {ulid(rng)}",
                "ячейка с иным текстом": "сразу после релиза",
                "ячейка «открытое …»": "открытое обсуждение"}[case]
        rows.append((table, row(table, key, cell)))
    rng.shuffle(rows)
    text = document(rows, rng)

    word, reason = notes.backlog_link_check(text, key)

    assert word == "", why(rng, f"{case}: слово {word!r}")
    assert reason.strip(), why(rng, f"{case}: причина пуста")
    if start:
        assert start in reason, why(rng, f"{case}: причина {reason!r} без {start!r}")


# --------------------------------------------------------------------- AC-2

@pytest.mark.parametrize("table", ["копилка", "бэклог", "очередь"])
@pytest.mark.parametrize("expected, rest", [
    ("открыто", ""),
    ("открыто", ": пояснение  к строке"),
    ("отложено", ": слияние соседней задачи"),
    ("наблюдение", " повторилось"),
    ("в задаче {tid}", ""),
    ("в задаче {tid}", " ждёт ревью"),
])
def test_ac2_expected_start_replaced_rest_bytes_kept(rng, table, expected, rest):
    """Ожидаемое начало последней ячейки заменено новым состоянием; хвост ячейки, прочие ячейки и строки — те же байты.

    Сценарий: строка с ключом в таблице `table` (у таблиц разное число
    колонок), последняя ячейка — ожидаемое начало и хвост `rest`; в
    документе посторонние строки, в том числе с неровными пробелами.
    `apply_expected_state` с новым состоянием («в задаче», «открыто» или
    «закрыто» с идентификатором) — применено, текст равен исходному, в
    котором в этой строке начало ячейки заменено новым состоянием.

    Ловит мутацию: замена последней ячейки целиком (хвост `rest` теряется);
    запись в ячейку с постоянным номером (у таблицы с другим числом
    колонок меняется не та ячейка); пересборка документа с нормализацией
    пробелов посторонних строк.
    """
    tid, other = ulid(rng), ulid(rng)
    expected = expected.format(tid=tid)
    new_state = rng.choice([f"в задаче {other}", "открыто", f"закрыто {other}"])
    key = f"строка-{tag(rng)}"
    prefix = "| " + " | ".join(front_cells(table, key)) + " | "
    line = prefix + expected + rest + " |"
    rows = [(t, row(t, f"соседняя {tag(rng)}", f"в задаче {tid}")) for t in TABLES
            if t != table] + [(table, line)]
    text = document(rows, rng)
    wanted = text.replace(line, prefix + new_state + rest + " |")

    result = notes.apply_expected_state(text, key, expected, new_state)

    assert result["applied"] is True, why(rng, f"{result!r}")
    assert result["text"] == wanted, why(rng, f"{table}: {expected!r}{rest!r} -> {new_state!r}")


@pytest.mark.parametrize("table", ["копилка", "бэклог", "очередь"])
def test_ac2_example_of_requirement_passes_both_steps(rng, table):
    """Пример требования 7: `отложено: …` -> `в задаче <id>: …` -> `открыто: …`.

    Сценарий: ячейка «отложено: слияние соседней задачи»; запись
    заведения (ожидаемо «отложено», новое «в задаче <id>») и затем запись
    `kill` (ожидаемо «в задаче <id>», новое «открыто») применяются
    последовательно; после каждого шага ячейка — новое состояние с прежним
    текстом условия.

    Ловит мутацию: текст условия после слова состояния теряется (ячейка
    заменяется целиком) на одном из шагов.
    """
    tid = ulid(rng)
    key = f"кандидат-{tag(rng)}"
    prefix = "| " + " | ".join(front_cells(table, key)) + " | "
    tail = ": слияние соседней задачи |"
    text = document([(table, prefix + "отложено" + tail)], rng)

    first = notes.apply_expected_state(text, key, "отложено", f"в задаче {tid}")
    assert first["applied"] is True, why(rng, f"{first!r}")
    assert first["text"] == text.replace(prefix + "отложено" + tail,
                                         prefix + f"в задаче {tid}" + tail), why(rng, "шаг 1")

    second = notes.apply_expected_state(first["text"], key, f"в задаче {tid}", "открыто")
    assert second["applied"] is True, why(rng, f"{second!r}")
    assert second["text"] == text.replace(prefix + "отложено" + tail,
                                          prefix + "открыто" + tail), why(rng, "шаг 2")


@pytest.mark.parametrize("case", [
    "ячейка «закрыто» другой задачи",
    "ячейка «в задаче» другой задачи",
    "идентификатор с продолжением",
    "ячейка исправлена на «открытое …»",
    "ключа нет ни в одной строке",
    "ключ в двух строках",
])
def test_ac2_mismatch_not_applied_text_unchanged(rng, case):
    """Начало ячейки не совпало целым словом или ключ не в одной строке — не применено, текст тот же, найденное начало названо.

    Сценарий: ожидаемое начало «в задаче <id>» при ячейке «закрыто
    <другой>», «в задаче <другой>» или «в задаче <id>Z…»; ожидаемое
    «открыто» при ячейке, исправленной руками на «открытое обсуждение»;
    ключа нет ни в одной строке либо он в двух. Результат — «не
    применено», текст побайтно прежний; при найденной строке поле
    `found` — непустое начало этой ячейки, отличное от ожидаемого, при
    отсутствии строки — пустое.

    Ловит мутацию: применение без сверки начала ячейки; сверка начала
    префиксом без границы слова («открытое» и «в задаче <id>Z» приняты);
    применение к первой из двух строк.
    """
    tid, other = ulid(rng), ulid(rng)
    table = rng.choice(TABLES)
    key = f"строка-{tag(rng)}"
    expected, new_state = f"в задаче {tid}", "открыто"
    rows = [(t, row(t, f"соседняя {tag(rng)}", "открыто")) for t in TABLES]
    cell = None
    if case == "ячейка «закрыто» другой задачи":
        cell = f"закрыто {other}"
    elif case == "ячейка «в задаче» другой задачи":
        cell = f"в задаче {other}"
    elif case == "идентификатор с продолжением":
        cell = f"в задаче {tid}Z: ждёт"
    elif case == "ячейка исправлена на «открытое …»":
        cell, expected, new_state = "открытое обсуждение", "открыто", f"в задаче {tid}"
    elif case == "ключ в двух строках":
        rows += [(table, row(table, f"{key} а", expected)),
                 (rng.choice(TABLES), row(table, f"{key} б", expected))]
    if cell is not None:
        rows.append((table, row(table, key, cell)))
    text = document(rows, rng)

    result = notes.apply_expected_state(text, key, expected, new_state)

    assert result["applied"] is False, why(rng, f"{case}: {result!r}")
    assert result["text"] == text, why(rng, f"{case}: текст изменён")
    if case == "ключа нет ни в одной строке":
        assert result["found"] == "", why(rng, f"{result!r}")
    if cell is not None:
        found = result["found"]
        assert found and cell.startswith(found) and found != expected, (
            why(rng, f"{case}: найдено {found!r} при ячейке {cell!r}"))


@pytest.mark.parametrize("final_state, template", [
    ("done", "закрыто {tid}"),
    ("killed", "открыто"),
])
def test_ac2_closing_state_by_outcome(rng, final_state, template):
    """Состояние строки по исходу задачи: `done` — `закрыто <полный id>`, `killed` — `открыто`.

    Ловит мутацию: перепутанные состояния исходов; сокращённый
    идентификатор в «закрыто».
    """
    tid = ulid(rng)

    state = notes.closing_backlog_state(tid, final_state)

    assert state == template.format(tid=tid), why(rng, f"{final_state}: {state!r}")
