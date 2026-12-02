"""Подключение строки `core-reference-volume:<проект>` к команде `doctor` (`all_checks`).

Группа: разовый
Красен до реализации: подмодуля `orchestrator.doctor.core_reference_volume` ещё нет — первая проверка каждого варианта `assert importlib.util.find_spec(...) is not None` падает провалом проверки.

Песочница с БД (`initialized_tmp_root`): в `targets.yaml` — артель и
временный дублёр записи внешнего проекта (не настоящий клон; строка
конвенций у него есть всегда — `project-conventions-<проект>`). Объём
исходников и коммит базы — открытые `reference_cache.source_volume` и
`reference_cache.branch_commit`, подменённые фикстурой `monkeypatch`.
Внешние процессы, кроме git без сети, не запускаются.
"""
import importlib
import importlib.util
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import alerts, config, doctor, reference_cache, store, targets
from tests.sandbox import artel_target_entry

MODULE = "orchestrator.doctor.core_reference_volume"
SOURCE = "core_reference.volume"
EXTERNAL = "vneshniyproekt"
CORE_REFERENCE_FIELD = """    core_reference:
      modules: [orchestrator/store.py]
"""
EXTERNAL_ENTRY = """  {name}:
    forge: github
    url: file:///nonexistent/{name}
    base: osnova
    token_slot: {name}-token
    no_paths: []
    project_skills: []
    merge_gate: operator
"""
NETWORK_GIT = {"fetch", "ls-remote", "push", "clone", "pull"}
REASON_NO_CLONE = "клона проекта нет"
REASON_UNAVAILABLE = "справочник ядра: источник недоступен — ls-tree: код 128"


def unavailable(text: str):
    """`VolumeUnavailable` с `reason` — без допущений о конструкторе."""
    exc = reference_cache.VolumeUnavailable.__new__(reference_cache.VolumeUnavailable)
    Exception.__init__(exc, text)
    exc.reason = text
    return exc


def local_git(argv) -> bool:
    if not isinstance(argv, (list, tuple)) or not argv:
        return False
    words = [str(a) for a in argv]
    return Path(words[0]).name == "git" and not NETWORK_GIT & set(words[1:])


def doctor_lines(conn) -> list:
    """`all_checks(conn)`: запускается только git без сети."""
    real_run, real_popen = subprocess.run, subprocess.Popen

    def run(argv, *args, **kwargs):
        if local_git(argv):
            return real_run(argv, *args, **kwargs)
        empty = "" if (kwargs.get("text") or kwargs.get("encoding")
                       or kwargs.get("universal_newlines")) else b""
        return subprocess.CompletedProcess(argv, 127, empty, empty)

    def popen(argv, *args, **kwargs):
        if local_git(argv):
            return real_popen(argv, *args, **kwargs)
        raise FileNotFoundError(f"песочница: внешний процесс {argv!r} не запускается")

    with mock.patch.object(subprocess, "run", run), \
            mock.patch.object(subprocess, "Popen", popen):
        return doctor.all_checks(conn)


def volume_alerts(conn, name: str) -> list:
    return [row for row in alerts.open_alerts(conn)
            if row["source"] == SOURCE and row["target"] == name]


def declare(enabled: bool) -> None:
    field = CORE_REFERENCE_FIELD if enabled else ""
    config.TARGETS.write_text(
        "targets:\n" + artel_target_entry() + field
        + EXTERNAL_ENTRY.format(name=EXTERNAL) + field, encoding="utf-8")


@pytest.mark.parametrize("case, volume, commit, failure, status, phrase, alert", [
    ("ниже 75 %", (1072, 25165823), ("a" * 40, ""), None, "ok", "в норме", False),
    ("75 %", (1072, 25165824), ("a" * 40, ""), None, "warn", "предупреждение:", False),
    ("85 %", (1072, 28521268), ("a" * 40, ""), None, "warn", "тревога:", True),
    ("справочник выключен", (1072, 28521268), ("a" * 40, ""), None, None, None, False),
    ("клона нет", (1072, 28521268), (None, REASON_NO_CLONE), None, "skip",
     REASON_NO_CLONE, False),
    ("VolumeUnavailable", None, ("a" * 40, ""), REASON_UNAVAILABLE, "skip",
     REASON_UNAVAILABLE, False),
])
def test_ac6_doctor_line_equals_check_output(initialized_tmp_root, monkeypatch, case,
                                             volume, commit, failure, status,
                                             phrase, alert):
    """Строка `doctor` по проекту совпадает с выводом проверки; у внешнего проекта — сразу за строкой конвенций.

    Сценарий: состояние варианта — у артели и у внешнего проекта; команда
    `doctor` (`all_checks`) не падает; строка `core-reference-volume:<проект>`
    в её выводе — та же (имя, статус, текст), что вернула
    `check_core_reference_volume` на тех же входах: ниже 75 % — `ok` с
    «в норме», 75 % — `warn` «предупреждение: …», 85 % — `warn` «тревога: …»
    с открытым алертом, выключенный справочник — строки нет, без клона и
    при `VolumeUnavailable` — `skip` с причиной. У внешнего проекта строка
    стоит сразу за `project-conventions-<проект>`.

    Ловит мутацию: строка печатается при выключенном справочнике; `doctor`
    падает без клона или при `VolumeUnavailable` вместо `skip`; строка ниже
    75 % пропадает (печать только у `warn` и выше); строка не подключена к
    `all_checks` или печатается не следом за строками конвенций внешнего
    проекта (например, после `recovery`-сверки или в конце списка).
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    module = importlib.import_module(MODULE)
    declare(enabled=status is not None)

    def source_volume(clone, sha):
        if failure is not None:
            raise unavailable(failure)
        return volume

    monkeypatch.setattr(reference_cache, "source_volume", source_volume)
    monkeypatch.setattr(reference_cache, "branch_commit",
                        lambda clone, branch: commit)
    conn = store.db()
    lines = doctor_lines(conn)
    names = [line.name for line in lines]
    declared = targets.load()
    for name in (config.DEFAULT_TARGET, EXTERNAL):
        line_name = f"core-reference-volume:{name}"
        got = [tuple(line) for line in lines if line.name == line_name]
        if status is None:
            assert got == [], (case, name, got)
            assert module.check_core_reference_volume(conn, name, declared[name]) == []
            continue
        assert len(got) == 1, (case, name, got)
        assert got[0][1] == status, (case, name, got)
        assert phrase in got[0][2], (case, name, got)
        assert bool(volume_alerts(conn, name)) is alert, (case, name)
        expected = [tuple(line) for line in
                    module.check_core_reference_volume(conn, name, declared[name])]
        assert got == expected, (case, name, got, expected)
    conventions = f"project-conventions-{EXTERNAL}"
    assert conventions in names, names
    if status is not None:
        at = names.index(conventions)
        assert names[at + 1] == f"core-reference-volume:{EXTERNAL}", names[at:at + 3]
