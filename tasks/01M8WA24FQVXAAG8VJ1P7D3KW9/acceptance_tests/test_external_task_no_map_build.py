"""Задача внешнего проекта не строит карту пульта и не читает его HEAD: AC-9.

Группа: разовый
Красен до реализации: в базе нет `codebase_map.build_text` — первая строка теста `assert hasattr(...)` падает провалом проверки.

Песочница — `ExternalBriefSandbox` долгоживущего файла
`tests/test_01m5634e094qf7jx8hd3ksg4kn_external_brief.py`: пульт и учебный
внешний проект на настоящем git, карта пульта стухла относительно его HEAD.
Шпион `codebase_map.build_text` записывает вызовы и отдаёт настоящий текст;
шпион `subprocess.run` песочницы (`spy`) записывает вызовы git.

Валидировано временным стабом реализации: тест зелёный, стаб удалён.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _brief_map import sandbox  # noqa: E402
from scripts import codebase_map  # noqa: E402


@pytest.fixture
def external():
    """Экземпляр `ExternalBriefSandbox` после `setUp()`."""
    from tests.test_01m5634e094qf7jx8hd3ksg4kn_external_brief import (
        ExternalBriefSandbox)
    yield from sandbox(ExternalBriefSandbox)


def test_ac9_external_task_briefs_do_not_build_pult_map(external, monkeypatch):
    """Брифы четырёх ролей задачи внешнего проекта при стухшей карте пульта.

    Сценарий: учебный проект с `CLAUDE.md` в базовой ветке, карта пульта
    стухла по git. Брифы ролей developer, analyst, spec_auditor,
    test_author собираются без отказа; шпион `codebase_map.build_text` не
    зван ни разу; среди вызовов git нет `rev-parse HEAD` в корне пульта.
    Зерно песочницы печатается её `setUp` и входит в текст провала.

    Ловит мутацию: сборка карты в памяти (чтение HEAD пульта и
    `build_text`) стоит до развилки по проекту — шпион сборки зван, а в
    журнале `subprocess.run` есть `git -C <корень пульта> rev-parse HEAD`.
    """
    assert hasattr(codebase_map, "build_text"), "функции codebase_map.build_text ещё нет"
    from tests.test_01m5634e094qf7jx8hd3ksg4kn_external_brief import (
        ROLES, git_repo_of)
    real_build = codebase_map.build_text
    builds: list = []

    def build_spy(root, sha):
        builds.append((str(root), sha))
        return real_build(root, sha)

    external.prepare({"CLAUDE.md": external.conventions("CLAUDE.md")})
    monkeypatch.setattr(codebase_map, "build_text", build_spy)
    with external.spy():
        for role in ROLES:
            external.built_text(role, external.build(role))

    pult_root = str(external.root.resolve())
    head_reads = [argv for argv, cwd in external.calls
                  if argv and Path(argv[0]).name == "git"
                  and "rev-parse" in argv and "HEAD" in argv
                  and git_repo_of(argv, {"cwd": cwd}) == pult_root]
    assert builds == [], external.note(f"карта пульта строилась: {builds}")
    assert head_reads == [], external.note(f"HEAD пульта читался: {head_reads}")
