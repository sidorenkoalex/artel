"""Правила строки `doctor` `backlog-task-rows`: разбор строк «в задаче» и вердикт расхождений.

Группа: долгоживущий
Красен до реализации: функций `notes.backlog_task_rows` и `misc_checks.backlog_task_rows_verdict` ещё нет — обращение к атрибуту модуля в теле теста падает `AttributeError`.

Поверхности решения критериев AC-1, AC-2, AC-4 — чистые функции от текста
документа, поэтому тесты малые: без песочницы, git и БД пульта. Документ
собирается здесь же из трёх таблиц `docs/backlog.md` (копилка, бэклог,
очередь Оператора); идентификаторы задач — от зерна `random`, зерно
печатается и входит в текст провала.
"""
import random
import re

import pytest

from orchestrator import notes
from orchestrator.doctor import misc_checks

pytestmark = pytest.mark.size("small")

CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
LATIN_DIGITS = ("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                "abcdefghijklmnopqrstuvwxyz")

TABLES = {
    "копилка": ("## Копилка",
                "| П | Дата | Наблюдение | Где | Состояние |",
                "|---|---|---|---|---|"),
    "бэклог": ("## Бэклог",
               "| П | Кандидат | Суть | Рамка | Зоны | Условие старта |",
               "|---|---|---|---|---|---|"),
    "очередь": ("## Очередь Оператора",
                "| П | Действие | Условие |",
                "|---|---|---|"),
}

LONG_NOTE = "длинное наблюдение " + "ж" * 90


def make_rng():
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    return seed, random.Random(seed)


def ulid(rng) -> str:
    return "01" + "".join(rng.choice(CROCKFORD) for _ in range(24))


def row(table: str, last: str, note: str = "наблюдение") -> str:
    """Строка таблицы `table` с последней ячейкой `last` и ячейкой описания `note`."""
    if table == "копилка":
        cells = ["2", "01.01", note, "orchestrator/x.py", last]
    elif table == "бэклог":
        cells = ["2", note, "суть", "$10", "orchestrator/a.py", last]
    else:
        cells = ["2", note, last]
    return "| " + " | ".join(cells) + " |"


def shown(line: str) -> str:
    """Строка для сообщения: ячейки через черту, без обрамляющих черт, до 80 знаков."""
    inner = line.strip()[1:-1]
    return " | ".join(cell.strip() for cell in inner.split("|"))[:80]


def document(rows: dict, headers: dict | None = None, tail: str = "") -> str:
    """Документ из трёх таблиц; `rows` — строки по ключу таблицы, `tail` — текст в конце."""
    parts = ["# Бэклог пульта", "",
             "Шапка документа: состояние «в задаче 01HEADTEXT» — пример.", ""]
    for key, (heading, header, separator) in TABLES.items():
        header = (headers or {}).get(key, header)
        parts += [heading, "", header, separator, *rows.get(key, []), ""]
    parts.append(tail)
    return "\n".join(parts)


def parsed(text: str) -> list:
    return [{key: item[key] for key in ("table", "row", "task_id")}
            for item in notes.backlog_task_rows(text)]


def task(state: str, divided: bool = False, parts=()) -> dict:
    return {"state": state, "divided": divided,
            "parts": [list(part) for part in parts]}


def verdict(text: str, tasks: dict, pending=()) -> dict:
    return misc_checks.backlog_task_rows_verdict(text, tasks, list(pending))


def by_id(result: dict, task_id: str) -> list:
    return [f for f in result["findings"] if f["task_id"] == task_id]


def set_state_command(task_id: str, text: str) -> str:
    return f'note --set-state "в задаче {task_id}" --text "{text}"'


def has_number(detail: str, number: int) -> bool:
    return re.search(rf"(?<!\d){number}(?!\d)", detail) is not None


# --------------------------------------------------------------------- AC-1

@pytest.mark.parametrize("table", ["копилка", "бэклог", "очередь"])
@pytest.mark.parametrize("last,task_id", [
    ("в задаче 01ABC", "01ABC"),
    ("в задаче 01ABC, ждёт", "01ABC"),
    ("в задаче 01ABC.", "01ABC"),
    ("в задаче 01ABC — ждёт мержа", "01ABC"),
    ("в задаче 01ABC-2", "01ABC"),
    ("в задаче 01ABCжд", "01ABC"),
    ("в задаче 01M8", "01M8"),
    ("в задаче T042", "T042"),
    ("в задаче x9Zq", "x9Zq"),
])
def test_ac1_task_row_found_with_identifier_boundary(table, last, task_id):
    """Строка «в задаче» в каждой из трёх таблиц найдена с таблицей, строкой и идентификатором.

    Сценарий: в таблице `table` среди строк с последней ячейкой «открыто»
    одна строка, последняя ячейка которой начинается `в задаче <id>`;
    идентификатор кончается на первом знаке не из латинских букв и цифр
    (запятая, точка, пробел, дефис, кириллица) и бывает не формы ULID
    (`01M8`, `T042`). Результат разбора — ровно эта строка: таблица, строка
    в форме сообщения и идентификатор без завершающего знака.

    Ловит мутацию: разбирается только таблица копилки; запятая или точка
    входят в идентификатор; строка признаётся по форме ULID, и `T042`/`01M8`
    пропадают; ячейка с постоянным номером вместо последней.
    """
    target = row(table, last)
    rows = {key: [row(key, "открыто")] for key in TABLES}
    rows[table] = [row(table, "открыто"), target, row(table, "открыто")]
    assert parsed(document(rows)) == [
        {"table": table, "row": shown(target), "task_id": task_id}]


@pytest.mark.parametrize("table", ["копилка", "бэклог", "очередь"])
@pytest.mark.parametrize("last,note", [
    ("открыто", "ждёт: в задаче 01ABC"),
    ("ждёт; в задаче 01ABC", "наблюдение"),
    ("в задаче —", "наблюдение"),
    ("в задаче", "наблюдение"),
    ("в задачу 01ABC", "наблюдение"),
    ("закрыто 01ABC", "в задаче 01ABC"),
])
def test_ac1_not_task_row(table, last, note):
    """Слова `в задаче` не в начале последней ячейки или без идентификатора строку «в задаче» не дают.

    Сценарий: в таблице `table` строка, где `в задаче <id>` стоит в ячейке
    описания, в середине последней ячейки, без идентификатора (`в задаче —`,
    `в задаче`) или где написано «в задачу». Строк «в задаче» нет; текст
    «в задаче 01HEADTEXT» шапки документа вне таблиц — тоже не строка.

    Ловит мутацию: поиск слов `в задаче` по всей строке, а не в начале
    последней ячейки; прочерк или пустая цепочка принимаются за
    идентификатор; префикс «в задач» без проверки окончания.
    """
    rows = {table: [row(table, last, note)]}
    assert parsed(document(rows)) == []


def test_ac1_header_and_separator_are_not_rows():
    """Шапка и разделитель таблицы строками не считаются.

    Сценарий: у каждой из трёх таблиц заголовок последней колонки — текст
    `в задаче 01HDR`, а под разделителем — одна настоящая строка «в задаче».
    Найдены ровно три настоящие строки, шапки среди них нет.

    Ловит мутацию: перебор строк таблицы начинается с шапки, а не со строки
    после разделителя.
    """
    headers = {key: header.rsplit("|", 2)[0] + "| в задаче 01HDR |"
               for key, (_, header, _) in TABLES.items()}
    rows = {key: [row(key, f"в задаче 01ROW{n}")]
            for n, key in enumerate(TABLES)}
    assert parsed(document(rows, headers)) == [
        {"table": key, "row": shown(rows[key][0]), "task_id": f"01ROW{n}"}
        for n, key in enumerate(TABLES)]


def test_ac1_long_row_key_past_80_chars():
    """Строка длиннее 80 знаков, у которой `в задаче <id>` стоит после 80-го знака, найдена.

    Сценарий: длинная ячейка описания отодвигает последнюю ячейку
    `в задаче <id>` за 80-й знак строки. Строка найдена, её идентификатор —
    полный, а строка для сообщения усечена до 80 знаков.

    Ловит мутацию: признак строки и идентификатор ищутся в усечённом до
    80 знаков тексте строки.
    """
    seed, rng = make_rng()
    task_id = ulid(rng)
    for table in TABLES:
        line = row(table, f"в задаче {task_id}", LONG_NOTE)
        assert line.index("в задаче") > 80, f"зерно: {seed}"
        found = parsed(document({table: [line]}))
        assert found == [{"table": table, "row": shown(line)[:80],
                          "task_id": task_id}], f"зерно: {seed}; {found}"
        assert len(found[0]["row"]) == 80, f"зерно: {seed}"


def test_ac1_random_rows_in_file_order():
    """Случайная смесь строк трёх таблиц: найдены ровно строки «в задаче», в порядке файла.

    Сценарий: в каждую таблицу кладётся от 3 до 8 строк; каждая — строка
    «в задаче» со случайным идентификатором из латинских букв и цифр и
    случайным завершающим знаком либо строка-обманка (слова в описании,
    иное состояние, «в задачу», прочерк вместо идентификатора). Результат
    разбора совпадает с ожидаемым перечнем по порядку.

    Ловит мутацию: строки собираются по таблицам не в порядке файла;
    завершающий знак входит в идентификатор; обманка принята за строку.
    """
    seed, rng = make_rng()
    rows, expected = {}, []
    for table in TABLES:
        rows[table] = []
        for _ in range(rng.randint(3, 8)):
            task_id = "".join(rng.choice(LATIN_DIGITS)
                              for _ in range(rng.randint(1, 30)))
            if rng.random() < 0.5:
                tail = rng.choice(["", ",", ".", " ждёт", " — мерж", ";",
                                   "-2", ")", "ё"])
                line = row(table, f"в задаче {task_id}{tail}")
                expected.append({"table": table, "row": shown(line),
                                 "task_id": task_id})
            else:
                line = rng.choice([
                    row(table, "открыто", f"в задаче {task_id}"),
                    row(table, f"закрыто {task_id}"),
                    row(table, f"в задачу {task_id}"),
                    row(table, "в задаче —"),
                    row(table, f"ждёт, в задаче {task_id}"),
                ])
            rows[table].append(line)
    assert parsed(document(rows)) == expected, f"зерно: {seed}"


# --------------------------------------------------------------------- AC-2

@pytest.mark.parametrize("kind", ["done", "killed", "divided", "absent"])
def test_ac2_discrepancy_kind_and_command(kind):
    """Вид расхождения и команда исправления по состоянию задачи строки.

    Сценарий: одна строка «в задаче X» в случайной таблице. Задача X в
    `done` — вид `done`, команда `note --set-state "в задаче X" --text
    "закрыто X"`; в `killed` без признака деления — вид `killed`, команда с
    `--text "открыто"`; в `killed` с признаком деления — вид `divided`, без
    команды, в тексте «задача поделена на» с идентификаторами и состояниями
    обеих частей; X нет среди задач — вид `absent`, без команды, в тексте
    «задачи нет в базе». Статус `warn`, неоднозначности нет.

    Ловит мутацию: поделённой задаче даётся команда `открыто`; отсутствующая
    задача молча пропущена; для `done` предлагается `открыто`; части
    поделённой задачи не названы.
    """
    seed, rng = make_rng()
    task_id, part1, part2 = ulid(rng), ulid(rng), ulid(rng)
    table = rng.choice(list(TABLES))
    line = row(table, f"в задаче {task_id}")
    tasks = {ulid(rng): task("in_dev")}
    if kind == "done":
        tasks[task_id] = task("done")
    elif kind == "killed":
        tasks[task_id] = task("killed")
    elif kind == "divided":
        tasks[task_id] = task("killed", True,
                              [[part1, "in_dev"], [part2, "merge_gate"]])
        tasks[part1] = task("in_dev")
        tasks[part2] = task("merge_gate")
    result = verdict(document({table: [line]}), tasks)
    msg = f"зерно: {seed}; {result}"
    assert result["status"] == "warn", msg
    assert len(result["findings"]) == 1, msg
    finding = result["findings"][0]
    assert finding["table"] == table, msg
    assert finding["row"] == shown(line), msg
    assert finding["task_id"] == task_id, msg
    assert finding["kind"] == kind, msg
    assert finding["ambiguous"] is False, msg
    detail = result["detail"]
    if kind == "done":
        assert set_state_command(task_id, f"закрыто {task_id}") in finding["command"], msg
        assert set_state_command(task_id, f"закрыто {task_id}") in detail, msg
    elif kind == "killed":
        assert set_state_command(task_id, "открыто") in finding["command"], msg
        assert set_state_command(task_id, "открыто") in detail, msg
    elif kind == "divided":
        assert finding["command"] is None, msg
        assert "задача поделена на" in detail, msg
        for part, state in ((part1, "in_dev"), (part2, "merge_gate")):
            assert part in detail and state in detail, msg
        assert "--set-state" not in detail, msg
    else:
        assert finding["command"] is None, msg
        assert "задачи нет в базе" in detail, msg
        assert "--set-state" not in detail, msg


@pytest.mark.parametrize("state", [
    "spec_writing", "in_dev", "merge_gate", "awaiting_human", "escalated"])
def test_ac2_live_states_are_not_discrepancies(state):
    """Строки «в задаче» с задачами в живых состояниях — статус `ok` с числом строк.

    Сценарий: от 2 до 9 строк «в задаче» по трём таблицам, задача каждой —
    в состоянии `state`. Расхождений нет, статус `ok`, текст называет число
    строк «в задаче».

    Ловит мутацию: расхождением считается любое состояние, кроме `in_dev`;
    статус `ok` без числа строк.
    """
    seed, rng = make_rng()
    count = rng.randint(2, 9)
    rows, tasks = {}, {}
    for _ in range(count):
        task_id = ulid(rng)
        tasks[task_id] = task(state)
        table = rng.choice(list(TABLES))
        rows.setdefault(table, []).append(row(table, f"в задаче {task_id}"))
    result = verdict(document(rows), tasks)
    msg = f"зерно: {seed}; {result}"
    assert result["status"] == "ok", msg
    assert result["findings"] == [], msg
    assert has_number(result["detail"], count), msg


@pytest.mark.parametrize("relation", ["строка короче задачи", "строка длиннее задачи"])
def test_ac2_identifier_compared_whole(relation):
    """Начало идентификатора существующей задачи за саму задачу не принимается.

    Сценарий: задача `done` с идентификатором T; строка «в задаче» несёт
    начало T (строка короче задачи) или T с лишними знаками (строка длиннее).
    Расхождение вида `absent`, без команды.

    Ловит мутацию: задача ищется по началу идентификатора (`startswith`) —
    строке достаётся команда `закрыто` чужой задачи.
    """
    seed, rng = make_rng()
    full = ulid(rng)
    if relation == "строка короче задачи":
        tasks, shown_id = {full: task("done")}, full[:rng.randint(4, 20)]
    else:
        tasks, shown_id = {full[:16]: task("done")}, full
    result = verdict(document({"бэклог": [row("бэклог", f"в задаче {shown_id}")]}),
                     tasks)
    msg = f"зерно: {seed}; {result}"
    assert result["status"] == "warn", msg
    assert [(f["task_id"], f["kind"], f["command"])
            for f in result["findings"]] == [(shown_id, "absent", None)], msg


def test_ac2_warn_detail_names_count_and_each_finding():
    """Текст `warn` называет число расхождений и по каждому таблицу, строку, идентификатор и вид.

    Сценарий: строки «в задаче» с задачами в `done`, `killed`, поделённой и
    отсутствующей разнесены по трём таблицам, ещё одна — с задачей в
    `in_dev`. Расхождений четыре; текст называет число 4, по каждому —
    таблицу, строку, идентификатор и признак вида (команду либо слова);
    строки с задачей в `in_dev` среди расхождений нет.

    Ловит мутацию: текст называет только число без самих строк; расхождение
    поделённой или отсутствующей задачи выпало из текста.
    """
    seed, rng = make_rng()
    done, killed, divided, absent, live = (ulid(rng) for _ in range(5))
    part1, part2 = ulid(rng), ulid(rng)
    tasks = {done: task("done"), killed: task("killed"), live: task("in_dev"),
             divided: task("killed", True, [[part1, "in_dev"], [part2, "done"]]),
             part1: task("in_dev"), part2: task("done")}
    rows = {"копилка": [row("копилка", f"в задаче {done}"),
                        row("копилка", f"в задаче {live}")],
            "бэклог": [row("бэклог", f"в задаче {killed}, ждёт"),
                       row("бэклог", f"в задаче {divided}")],
            "очередь": [row("очередь", f"в задаче {absent}.")]}
    result = verdict(document(rows), tasks)
    msg = f"зерно: {seed}; {result}"
    assert result["status"] == "warn", msg
    assert sorted(f["task_id"] for f in result["findings"]) == sorted(
        [done, killed, divided, absent]), msg
    detail = result["detail"]
    assert has_number(detail, 4), msg
    assert live not in detail, msg
    for finding in result["findings"]:
        assert finding["table"] in detail.lower(), msg
        assert finding["row"] in detail, msg
        assert finding["task_id"] in detail, msg
    assert set_state_command(done, f"закрыто {done}") in detail, msg
    assert set_state_command(killed, "открыто") in detail, msg
    assert "задача поделена на" in detail, msg
    assert "задачи нет в базе" in detail, msg


@pytest.mark.parametrize("case", [
    "две строки с одним идентификатором",
    "ключ в ячейке описания другой строки",
    "строка с более длинным идентификатором",
])
def test_ac2_ambiguous_key_has_no_set_state(case):
    """Неоднозначный ключ `в задаче X`: команды `note --set-state` нет, сказано о неоднозначности.

    Сценарий: задача X в `done`, и ключ `в задаче X` содержат две строки
    таблиц: (а) две строки «в задаче X»; (б) строка «в задаче X» и строка,
    где `в задаче X` стоит в ячейке описания, а последняя ячейка —
    `открыто`; (в) строка «в задаче X» и строка «в задаче XY» (задача XY в
    `in_dev`). У расхождения X `ambiguous` истинно, команды `--set-state`
    нет ни в поле, ни в тексте, текст говорит о неоднозначном ключе.

    Ловит мутацию: команда предлагается с неоднозначным ключом;
    неоднозначность считается только среди строк «в задаче», а не среди
    всех строк таблиц, как ищет `note --set-state`; ключ сравнивается с
    идентификатором целиком вместо подстроки строки.
    """
    seed, rng = make_rng()
    task_id = ulid(rng)
    tasks = {task_id: task("done")}
    first = row("копилка", f"в задаче {task_id}")
    if case == "две строки с одним идентификатором":
        other = row("бэклог", f"в задаче {task_id}")
    elif case == "ключ в ячейке описания другой строки":
        other = row("бэклог", "открыто", f"см. в задаче {task_id} рядом")
    else:
        longer = task_id + "ZZ"
        tasks[longer] = task("in_dev")
        other = row("очередь", f"в задаче {longer}")
    table = "очередь" if case == "строка с более длинным идентификатором" else "бэклог"
    result = verdict(document({"копилка": [first], table: [other]}), tasks)
    msg = f"зерно: {seed}; {result}"
    assert result["status"] == "warn", msg
    findings = by_id(result, task_id)
    assert findings, msg
    for finding in findings:
        assert finding["ambiguous"] is True, msg
        assert "--set-state" not in (finding["command"] or ""), msg
    assert f'--set-state "в задаче {task_id}"' not in result["detail"], msg
    assert "неоднознач" in result["detail"].lower(), msg


def test_ac2_foreign_table_and_text_outside_tables_do_not_make_ambiguous():
    """Строка таблицы вне трёх разделов и текст вне таблиц на неоднозначность не влияют.

    Сценарий: задача X в `done`, одна строка «в задаче X» в бэклоге; тот же
    текст `в задаче X` стоит в абзаце внутри раздела копилки до таблицы, в
    абзаце после всех таблиц и в строке таблицы раздела «## Архив». Ключ
    однозначен: `ambiguous` ложно, команда `note --set-state` названа.

    Ловит мутацию: неоднозначность считается по всем строкам файла с
    подстрокой, включая текст вне таблиц и чужие разделы.
    """
    seed, rng = make_rng()
    task_id = ulid(rng)
    tail = (f"Абзац после таблиц: в задаче {task_id}.\n\n## Архив\n\n"
            f"| П | Что | Условие |\n|---|---|---|\n"
            f"| 1 | старое | в задаче {task_id} |\n")
    text = document({"бэклог": [row("бэклог", f"в задаче {task_id}")]}, tail=tail)
    text = text.replace("## Копилка\n", f"## Копилка\n\nПояснение: в задаче {task_id}.\n", 1)
    result = verdict(text, {task_id: task("done")})
    msg = f"зерно: {seed}; {result}"
    assert len(result["findings"]) == 1, msg
    finding = result["findings"][0]
    assert finding["ambiguous"] is False, msg
    assert set_state_command(task_id, f"закрыто {task_id}") in finding["command"], msg


# --------------------------------------------------------------------- AC-4

@pytest.mark.parametrize("held_key", ["ключ строки", "фрагмент описания"])
def test_ac4_held_set_state_names_flush(held_key):
    """Удержанная запись состояния, ключ которой содержится в строке, — названа `note --flush`.

    Сценарий: две строки с задачами в `done` — X и Y. Удержана запись вида
    `set-state`, ключ которой (`в задаче X` либо уникальный фрагмент
    описания строки X) содержится только в строке X. У X команда —
    `note --flush`, без `--set-state`; у Y — `note --set-state "в задаче Y"`.

    Ловит мутацию: удержанные записи не учитываются; ключ удержанной записи
    сравнивается не с той строкой (флаш достаётся Y или всем строкам).
    """
    seed, rng = make_rng()
    x_id, y_id = ulid(rng), ulid(rng)
    token = "МЕТКА" + "".join(rng.choice(CROCKFORD) for _ in range(10))
    rows = {"копилка": [row("копилка", f"в задаче {x_id}", f"наблюдение {token}")],
            "бэклог": [row("бэклог", f"в задаче {y_id}")]}
    key = f"в задаче {x_id}" if held_key == "ключ строки" else token
    pending = [{"kind": "set-state", "key": key, "text": f"закрыто {x_id}"}]
    result = verdict(document(rows), {x_id: task("done"), y_id: task("done")},
                     pending)
    msg = f"зерно: {seed}; {result}"
    (x_finding,), (y_finding,) = by_id(result, x_id), by_id(result, y_id)
    assert "note --flush" in (x_finding["command"] or ""), msg
    assert "--set-state" not in x_finding["command"], msg
    assert set_state_command(y_id, f"закрыто {y_id}") in (y_finding["command"] or ""), msg
    assert "--flush" not in y_finding["command"], msg
    assert "note --flush" in result["detail"], msg


def test_ac4_held_record_and_ambiguous_key_both_named():
    """Удержанная запись и неоднозначный ключ сразу: названа `note --flush` и сказано о неоднозначности.

    Сценарий: две строки «в задаче X», задача X в `done`, удержана запись
    `set-state` с ключом `в задаче X`. У расхождений X команда —
    `note --flush`, `--set-state` не назван, `ambiguous` истинно, текст
    говорит о неоднозначном ключе и называет `note --flush`.

    Ловит мутацию: неоднозначность глушит `note --flush`; `note --flush`
    глушит слова о неоднозначности или сбрасывает `ambiguous`.
    """
    seed, rng = make_rng()
    task_id = ulid(rng)
    rows = {"копилка": [row("копилка", f"в задаче {task_id}")],
            "очередь": [row("очередь", f"в задаче {task_id}")]}
    pending = [{"kind": "set-state", "key": f"в задаче {task_id}",
                "text": f"закрыто {task_id}"}]
    result = verdict(document(rows), {task_id: task("done")}, pending)
    msg = f"зерно: {seed}; {result}"
    findings = by_id(result, task_id)
    assert findings, msg
    for finding in findings:
        assert "note --flush" in (finding["command"] or ""), msg
        assert "--set-state" not in finding["command"], msg
        assert finding["ambiguous"] is True, msg
    assert "note --flush" in result["detail"], msg
    assert "неоднознач" in result["detail"].lower(), msg
    assert f'--set-state "в задаче {task_id}"' not in result["detail"], msg


@pytest.mark.parametrize("kind", ["divided", "absent"])
def test_ac4_held_record_on_row_without_command_names_flush(kind):
    """Удержанная запись на строке поделённой или отсутствующей задачи — `note --flush` вместе с основным текстом.

    Сценарий: строка «в задаче X», X поделена либо её нет среди задач;
    удержана запись `set-state` с ключом `в задаче X`. Текст называет
    `note --flush` и основной текст вида («задача поделена на» либо
    «задачи нет в базе»).

    Ловит мутацию: удержанные записи проверяются только у строк с командой
    исправления; `note --flush` вытесняет основной текст вида.
    """
    seed, rng = make_rng()
    task_id, part1, part2 = ulid(rng), ulid(rng), ulid(rng)
    tasks = {}
    if kind == "divided":
        tasks = {task_id: task("killed", True, [[part1, "in_dev"], [part2, "done"]]),
                 part1: task("in_dev"), part2: task("done")}
    pending = [{"kind": "set-state", "key": f"в задаче {task_id}",
                "text": "открыто"}]
    result = verdict(document({"бэклог": [row("бэклог", f"в задаче {task_id}")]}),
                     tasks, pending)
    msg = f"зерно: {seed}; {result}"
    (finding,) = by_id(result, task_id)
    assert finding["kind"] == kind, msg
    assert "note --flush" in result["detail"], msg
    words = "задача поделена на" if kind == "divided" else "задачи нет в базе"
    assert words in result["detail"], msg


@pytest.mark.parametrize("case", ["одна строка", "вторая строка", "удержана запись"])
def test_ac4_long_row_key_and_ambiguity_by_full_row(case):
    """Строка длиннее 80 знаков: ключ, удержанная запись и неоднозначность — по полной строке.

    Сценарий: строка «в задаче X» (X в `done`), ключ `в задаче X` которой
    стоит после 80-го знака. Одна строка — команда `note --set-state`,
    неоднозначности нет; вторая длинная строка несёт `в задаче X` в ячейке
    описания после 80-го знака — ключ неоднозначен; удержана запись
    `set-state` с ключом `в задаче X` — названа `note --flush`.

    Ловит мутацию: ключ и неоднозначность считаются по усечённому тексту
    строки.
    """
    seed, rng = make_rng()
    task_id = ulid(rng)
    first = row("копилка", f"в задаче {task_id}", LONG_NOTE)
    rows, pending = {"копилка": [first]}, []
    if case == "вторая строка":
        rows["бэклог"] = [row("бэклог", "открыто", f"{LONG_NOTE} в задаче {task_id}")]
    elif case == "удержана запись":
        pending = [{"kind": "set-state", "key": f"в задаче {task_id}",
                    "text": f"закрыто {task_id}"}]
    result = verdict(document(rows), {task_id: task("done")}, pending)
    msg = f"зерно: {seed}; {result}"
    (finding,) = by_id(result, task_id)
    command = finding["command"] or ""
    if case == "одна строка":
        assert finding["ambiguous"] is False, msg
        assert set_state_command(task_id, f"закрыто {task_id}") in command, msg
    elif case == "вторая строка":
        assert finding["ambiguous"] is True, msg
        assert "--set-state" not in command, msg
    else:
        assert "note --flush" in command, msg
        assert "--set-state" not in command, msg
