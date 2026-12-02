"""AC-3: `prune` убирает старые логи канарейки, итоги полного прогона и копии `targets-*.yaml`.

Группа: разовый
Красен до реализации: функции prune.aged_files ещё нет — первая проверка каждого теста `assert hasattr(prune, "aged_files")` падает провалом утверждения до вызова команды.

Песочница — `initialized_tmp_root` (пути `config` во временном каталоге
теста, `cmd_init` исполнен). Второй строкой каждого теста — безопасная
форма преамбулы критериев: `prune.temp_root()` не равен системному
временному каталогу процесса, иначе тест останавливается до `--execute`.
"""
import os
import stat
import tempfile
import time
from pathlib import Path

import pytest

from orchestrator import acceptance, config, prune
from tests.sandbox import capture

DAY = 86400


def _safe_preamble() -> None:
    assert hasattr(prune, "aged_files"), "функции prune.aged_files ещё нет"
    assert Path(prune.temp_root()).resolve() != Path(tempfile.gettempdir()).resolve(), \
        "prune видит системный временный каталог — изоляция песочницы не подключена"


def _old() -> float:
    return time.time() - (config.LOG_RETENTION_DAYS + 30) * DAY


def _fresh() -> float:
    return time.time() - DAY


def _file(path: Path, mtime: float, mode: int = 0o600, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(mode)
    os.utime(path, (mtime, mtime))
    return path


def _link(path: Path, target: Path, mtime: float) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(target, path)
    os.utime(path, (mtime, mtime), follow_symlinks=False)
    return path


def _stamp(when: float) -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(when))


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def _all_files(root: Path) -> set:
    found = set()
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames + dirnames:
            path = Path(dirpath) / name
            if path.is_symlink() or path.is_file():
                found.add(path)
    return found


def test_ac3_plan_then_execute_removes_exactly_aged_files(initialized_tmp_root):
    """План, исполнение и повтор на трёх видах сразу.

    В `LOGS/canary` — старый и свежий файлы, подкаталог со старым файлом и
    ссылка со старой своей давностью на старый файл вне каталога; в
    каталоге итогов — старый и свежий файлы, старый скрытый `.x.tmp` и
    ссылка; в `LOGS` — старая копия `targets-*.yaml` и свежая с правами
    0644. План печатает имена старых файлов и строку сужения прав, диск не
    меняется. Исполнение удаляет ровно то, что отдаёт `prune.aged_files` на
    тех же каталогах и пороге (подкаталог, его файл и ссылки целы, `.x.tmp`
    удалён), старую копию `targets` удаляет, свежей сужает права до 0600.
    Повтор печатает «нечего убирать».

    Ловит мутацию: команда отбирает файлы мимо `aged_files` — рекурсия в
    подкаталог `canary` (его файл удалён), ссылка удалена или пропущен
    скрытый `.x.tmp` (множество удалённого расходится с `aged_files`);
    план удаляет или меняет права; сужение прав свежей копии не исполнено
    (права 0644 после `--execute`); новые виды не учтены признаком «нечего
    убирать» или повтор находит работу.
    """
    _safe_preamble()
    old, fresh = _old(), _fresh()
    canary = config.LOGS / "canary"
    results = acceptance.suite_results_dir()
    outside = initialized_tmp_root.root / "outside"
    outside_old = _file(outside / "target-old.txt", old)

    canary_old = _file(canary / "20200101T000000Z-run.log", old)
    canary_fresh = _file(canary / "fresh-run.log", fresh)
    canary_nested = _file(canary / "nested" / "deep-old.log", old)
    os.utime(canary / "nested", (old, old))
    canary_link = _link(canary / "old-link.log", outside_old, old)

    result_old = _file(results / "aaaa.json", old)
    result_fresh = _file(results / "bbbb.json", fresh)
    result_tmp = _file(results / ".x.tmp", old)
    result_link = _link(results / "link.json", outside_old, old)

    targets_old = _file(config.LOGS / f"targets-{_stamp(old)}.yaml", old)
    targets_fresh = _file(config.LOGS / f"targets-{_stamp(fresh)}.yaml", fresh,
                          mode=0o644)

    cutoff = time.time() - config.LOG_RETENTION_DAYS * DAY
    expected = set(prune.aged_files(canary, cutoff)) | set(prune.aged_files(results, cutoff))
    assert expected == {canary_old, result_old, result_tmp}, sorted(map(str, expected))

    before = _all_files(initialized_tmp_root.root)
    plan = capture(prune.cmd_prune)
    for path in (canary_old, result_old, result_tmp, targets_old):
        assert path.name in plan, f"план не называет {path.name}:\n{plan}"
    narrowing = [line for line in plan.splitlines()
                 if "права копии targets" in line and targets_fresh.name in line]
    assert narrowing and "0600" in narrowing[0], f"нет строки сужения прав:\n{plan}"
    assert _all_files(initialized_tmp_root.root) == before, "план изменил диск"
    assert _mode(targets_fresh) == 0o644, "план сузил права"

    out = capture(prune.cmd_prune, True)
    after = _all_files(initialized_tmp_root.root)
    removed_kinds = {path for path in before - after
                     if canary in path.parents or results in path.parents}
    assert removed_kinds == expected, f"удалено {sorted(map(str, removed_kinds))}\n{out}"
    for path in (canary_fresh, canary_nested, result_fresh, outside_old,
                 targets_fresh):
        assert path.exists(), f"{path} удалён\n{out}"
    for path in (canary_link, result_link):
        assert path.is_symlink(), f"ссылка {path} удалена\n{out}"
    assert not targets_old.exists(), f"старая копия targets не удалена\n{out}"
    assert _mode(targets_fresh) == 0o600, oct(_mode(targets_fresh))

    again = capture(prune.cmd_prune, True)
    assert "нечего убирать" in again, again


