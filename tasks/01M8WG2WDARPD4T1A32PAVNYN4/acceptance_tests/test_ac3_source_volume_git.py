"""`source_volume` на настоящем git против проверки пределов `_read_commit`.

Группа: разовый
Красен до реализации: функции `reference_cache.source_fill_level` (и `source_volume`, `VolumeUnavailable`) ещё нет — первая проверка теста `assert hasattr(...)` падает провалом проверки.

Временный git-репозиторий вне репозитория пульта: коммит с тремя `.py`
разного размера, файлом не `.py` и `.py` крупнее подменённого
`config.CORE_REFERENCE_MAX_BLOB_BYTES`. Порядок проверок `_read_commit`
(сначала число файлов, затем объём) после мержа держит только эта планка.
"""
import os
import signal
import subprocess
import tempfile
import time
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import config, reference_cache

SIZES = {"a.py": 101, "pkg/b.py": 257, "pkg/sub/c.py": 409}
BIG = ("big.py", 2048)
OTHER = ("notes.txt", 333)
BLOB_LIMIT = 1024


def git(repo: Path, *args: str) -> str:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_CONFIG_NOSYSTEM": "1"}
    proc = subprocess.Popen(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid",
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
        start_new_session=True)
    try:
        out, err = proc.communicate(timeout=60)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise
    if proc.returncode != 0:
        raise RuntimeError(f"подготовка репозитория: git {args}: {err}")
    return out


@pytest.fixture
def commit():
    """(клон, sha) временного репозитория с коммитом-образцом."""
    with tempfile.TemporaryDirectory(prefix="artel-ac3-") as tmp:
        repo = Path(tmp) / "repo"
        repo.mkdir()
        git(repo, "init", "-q")
        for rel, size in [*SIZES.items(), BIG, OTHER]:
            path = repo / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x" * (size - 1) + b"\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "образец")
        yield repo, git(repo, "rev-parse", "HEAD").strip()


def test_ac3_source_volume_matches_read_commit_limits(commit):
    """`source_volume` считает те же записи, что сверяет с пределами `_read_commit`.

    Сценарий: при пределе blob 1024 байта `source_volume` даёт (3, сумма
    трёх `.py`) — без `.txt` и без крупного `.py`. Тот же коммит при пределе
    объёма «сумма минус 1» — `_read_commit` бросает сбой `OVER_LIMITS`;
    при пределах «файлов 2» и «сумма минус 1» сразу — сбой `OVER_LIMITS`
    с подробностью «файлов 3 > 2», не про объём. Несуществующий sha —
    `VolumeUnavailable` с непустым `reason`, не внутренний `_Failure`.

    Ловит мутацию: `source_volume` считает иначе, чем проверка пределов
    сборки (учитывает `.txt` или крупный `.py` — 4 или 5 файлов и другая
    сумма); при двойном превышении первым назван объём в байтах
    («объём … байт >» вместо «файлов 3 > 2»); `_Failure` сборки выходит
    из `source_volume` наружу.
    """
    assert hasattr(reference_cache, "source_fill_level"), "функции ещё нет"
    assert hasattr(reference_cache, "source_volume"), "функции ещё нет"
    assert hasattr(reference_cache, "VolumeUnavailable"), "исключения ещё нет"
    clone, sha = commit
    total = sum(SIZES.values())
    with mock.patch.object(config, "CORE_REFERENCE_MAX_BLOB_BYTES", BLOB_LIMIT):
        assert reference_cache.source_volume(clone, sha) == (3, total)

        with mock.patch.object(config, "CORE_REFERENCE_MAX_SOURCE_BYTES", total - 1):
            with pytest.raises(reference_cache._Failure) as over:
                reference_cache._read_commit(clone, sha, time.monotonic() + 60)
            assert over.value.alert == reference_cache.OVER_LIMITS, over.value.alert

            with mock.patch.object(config, "CORE_REFERENCE_MAX_FILES", 2):
                with pytest.raises(reference_cache._Failure) as both:
                    reference_cache._read_commit(clone, sha, time.monotonic() + 60)
            assert both.value.alert == reference_cache.OVER_LIMITS, both.value.alert
            assert "файлов 3 > 2" in both.value.detail, both.value.detail
            assert "объём" not in both.value.detail, both.value.detail

        with pytest.raises(reference_cache.VolumeUnavailable) as missing:
            reference_cache.source_volume(clone, "0" * 40)
    assert not isinstance(missing.value, reference_cache._Failure)
    assert isinstance(missing.value.reason, str) and missing.value.reason.strip(), \
        repr(getattr(missing.value, "reason", None))
