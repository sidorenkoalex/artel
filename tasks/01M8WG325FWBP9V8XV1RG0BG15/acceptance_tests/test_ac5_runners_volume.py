"""AC-5: `.artel/runners/` — только строка объёма, никогда не убирается.

Группа: разовый
Красен до реализации: функции prune.aged_files ещё нет — первая проверка каждого теста `assert hasattr(prune, "aged_files")` падает провалом утверждения до вызова команды.

Песочница — `initialized_tmp_root` (корень пульта — `config.ROOT` во
временном каталоге теста). Второй строкой — безопасная форма преамбулы
критериев: `prune.temp_root()` не равен системному временному каталогу
процесса.
"""
import os
import re
import tempfile
from pathlib import Path

from orchestrator import config, prune
from tests.sandbox import capture

LABEL = "каталог .artel/runners/"


def _safe_preamble() -> None:
    assert hasattr(prune, "aged_files"), "функции prune.aged_files ещё нет"
    assert Path(prune.temp_root()).resolve() != Path(tempfile.gettempdir()).resolve(), \
        "prune видит системный временный каталог — изоляция песочницы не подключена"


def _files(root: Path, sizes: dict) -> dict:
    root.mkdir(parents=True, exist_ok=True)
    made = {}
    for name, size in sizes.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"r" * size)
        made[path] = path.read_bytes()
    return made


def _runner_lines(out: str, name: str) -> list:
    return [line for line in out.splitlines() if f"{LABEL}{name}:" in line]


def test_ac5_runner_dir_is_reported_and_never_removed(initialized_tmp_root):
    """Строка объёма в плане и при исполнении, файлы целы, «нечего убирать» — раньше строки.

    В `.artel/runners/gh` — файлы (один во вложенном каталоге), прочих
    видов нет. И план, и `--execute` печатают строку «каталог
    .artel/runners/gh: … МиБ, самый свежий файл … — вне политики пульта,
    не убирается»; после `--execute` все файлы с прежними байтами; в выводе
    «нечего убирать» стоит раньше строки каталога.

    Ловит мутацию: каталог `.artel/runners` попал в удаляемые (`--execute`
    убрал файлы); строка объёма печатается только в одном режиме; строка
    каталога подавляет «нечего убирать» или печатается до него.
    """
    _safe_preamble()
    made = _files(config.ROOT / ".artel" / "runners" / "gh",
                  {"bin.dat": 4096, "work/log.txt": 100})

    for execute in (False, True):
        out = capture(prune.cmd_prune, execute)
        lines = _runner_lines(out, "gh")
        assert lines, f"нет строки объёма (execute={execute}):\n{out}"
        assert "МиБ" in lines[0] and "вне политики пульта, не убирается" in lines[0], lines[0]
        assert "нечего убирать" in out, out
        assert out.index("нечего убирать") < out.index(lines[0]), out

    for path, data in made.items():
        assert path.read_bytes() == data, f"{path} тронут после --execute"


def test_ac5_symlink_outside_root_is_not_followed(initialized_tmp_root, tmp_path):
    """Ссылка в `.artel/runners/` на каталог вне корня пульта не обходится.

    В `.artel/runners/` — ссылка `ext` на каталог во временном каталоге
    теста с файлом в 3 МиБ и рядом настоящий каталог `gh` с файлом в
    сотню байт. После `--execute`: строки по `ext` нет, строка `gh` — меньше
    1 МиБ (объём цели не учтён), цель и её файл целы.

    Ловит мутацию: подсчёт объёма обходит символическую ссылку на каталог
    вне пульта (строка по `ext` или 3 МиБ в чужой строке); ссылка удалена
    или удалена её цель.
    """
    _safe_preamble()
    runners = config.ROOT / ".artel" / "runners"
    _files(runners / "gh", {"small.txt": 100})
    target = _files(tmp_path / "outside-runner", {"big.dat": 3 * 1024 * 1024})
    os.symlink(tmp_path / "outside-runner", runners / "ext")

    out = capture(prune.cmd_prune, True)

    assert not _runner_lines(out, "ext"), out
    assert not any("ext" in line and "МиБ" in line for line in out.splitlines()), out
    gh = _runner_lines(out, "gh")
    assert gh, out
    size = re.search(r":\s*([0-9]+(?:[.,][0-9]+)?)\s*МиБ", gh[0])
    assert size, gh[0]
    assert float(size.group(1).replace(",", ".")) < 1, gh[0]
    assert (runners / "ext").is_symlink(), out
    for path, data in target.items():
        assert path.read_bytes() == data, f"цель ссылки тронута\n{out}"
