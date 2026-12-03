"""Строка `doctor` `core-reference-volume:<проект>` и алерт у предела объёма исходников справочника ядра.

Группа: долгоживущий
Красен до реализации: подмодуля `orchestrator.doctor.core_reference_volume` ещё нет — первая проверка теста `assert importlib.util.find_spec(...) is not None` падает провалом проверки.

Малый тест функции поверхности `check_core_reference_volume` в лёгкой
песочнице с БД (фикстура `initialized_tmp_root`): проект артели со
включённым справочником ядра (поле `core_reference` записи `targets.yaml`
песочницы), объём исходников и коммит базы — открытые функции
`reference_cache.source_volume` и `reference_cache.branch_commit`,
подменённые фиксированными ответами фикстурой `monkeypatch`.
"""
import importlib
import importlib.util

import pytest

from orchestrator import alerts, config, reference_cache, store, targets
from tests.sandbox import artel_target_entry

SOURCE = "core_reference.volume"
CORE_REFERENCE_FIELD = """    core_reference:
      modules: [orchestrator/store.py]
"""


@pytest.fixture
def project(initialized_tmp_root):
    """Запись артели песочницы со включённым справочником ядра: (имя, запись)."""
    config.TARGETS.write_text(
        "targets:\n" + artel_target_entry() + CORE_REFERENCE_FIELD,
        encoding="utf-8")
    name = config.DEFAULT_TARGET
    return name, targets.load()[name]


def volume_alerts(conn) -> list:
    return [row for row in alerts.open_alerts(conn) if row["source"] == SOURCE]


def test_ac2_line_level_and_alert_without_numbers(project, monkeypatch):
    """Три прогона проверки: `warn` без алерта, `alert` с одним алертом, повтор с другими числами — алерт тот же.

    Сценарий: ответ объёма (1072, 27053261) при sha `"a" * 40` — одна строка
    `core-reference-volume:artel` со статусом `warn` и текстом
    «27053261 байт из 33554432» и «80.6 %», открытого алерта
    `core_reference.volume` нет. Ответ (1072, 28521268) — статус `warn`,
    в тексте «28521268» и «85.0 %», открыт ровно один алерт `trigger` с
    этим источником. Ответ (1073, 28600000) при sha `"b" * 40` — статус
    `warn`, в тексте «1073», «28600000» и «85.2 %»; открыт по-прежнему
    ровно один алерт, и в его тексте нет ни чисел, ни долей, ни sha
    обоих вызовов. Подмены ставятся на атрибуты модуля `reference_cache`
    — проверка обязана читать их в момент вызова.

    Ловит мутацию: строка не подключена к уровню (статус `ok` при 80.6 %
    или текст без чисел); алерт заводится уже на уровне `warn` (после
    первого вызова есть открытый алерт); в текст алерта попадают числа
    или sha (второй вызов с другими числами заводит второй открытый
    алерт, либо в тексте алерта находится «28521268»/«aaaaaaaaaaaa»);
    доля печатается не одним знаком после точки («80.62 %» или «81 %»
    вместо «80.6 %»).
    """
    assert importlib.util.find_spec(
        "orchestrator.doctor.core_reference_volume") is not None, "модуля ещё нет"
    module = importlib.import_module("orchestrator.doctor.core_reference_volume")
    name, entry = project
    conn = store.db()
    line_name = f"core-reference-volume:{name}"
    answer = {"volume": (1072, 27053261), "sha": "a" * 40}
    monkeypatch.setattr(reference_cache, "source_volume",
                        lambda clone, sha: answer["volume"])
    monkeypatch.setattr(reference_cache, "branch_commit",
                        lambda clone, branch: (answer["sha"], ""))

    lines = module.check_core_reference_volume(conn, name, entry)
    assert [line.name for line in lines] == [line_name], lines
    assert lines[0].status == "warn", lines[0]
    assert "27053261 байт из 33554432" in lines[0].detail, lines[0].detail
    assert "80.6 %" in lines[0].detail, lines[0].detail
    assert volume_alerts(conn) == [], "алерт на уровне warn"

    answer["volume"] = (1072, 28521268)
    lines = module.check_core_reference_volume(conn, name, entry)
    assert [line.name for line in lines] == [line_name], lines
    assert lines[0].status == "warn", lines[0]
    assert "28521268" in lines[0].detail, lines[0].detail
    assert "85.0 %" in lines[0].detail, lines[0].detail
    opened = volume_alerts(conn)
    assert len(opened) == 1, [dict(row) for row in opened]
    assert opened[0]["kind"] == "trigger", dict(opened[0])

    answer["volume"], answer["sha"] = (1073, 28600000), "b" * 40
    lines = module.check_core_reference_volume(conn, name, entry)
    assert [line.name for line in lines] == [line_name], lines
    assert lines[0].status == "warn", lines[0]
    for part in ("1073", "28600000", "85.2 %"):
        assert part in lines[0].detail, (part, lines[0].detail)
    opened = volume_alerts(conn)
    assert len(opened) == 1, [dict(row) for row in opened]
    message = opened[0]["message"]
    for part in ("1073", "28600000", "85.2", "1072", "28521268", "85.0",
                 "aaaaaaaaaaaa", "bbbbbbbbbbbb"):
        assert part not in message, (part, message)