def _scenario_single(logs: Path, root: Path, old: float, fresh: float) -> dict:
    real = _file(logs / f"targets-{_stamp(old)}.yaml", old)
    return {"keep": [real], "gone": [], "unchanged": [real]}


def _scenario_link(logs: Path, root: Path, old: float, fresh: float) -> dict:
    real = _file(logs / f"targets-{_stamp(old)}.yaml", old)
    target = _file(root / "linked-target.yaml", old, mode=0o644)
    link = _link(logs / f"targets-{_stamp(fresh)}.yaml", target, fresh)
    return {"keep": [real, link, target], "gone": [], "unchanged": [real, target]}


def _scenario_other_form(logs: Path, root: Path, old: float, fresh: float) -> dict:
    real = _file(logs / f"targets-{_stamp(old)}.yaml", old)
    other = _file(logs / "targets-zzz.yaml", old, mode=0o644)
    return {"keep": [real, other], "gone": [], "unchanged": [real, other]}


def _scenario_numeric_suffix(logs: Path, root: Path, old: float, fresh: float) -> dict:
    stamp = _stamp(old)
    two = _file(logs / f"targets-{stamp}-2.yaml", old)
    ten = _file(logs / f"targets-{stamp}-10.yaml", old)
    return {"keep": [ten], "gone": [two], "unchanged": [ten]}


@pytest.mark.parametrize("scenario", [
    "единственная старая копия",
    "ссылка со свежим именем",
    "файл другой формы",
    "суффиксы -2 и -10",
])
def test_ac3_freshest_targets_copy_survives(initialized_tmp_root, scenario):
    """Выбор самой свежей копии `targets-*.yaml` — каждый случай в своей песочнице.

    Единственная старая копия остаётся. Старая копия и ссылка со свежим
    именем формы `targets-<метка>.yaml` на файл 0644: копия, ссылка и права
    цели прежние. Старая копия и обычный файл `targets-zzz.yaml`: оба
    прежние. Две старые копии одной метки с `-2` и `-10`: остаётся `-10`,
    `-2` удалена.

    Ловит мутацию: свежесть по сравнению имён строкой (`…Z-2.yaml`
    «свежее» `…Z-10.yaml` — удалена `-10`); ссылка или имя другой формы
    принято за самую свежую копию (настоящая копия удалена) или ссылка
    участвует в сужении прав (права цели сужены до 0600); самая свежая
    копия старше 90 дней удаляется.
    """
    _safe_preamble()
    build = {
        "единственная старая копия": _scenario_single,
        "ссылка со свежим именем": _scenario_link,
        "файл другой формы": _scenario_other_form,
        "суффиксы -2 и -10": _scenario_numeric_suffix,
    }[scenario]
    config.LOGS.mkdir(parents=True, exist_ok=True)
    case = build(config.LOGS, initialized_tmp_root.root, _old(), _fresh())
    snapshot = {path: (path.read_bytes(), _mode(path)) for path in case["unchanged"]}

    out = capture(prune.cmd_prune, True)

    for path in case["keep"]:
        assert os.path.lexists(path), f"{path.name} удалён\n{out}"
    for path in case["gone"]:
        assert not os.path.lexists(path), f"{path.name} не удалён\n{out}"
    for path, (data, mode) in snapshot.items():
        assert path.read_bytes() == data, f"{path.name} изменён"
        assert _mode(path) == mode, f"права {path.name}: {oct(_mode(path))}\n{out}"


def test_ac3_removal_failure_of_one_kind_is_reported_and_others_continue(initialized_tmp_root):
    """Сбой удаления в подкаталоге `canary` печатается и не останавливает уборку.

    Подкаталог `canary` каталога логов закрыт правами 0o500, в нём старые
    файлы; в каталоге итогов — старый файл, в `LOGS` — старая копия
    `targets` рядом со свежей. После `--execute` по каждому старому файлу
    `canary` есть строка «… не удалён: <ошибка>» с непустой ошибкой, старые
    файлы итогов и старая копия `targets` удалены. Права каталога
    возвращаются в самом тесте.

    Ловит мутацию: сбой удаления проглочен молча (строки «не удалён» нет)
    или прерывает уборку (исключение наружу либо старый файл итогов и
    старая копия `targets` не удалены).
    """
    _safe_preamble()
    old, fresh = _old(), _fresh()
    canary = config.LOGS / "canary"
    locked = [_file(canary / "a-old.log", old), _file(canary / "b-old.log", old)]
    result_old = _file(acceptance.suite_results_dir() / "cccc.json", old)
    targets_old = _file(config.LOGS / f"targets-{_stamp(old)}.yaml", old)
    _file(config.LOGS / f"targets-{_stamp(fresh)}.yaml", fresh)

    canary.chmod(0o500)
    try:
        out = capture(prune.cmd_prune, True)
    finally:
        canary.chmod(0o700)

    for path in locked:
        assert path.exists(), f"{path.name} удалён в закрытом каталоге"
        lines = [line for line in out.splitlines()
                 if path.name in line and "не удалён:" in line]
        assert lines, f"нет строки сбоя для {path.name}:\n{out}"
        assert lines[0].split("не удалён:", 1)[1].strip(), lines[0]
    assert not result_old.exists(), f"сбой canary остановил итоги:\n{out}"
    assert not targets_old.exists(), f"сбой canary остановил копии targets:\n{out}"
