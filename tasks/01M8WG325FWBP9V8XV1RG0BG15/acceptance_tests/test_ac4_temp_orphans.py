"""AC-4: временные каталоги-сироты `artel-pycache-*` и `artel-merge-carpentry-*`.

Группа: разовый
Красен до реализации: функций prune.aged_files и prune.temp_orphans ещё нет — первая проверка каждого теста `assert hasattr(prune, "aged_files")` падает провалом утверждения до вызова команды.

Песочница — `initialized_tmp_root`. Второй строкой — безопасная форма
преамбулы критериев: `prune.temp_root()` не равен системному временному
каталогу процесса; каталоги для `cmd_prune` создаются только под
`prune.temp_root()` песочницы, системный временный каталог тест не
трогает.
"""
import os
import tempfile
import time
from pathlib import Path

from orchestrator import config, prune
from tests.sandbox import capture

GIT_LEFT = "оставлен — есть .git"


def _safe_preamble() -> Path:
    assert hasattr(prune, "aged_files"), "функции prune.aged_files ещё нет"
    temp = Path(prune.temp_root()).resolve()
    assert temp != Path(tempfile.gettempdir()).resolve(), \
        "prune видит системный временный каталог — изоляция песочницы не подключена"
    assert hasattr(prune, "temp_orphans"), "функции prune.temp_orphans ещё нет"
    return temp


def _dir(path: Path, mtime: float, files=("f.bin",)) -> Path:
    path.mkdir(parents=True)
    for name in files:
        (path / name).write_text(name, encoding="utf-8")
        os.utime(path / name, (mtime, mtime))
    os.utime(path, (mtime, mtime))
    return path


def _layout(root: Path, outside: Path) -> dict:
    """Старый `x`, свежий `y`, старый `z` с `.git`, старый `artel-canary-w`,
    ссылка `l` на каталог с mtime 1000."""
    now = time.time()
    target = _dir(outside / "link-target", 1000)
    link = root / "artel-pycache-l"
    os.symlink(target, link)
    return {
        "x": _dir(root / "artel-pycache-x", 1000),
        "y": _dir(root / "artel-pycache-y", now),
        "z": _dir(root / "artel-merge-carpentry-z", 1000, files=(".git", "f.bin")),
        "w": _dir(root / "artel-canary-w", 1000),
        "l": link,
        "target": target,
    }


def test_ac4_temp_orphans_selects_only_old_prefixed_dirs(initialized_tmp_root):
    """`prune.temp_orphans` на каталоге теста: удаляемый — только `x`, оставленный — `z`.

    Ловит мутацию: ссылка `artel-pycache-l` на старый каталог принята за
    сироту (в удаляемых есть `l`); каталог с `.git` попал в удаляемые или
    пропал из оставленных; префикс не проверяется (в удаляемых
    `artel-canary-w`); давность не сравнивается (в удаляемых свежий `y`).
    """
    _safe_preamble()
    root = initialized_tmp_root.root / "temp-under-test"
    root.mkdir()
    case = _layout(root, initialized_tmp_root.root / "outside")
    cutoff = time.time() - config.PRUNE_TEMP_MIN_AGE_SEC

    remove, left = prune.temp_orphans(root, cutoff)

    assert [Path(path).name for path, _count in remove] == ["artel-pycache-x"], remove
    assert [(Path(path).name, reason) for path, reason in left] == \
        [("artel-merge-carpentry-z", "есть .git")], left


def test_ac4_execute_removes_only_orphan_and_keeps_git_and_link(initialized_tmp_root, tmp_path):
    """`cmd_prune --execute` под `prune.temp_root()` песочницы.

    Удалён только `x`; для `z` напечатана строка «оставлен — есть .git»;
    `y`, `z`, `w`, ссылка `l` и её цель с файлом целы.

    Ловит мутацию: ссылка на старый каталог принята за сироту и удалена
    вместе с целью (`rmtree` по ссылке); каталог с `.git` удалён или о нём
    не напечатано; удалён каталог чужого префикса `artel-canary-w`.
    """
    temp = _safe_preamble()
    case = _layout(temp, tmp_path)

    out = capture(prune.cmd_prune, True)

    assert not os.path.lexists(case["x"]), f"сирота x не удалена\n{out}"
    for key in ("y", "z", "w"):
        assert case[key].is_dir(), f"{case[key].name} удалён\n{out}"
    assert case["l"].is_symlink(), f"ссылка удалена\n{out}"
    assert (case["target"] / "f.bin").exists(), f"цель ссылки тронута\n{out}"
    assert (case["z"] / ".git").exists()
    assert any("временный каталог artel-merge-carpentry-z" in line and GIT_LEFT in line
               for line in out.splitlines()), out


def test_ac4_command_threshold_is_one_day(initialized_tmp_root):
    """Порог `config.PRUNE_TEMP_MIN_AGE_SEC` закреплён командой.

    Под `prune.temp_root()` — `artel-pycache-two` с файлом двухсуточной
    давности и `artel-pycache-hour` с файлом часовой давности (время —
    `os.utime` от текущего времени теста). После `--execute` двухсуточный
    удалён, часовой цел.

    Ловит мутацию: команда берёт порог 90 дней (двухсуточный остаётся) или
    не берёт порога вовсе (часовой удаляется).
    """
    temp = _safe_preamble()
    now = time.time()
    two_days = _dir(temp / "artel-pycache-two", now - 2 * 86400)
    hour = _dir(temp / "artel-pycache-hour", now - 3600)

    out = capture(prune.cmd_prune, True)

    assert not os.path.lexists(two_days), f"двухсуточный каталог остался\n{out}"
    assert hour.is_dir(), f"часовой каталог удалён\n{out}"


def test_ac4_left_git_dir_does_not_cancel_nothing_to_clean(initialized_tmp_root):
    """Единственный старый `artel-merge-carpentry-*` с `.git` и пустые прочие виды.

    Вывод `cmd_prune` несёт «нечего убирать» и строку «оставлен — есть
    .git» этого каталога; каталог цел.

    Ловит мутацию: оставленный каталог с `.git` подавляет признак «нечего
    убирать» (как пары «оставлено» прежних видов) или его строка не
    печатается при пустых прочих видах.
    """
    temp = _safe_preamble()
    left = _dir(temp / "artel-merge-carpentry-only", 1000, files=(".git", "f.bin"))

    out = capture(prune.cmd_prune, True)

    assert "нечего убирать" in out, out
    assert any("временный каталог artel-merge-carpentry-only" in line and GIT_LEFT in line
               for line in out.splitlines()), out
    assert (left / ".git").exists() and (left / "f.bin").exists(), out
