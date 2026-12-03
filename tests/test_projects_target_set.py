"""`target-set`: краевые случаи правила комментария и значения, не покрытые долгоживущими файлами задачи 01M6KBD9FC36WARWSY9Z0JDMG5.

Песочница — `initialized_tmp_root` (пути `config` во временном каталоге);
команда зовётся через `artel.main()` с подменённым `sys.argv`.
"""
import sys
from unittest import mock

from orchestrator import artel, config, yamlmini
from tests.sandbox import artel_target_entry

RECORD = ("targets:\n  sandbox:\n"
          "    description:\n      base: main\n      components:\n"
          "        app:\n          runner: pytest-own\n"
          "          command: [python3, -m, pytest]\n"
          "          report: junit-xml\n          paths: ^app/\n"
          "          long_lived: app/tests/test_<id>_<name>.py\n"
          "    policy:\n      no_paths: []\n      project_skills: []\n"
          "      merge_gate: operator\n"
          "    machine:\n      forge: github\n"
          "      url: https://localhost/team/sandbox\n"
          "      token_slot: sandbox-token\n")


def local_file():
    return config.TARGETS.parent / ".artel" / "targets.yaml"


def write_layers(text: str) -> None:
    config.TARGETS.write_text("targets:\n" + artel_target_entry(), encoding="utf-8")
    local_file().parent.mkdir(parents=True, exist_ok=True)
    local_file().write_text(text, encoding="utf-8")


def run(*argv) -> bool:
    with mock.patch.object(sys, "argv", ["artel.py", *argv]):
        try:
            artel.main()
        except SystemExit as exc:
            return exc.code in (0, None)
    return True


def test_comment_after_block_key_refused(initialized_tmp_root):
    """Комментарий сразу после ключа блока (`policy:  # x`) — отказ, файл прежний.

    Ловит мутацию: правило комментария смотрит только хвост после
    непустого значения — `#` в начале значения после `:` пропущен, и
    пересборка молча стирает комментарий.
    """
    text = RECORD.replace("    policy:\n", "    policy:  # note\n", 1)
    write_layers(text)
    before = local_file().read_bytes()
    assert not run("target-set", "sandbox", "policy.ref_required", "box")
    assert local_file().read_bytes() == before


def test_hash_without_space_is_value(initialized_tmp_root):
    """Значение `a#b` (`#` не после пробела) — не комментарий: записано целиком.

    Ловит мутацию: проверка потери текста ищет `#` в любом месте значения
    — `a#b` отвергнут; либо значение записано не той строкой.
    """
    write_layers(RECORD)
    assert run("target-set", "sandbox", "policy.ref_required", "a#b")
    data = yamlmini.mapping(local_file().read_text(encoding="utf-8"))
    assert data["targets"]["sandbox"]["policy"]["ref_required"] == "a#b"


def test_ac2_backup_copy_is_0600_and_never_overwrites(tmp_root):
    """Копия прежнего файла записи проектов — права 0600 при umask 0o022, без перезаписи.

    Группа: долгоживущий

    При umask 0o022 (выставлен и возвращён в самом тесте) и `config.LOGS`
    песочницы `projects.backup_copy` копирует файл со строкой времени
    `20261203T000000Z`: копия — ровно 0600 и те же байты. Затем прежний
    файл меняется, и второй вызов с той же строкой времени даёт имя с
    суффиксом `-1`, права 0600 и новые байты; первая копия не изменилась.

    Ловит мутацию: права копии берутся от umask (`open(..., "xb")` без
    режима — 0644 вместо 0600); потеряно создание без перезаписи (второй
    вызов пишет в имя первой копии — суффикса `-1` нет, байты первой копии
    заменены).
    """
    import os
    import stat

    from orchestrator import projects
    assert hasattr(projects, "backup_copy"), "функции projects.backup_copy ещё нет"
    source = tmp_root.root / "targets-source.yaml"
    first_bytes = b"targets:\n  one: {}\n"
    second_bytes = b"targets:\n  two: {}\n"
    previous = os.umask(0o022)
    try:
        source.write_bytes(first_bytes)
        first = projects.backup_copy(source, "20261203T000000Z")
        source.write_bytes(second_bytes)
        second = projects.backup_copy(source, "20261203T000000Z")
    finally:
        os.umask(previous)

    assert stat.S_IMODE(first.stat().st_mode) == 0o600, oct(first.stat().st_mode)
    assert first.read_bytes() == first_bytes
    assert first.parent == config.LOGS
    assert second != first
    assert second.name.endswith("-1.yaml"), second.name
    assert stat.S_IMODE(second.stat().st_mode) == 0o600, oct(second.stat().st_mode)
    assert second.read_bytes() == second_bytes
