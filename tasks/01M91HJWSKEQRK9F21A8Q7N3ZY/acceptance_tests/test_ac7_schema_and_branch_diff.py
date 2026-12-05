"""Таблица `merge_ci_watch` в свежей и догнанной схеме; дифф ветки в своих зонах.

Группа: разовый

Красен до реализации: константы `schema.MERGE_CI_WATCH_DDL` ещё нет — первое утверждение `hasattr(schema, "MERGE_CI_WATCH_DDL")` падает провалом проверки.

Дифф задачи — помощником пульта `_pult.py` (`changed_paths`,
`branch_diff`) от базы пульта. Схемы сравниваются перечнями строк
`sqlite_master`, упорядоченными по `type` и `name`: таблицы, созданные
`migrate`, встают в конец по `rowid`, и порядок `rowid` не сравнивается.
"""
import inspect
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _pult import branch_diff, changed_paths  # noqa: E402

from orchestrator import schema  # noqa: E402

ZONE = {"orchestrator/merge_ci.py", "orchestrator/store.py",
        "orchestrator/schema.py", "orchestrator/fsm_merge_gate.py",
        "orchestrator/auto.py", "tests/test_merge_ci.py"}


def master(path: Path) -> list:
    conn = sqlite3.connect(path)
    try:
        return sorted(conn.execute(
            "SELECT type, name, tbl_name, sql FROM sqlite_master").fetchall(),
            key=lambda r: (r[0], r[1]))
    finally:
        conn.close()


def existing_paths_in_diff(diff: str) -> list:
    """Пути диффа, которые были в базе (блок без `new file mode`)."""
    found = []
    for block in re.split(r"(?m)^(?=diff --git )", diff):
        head = re.match(r"diff --git a/(\S+) b/(\S+)", block)
        if head is None:
            continue
        if not re.search(r"(?m)^new file mode ", block):
            found.append(head.group(1))
    return found


def test_ac7_watch_table_in_fresh_and_migrated_schema_and_diff_in_zones():
    """Свежая и догнанная база дают один перечень `sqlite_master` с `merge_ci_watch`; дифф не трогает чужих файлов.

    Свежая — `create_schema` на пустом файле; догнанная — та же схема без
    `merge_ci_watch` и `verify_marks` (из середины `SCHEMA`), затем
    `migrate`. Литерал `MERGE_CI_WATCH_DDL` стоит и в `SCHEMA`, и в теле
    `migrate`. Дифф ветки не меняет существующих файлов `tests/` и файлов
    `orchestrator/`, `scripts/` вне зоны задачи.

    Ловит мутацию: таблица только в `SCHEMA` — в догнанной базе её нет,
    перечни расходятся; только в `migrate` — свежая база без таблицы;
    правка существующего теста под новое поведение — путь `tests/` из
    базы в диффе; правка файла `orchestrator/` вне зоны — путь в перечне.
    """
    assert hasattr(schema, "MERGE_CI_WATCH_DDL"), \
        "константы schema.MERGE_CI_WATCH_DDL ещё нет"

    assert schema.MERGE_CI_WATCH_DDL in schema.SCHEMA
    assert "MERGE_CI_WATCH_DDL" in inspect.getsource(schema.migrate)

    with tempfile.TemporaryDirectory() as tmp:
        fresh, caught = Path(tmp) / "fresh.db", Path(tmp) / "caught.db"
        for path in (fresh, caught):
            conn = sqlite3.connect(path)
            conn.row_factory = sqlite3.Row
            schema.create_schema(conn)
            conn.close()
        conn = sqlite3.connect(caught)
        conn.row_factory = sqlite3.Row
        conn.execute("DROP TABLE merge_ci_watch")
        conn.execute("DROP TABLE verify_marks")
        conn.commit()
        schema.migrate(conn)
        conn.commit()
        conn.close()
        fresh_rows, caught_rows = master(fresh), master(caught)
    assert "merge_ci_watch" in [r[1] for r in fresh_rows]
    assert fresh_rows == caught_rows, (
        [r for r in fresh_rows if r not in caught_rows],
        [r for r in caught_rows if r not in fresh_rows])

    touched_tests = [p for p in existing_paths_in_diff(branch_diff())
                     if p.startswith("tests/")]
    assert touched_tests == [], touched_tests
    foreign = [p for p in changed_paths()
               if p.startswith(("orchestrator/", "scripts/")) and p not in ZONE]
    assert foreign == [], foreign
