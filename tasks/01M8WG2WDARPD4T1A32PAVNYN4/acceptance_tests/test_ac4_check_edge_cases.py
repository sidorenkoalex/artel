"""`check_core_reference_volume`: выключенный справочник, сломанная запись, пропуски, уровень `over` и алерт после подтверждения.

Группа: разовый
Красен до реализации: подмодуля `orchestrator.doctor.core_reference_volume` ещё нет — первая проверка каждого теста `assert importlib.util.find_spec(...) is not None` падает провалом проверки.

Лёгкая песочница с БД (`initialized_tmp_root`); объём исходников и коммит
базы — открытые `reference_cache.source_volume` и
`reference_cache.branch_commit`, подменённые фикстурой `monkeypatch`.
"""
import importlib
import importlib.util

import pytest

from orchestrator import alerts, config, reference_cache, store, targets
from tests.sandbox import artel_target_entry

MODULE = "orchestrator.doctor.core_reference_volume"
SOURCE = "core_reference.volume"
CORE_REFERENCE_FIELD = """    core_reference:
      modules: [orchestrator/store.py]
"""
OVER_TEXT = "сверх предела: справочник не строится и в бриф не идёт"


def check_module():
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    return importlib.import_module(MODULE)


def volume_alerts(conn) -> list:
    return [row for row in alerts.open_alerts(conn) if row["source"] == SOURCE]


def unavailable(text: str):
    """`VolumeUnavailable` с `reason` — без допущений о конструкторе."""
    exc = reference_cache.VolumeUnavailable.__new__(reference_cache.VolumeUnavailable)
    Exception.__init__(exc, text)
    exc.reason = text
    return exc


@pytest.fixture
def enabled(initialized_tmp_root):
    """Запись артели песочницы со включённым справочником: (имя, запись)."""
    config.TARGETS.write_text(
        "targets:\n" + artel_target_entry() + CORE_REFERENCE_FIELD,
        encoding="utf-8")
    return config.DEFAULT_TARGET, targets.load()[config.DEFAULT_TARGET]


@pytest.fixture
def stubs(monkeypatch):
    """Изменяемые ответы подменённых `source_volume` и `branch_commit`."""
    answer = {"volume": (1072, 28521268), "commit": ("a" * 40, ""), "raise": None}

    def source_volume(clone, sha):
        if answer["raise"] is not None:
            raise answer["raise"]
        return answer["volume"]

    monkeypatch.setattr(reference_cache, "source_volume", source_volume,
                        raising=False)
    monkeypatch.setattr(reference_cache, "branch_commit",
                        lambda clone, branch: answer["commit"])
    return answer


def test_ac4_reference_off_gives_no_line(initialized_tmp_root, stubs):
    """Запись проекта без поля `core_reference` — пустой список.

    Сценарий: запись артели песочницы без справочника; подменённый объём
    дал бы строку уровня `alert`. Ни строки, ни алерта нет.

    Ловит мутацию: проверка не смотрит на настройку справочника и
    печатает строку (и заводит алерт) у проекта с выключенным справочником.
    """
    module = check_module()
    name = config.DEFAULT_TARGET
    conn = store.db()
    assert module.check_core_reference_volume(conn, name, targets.load()[name]) == []
    assert volume_alerts(conn) == []


def test_ac4_targets_error_gives_no_line(enabled, stubs, monkeypatch):
    """`targets.core_reference` бросает `TargetsError` — пустой список, без исключения.

    Ловит мутацию: `TargetsError` не перехвачен и роняет проверку, либо
    сломанная запись даёт строку `skip`/`warn` вместо отсутствия строки.
    """
    module = check_module()
    name, entry = enabled

    def broken(project):
        raise targets.TargetsError("запись проекта не прочитана")

    monkeypatch.setattr(targets, "core_reference", broken)
    assert module.check_core_reference_volume(store.db(), name, entry) == []


def test_ac4_no_clone_gives_skip_with_reason(enabled, stubs):
    """`branch_commit` вернул (`None`, «клона проекта нет») — одна строка `skip` с этой причиной.

    Ловит мутацию: `None` вместо sha уходит в `source_volume` и строка
    получает уровень, либо причина пропуска не попадает в текст строки.
    """
    module = check_module()
    name, entry = enabled
    stubs["commit"] = (None, "клона проекта нет")
    lines = module.check_core_reference_volume(store.db(), name, entry)
    assert [(line.name, line.status) for line in lines] == [
        (f"core-reference-volume:{name}", "skip")], lines
    assert "клона проекта нет" in lines[0].detail, lines[0].detail


def test_ac4_volume_unavailable_gives_skip_with_reason(enabled, stubs):
    """`source_volume` бросает `VolumeUnavailable` — одна строка `skip` с текстом сбоя, без исключения.

    Ловит мутацию: `VolumeUnavailable` не перехвачен и роняет проверку,
    либо текст сбоя (`reason`) не попадает в строку.
    """
    module = check_module()
    name, entry = enabled
    reason = "справочник ядра: источник недоступен — ls-tree: код 128"
    stubs["raise"] = unavailable(reason)
    lines = module.check_core_reference_volume(store.db(), name, entry)
    assert [(line.name, line.status) for line in lines] == [
        (f"core-reference-volume:{name}", "skip")], lines
    assert reason in lines[0].detail, lines[0].detail


def test_ac4_over_then_new_alert_after_ack(enabled, stubs):
    """Уровень `over` — `warn`, текст «сверх предела…» и алерт; после подтверждения — новый алерт.

    Сценарий: ответ (2001, 0) — строка `warn` с текстом уровня `over`,
    открыт алерт `core_reference.volume`. Оператор подтверждает его
    (`alerts.ack` с решением); следующий вызов на уровне `alert`
    (1072, 28521268) заводит новый открытый алерт.

    Ловит мутацию: алерт заводится только на `alert`, не на `over`;
    уровень `over` печатается текстом «тревога…»; дедуп ищет и среди
    подтверждённых алертов — после `ack` новый не заводится.
    """
    module = check_module()
    name, entry = enabled
    conn = store.db()
    stubs["volume"] = (2001, 0)
    lines = module.check_core_reference_volume(conn, name, entry)
    assert [(line.name, line.status) for line in lines] == [
        (f"core-reference-volume:{name}", "warn")], lines
    assert OVER_TEXT in lines[0].detail, lines[0].detail
    opened = volume_alerts(conn)
    assert len(opened) == 1, [dict(row) for row in opened]
    first = opened[0]["id"]
    assert alerts.ack(conn, first, "operator", "отложено до решения о пределе") is None

    stubs["volume"] = (1072, 28521268)
    module.check_core_reference_volume(conn, name, entry)
    opened = volume_alerts(conn)
    assert len(opened) == 1, [dict(row) for row in opened]
    assert opened[0]["id"] != first
