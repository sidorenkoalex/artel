"""Юнит-тесты новых видов `prune` и копии записи проектов (SPEC
01M8WG325FWBP9V8XV1RG0BG15) — срезы, которых нет в долгоживущих тестах
задачи: права копии при нулевом umask и файлы с префиксом временного
каталога.
"""
import os
import stat
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import config, projects, prune  # noqa: E402
from tests.sandbox import TmpRootTest  # noqa: E402


class BackupCopyModeTest(TmpRootTest):

    def test_copy_is_0600_under_zero_umask(self):
        """Копия записи проектов при umask 0 — ровно 0600, байты прежние.

        Ловит мутацию: режим создания копии `0o666`/`0o644` вместо `0o600`
        (при umask 0 права копии шире 0600).
        """
        source = self.root / "targets.yaml"
        source.write_bytes(b"targets: {}\n")
        previous = os.umask(0)
        try:
            copy = projects.backup_copy(source, "20261203T000000Z")
        finally:
            os.umask(previous)

        self.assertEqual(copy.parent, config.LOGS)
        self.assertEqual(stat.S_IMODE(copy.stat().st_mode), 0o600)
        self.assertEqual(copy.read_bytes(), b"targets: {}\n")


class TempOrphansFormTest(TmpRootTest):

    def test_plain_file_with_prefix_is_not_an_orphan(self):
        """Обычный старый файл с префиксом `artel-pycache-` не участвует.

        Ловит мутацию: в `temp_orphans` пропала проверка «каталог» — файл
        с префиксом попадает в удаляемые.
        """
        root = self.root / "temp"
        root.mkdir()
        plain = root / "artel-pycache-file"
        plain.write_text("x", encoding="utf-8")
        os.utime(plain, (1000, 1000))
        orphan = root / "artel-merge-carpentry-old"
        orphan.mkdir()
        os.utime(orphan, (1000, 1000))

        remove, left = prune.temp_orphans(root, 2000)

        self.assertEqual(remove, [(orphan, 0)])
        self.assertEqual(left, [])


if __name__ == "__main__":
    unittest.main()
