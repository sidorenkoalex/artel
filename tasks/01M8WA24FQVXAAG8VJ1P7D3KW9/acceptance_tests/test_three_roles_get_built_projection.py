"""Брифы трёх ролей при стухшей карте несут проекцию построенного в памяти текста: AC-8.

Группа: разовый
Красен до реализации: в базе нет `codebase_map.build_text` — первая строка теста `assert hasattr(...)` падает провалом проверки (а без неё база запускает отсутствующий в песочнице генератор `scripts/codebase_map.py`, получает ненулевой код и отдаёт закоммиченную карту с пометкой «КАРТА НЕАКТУАЛЬНА»).

Песочница — `RealGitSandbox` (общая фикстура `real_git`): настоящий git в
корне песочницы, он же `config.ROOT` главной копии. Модуль
`orchestrator/m0.py` закоммичен, затем закоммичена карта с его
`built_at_sha`, затем модуль изменён и закоммичен — карта стухла по git, а
построенный от HEAD текст по содержимому отличается от закоммиченного.
SPEC задачи читается с диска (`disk_backed_show`), git остальных вызовов —
настоящий; шпион `subprocess.run` пропускает вызовы к настоящему
`subprocess.run` и записывает их.

Валидировано временным стабом реализации: тест зелёный, стаб удалён.
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _brief_map import MAP_REL, STALE_NOTE, TASK  # noqa: E402
from orchestrator import brief, config, gitcmd, store  # noqa: E402
from scripts import codebase_map  # noqa: E402
from tests.sandbox import disk_backed_ls_tree_files, disk_backed_show  # noqa: E402

BUILDERS = ("developer_brief", "spec_auditor_brief", "analyst_map_component")


@pytest.fixture
def stale_pult(real_git, monkeypatch):
    """Главная копия пульта на настоящем git со стухшей картой."""
    root = real_git.root
    module = root / "orchestrator" / "m0.py"
    module.parent.mkdir(parents=True, exist_ok=True)
    module.write_text('"""Модуль песочницы."""\n\n\ndef act():\n    return 1\n',
                      encoding="utf-8")
    real_git.git("add", "orchestrator/m0.py")
    real_git.git("commit", "-q", "-m", "модуль")
    old = real_git.git("rev-parse", "HEAD").strip()
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / MAP_REL).write_text(
        f"---\nbuilt_at_sha: {old}\n---\n\n# Codebase-map пульта\n\n"
        "## orchestrator/m0.py\n\n**Назначение:** прежнее назначение.\n\n"
        "**Публичные функции:**\n- `act`\n\n**Импортирует:** —\n\n"
        "**Импортируется:** —\n", encoding="utf-8")
    (root / "CLAUDE.md").write_text("# Конвенции проекта\n", encoding="utf-8")
    real_git.git("add", MAP_REL, "CLAUDE.md")
    real_git.git("commit", "-q", "-m", "карта")
    module.write_text('"""Модуль песочницы, новое назначение."""\n\n\n'
                      "def act():\n    return 1\n\n\ndef rest():\n    return 2\n",
                      encoding="utf-8")
    real_git.git("add", "orchestrator/m0.py")
    real_git.git("commit", "-q", "-m", "правка модуля после карты")
    sandbox_task = root / "tasks" / TASK
    sandbox_task.mkdir(parents=True, exist_ok=True)
    for name in ("SPEC.md", "TZ.md"):
        (sandbox_task / name).write_text(
            f"# {name}\n\nМаркер-текста-{name}.\n", encoding="utf-8")
    store.create_schema(store.db())
    monkeypatch.setattr(gitcmd, "show", disk_backed_show)
    monkeypatch.setattr(gitcmd, "ls_tree_files", disk_backed_ls_tree_files)
    return real_git


def test_ac8_three_roles_get_projection_of_the_built_text(stale_pult, monkeypatch):
    """Разработчик, аудитор SPEC и аналитик получают проекцию построенной карты без пометки.

    Сценарий: карта стухла по git, построенный от корня песочницы и её HEAD
    текст отличается от закоммиченного по содержимому без `built_at_sha`.
    Брифы `developer_brief`, `spec_auditor_brief`, `analyst_map_component`
    одной задачи несут `project_for_brief(build_text(config.ROOT, HEAD))`,
    не несут проекции закоммиченной карты и пометки «КАРТА НЕАКТУАЛЬНА»;
    за всю сборку `subprocess.run` не зван с `scripts/codebase_map.py` в
    аргументах, среди вызовов git нет `checkout`; `git status --porcelain`
    и байты карты в рабочем дереве до и после равны.

    Ловит мутацию: роль идёт старым путём — генератор запущен дочерним
    процессом (вызов с `scripts/codebase_map.py`) или карта записана и
    откатана `git checkout --`; роль получает проекцию закоммиченной
    стухшей карты вместо построенной; одна из трёх ролей берёт карту мимо
    сборки в памяти.
    """
    assert hasattr(codebase_map, "build_text"), "функции codebase_map.build_text ещё нет"
    assert hasattr(codebase_map, "content_without_sha"), \
        "функции codebase_map.content_without_sha ещё нет"
    assert hasattr(brief, "reset_map_build_cache"), "функции brief.reset_map_build_cache ещё нет"
    brief.reset_map_build_cache()
    root = config.ROOT
    head = stale_pult.git("rev-parse", "HEAD").strip()
    committed = (root / MAP_REL).read_text(encoding="utf-8")
    built = codebase_map.build_text(root, head)
    assert (codebase_map.content_without_sha(built)
            != codebase_map.content_without_sha(committed)), \
        "песочница: построенная карта совпала с закоммиченной по содержимому"
    # Граница компонента брифа снимает хвостовые переводы строк тела.
    expected = codebase_map.project_for_brief(built).rstrip("\n")
    stale_projection = codebase_map.project_for_brief(committed).rstrip("\n")
    status_before = stale_pult.git("status", "--porcelain")
    map_before = (root / MAP_REL).read_bytes()

    real_run = subprocess.run
    runs: list = []

    def run_spy(cmd, *args, **kwargs):
        runs.append([str(part) for part in cmd] if isinstance(cmd, (list, tuple))
                    else [str(cmd)])
        return real_run(cmd, *args, **kwargs)

    texts = {}
    with monkeypatch.context() as patched:
        patched.setattr(subprocess, "run", run_spy)
        conn = store.db()
        for builder in BUILDERS:
            texts[builder] = getattr(brief, builder)(conn, TASK)

    for builder, text in texts.items():
        assert expected in text, f"{builder}: нет проекции построенной карты:\n{text}"
        assert stale_projection not in text, f"{builder}: проекция закоммиченной карты"
        assert STALE_NOTE not in text, f"{builder}: пометка стухлости:\n{text}"
    regen = [argv for argv in runs if any("codebase_map.py" in p for p in argv)]
    checkouts = [argv for argv in runs
                 if argv and Path(argv[0]).name == "git" and "checkout" in argv]
    assert regen == [], f"генератор запущен процессом: {regen}"
    assert checkouts == [], f"git checkout вызван: {checkouts}"
    assert stale_pult.git("status", "--porcelain") == status_before
    assert (root / MAP_REL).read_bytes() == map_before
