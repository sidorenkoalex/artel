"""AC-2: копия шаблона снимает запуски git подготовки до `cmd_new`.

Группа: разовый

Красен до реализации: помощника `tests/test_git_fixation.py::_pult_stand_template` ещё нет — первая проверка `assert hasattr(test_git_fixation, "_pult_stand_template")` падает провалом проверки.

Запуски процессов считаются подменой `subprocess.Popen._execute_child`
(`_stand.count_launches`); граница «до вызова `cmd_new`» — число
запусков на входе в `catalog.cmd_new`, подменённый обёрткой, которая
зовёт исходную функцию. Абсолютные числа прежнего пути не утверждаются.
Провалидировано временным стабом реализации (снят): тест зелёный.
"""
import collections
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _stand  # noqa: E402
from _stand import sandbox, test_git_fixation  # noqa: E402
from orchestrator import catalog  # noqa: E402

FORBIDDEN = {"init", "config", "add", "commit"}


def measured(templates: bool) -> tuple:
    """(запуски до `cmd_new`, запуски внутри `cmd_new`) подготовки
    `RealPultGitTest` копией шаблона либо внутри `no_stand_templates()`."""
    cls = _stand.sandbox_class("RealPultGitTest")
    original = catalog.cmd_new
    marks = {}
    sb = cls()
    try:
        with _stand.count_launches() as launches:
            def cmd_new(*args, **kwargs):
                marks["in"] = len(launches)
                try:
                    return original(*args, **kwargs)
                finally:
                    marks["out"] = len(launches)

            with mock.patch.object(catalog, "cmd_new", cmd_new), \
                    mock.patch.object(_stand.idgen, "new_task_id",
                                      lambda: _stand.TASK_LITERAL):
                if templates:
                    sb.setUp()
                else:
                    with sandbox.no_stand_templates():
                        sb.setUp()
            assert "in" in marks and "out" in marks, "cmd_new не вызван"
            return (list(launches[:marks["in"]]),
                    list(launches[marks["in"]:marks["out"]]))
    finally:
        sb.doCleanups()


def subcommands(launches: list) -> list:
    return [_stand.subcommand(argv) for argv in launches if _stand.is_git(argv)]


def test_ac2_template_copy_launches_at_most_three_git():
    """После прогрева подготовка до `cmd_new` запускает git не больше трёх раз.

    Сценарий: прогревающая подготовка `RealPultGitTest` в своей песочнице
    (шаблон построен, песочница убрана); следующая подготовка до
    `cmd_new` — не больше трёх запусков git, ни одного `init`/`config`/
    `add`/`commit`, процессов кроме git — ноль. Та же подготовка внутри
    `no_stand_templates()` даёт больше запусков git до `cmd_new`, среди
    них все четыре подкоманды; запуски git внутри `cmd_new` у обоих путей
    совпадают числом и подкомандами.

    Ловит мутацию: шаблона нет или ключ никогда не совпадает — подготовка
    снова зовёт `git init`…`git commit`, запусков до `cmd_new` больше трёх.
    Ловит мутацию: шаблон взят, но шаги `git init`…`git commit` остались —
    среди запусков до `cmd_new` есть `init`/`config`/`add`/`commit`.
    """
    _stand.assert_presence()
    cls = _stand.sandbox_class("RealPultGitTest")
    with _stand.built(cls):
        pass
    assert test_git_fixation._pult_stand_template() is not None, (
        "шаблон не построен после прогревающей подготовки")

    before, inside = measured(templates=True)
    git_before = subcommands(before)
    others = [argv for argv in before if not _stand.is_git(argv)]
    assert len(git_before) <= 3, f"запуски git до cmd_new: {git_before}"
    assert not FORBIDDEN & set(git_before), f"подкоманды: {git_before}"
    assert others == [], f"процессы кроме git до cmd_new: {others}"

    old_before, old_inside = measured(templates=False)
    old_git_before = subcommands(old_before)
    assert len(old_git_before) > len(git_before), (
        f"прежний путь: {old_git_before}; копия: {git_before}")
    assert FORBIDDEN <= set(old_git_before), (
        f"прежний путь без init/config/add/commit: {old_git_before}")
    assert (collections.Counter(subcommands(inside))
            == collections.Counter(subcommands(old_inside))), (
        f"cmd_new: копия {subcommands(inside)}; "
        f"прежний путь {subcommands(old_inside)}")
