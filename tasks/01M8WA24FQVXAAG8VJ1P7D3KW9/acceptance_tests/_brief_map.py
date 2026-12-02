"""Общий код планки: песочница-переходник и песочница брифа без настоящего git.

`sandbox(cls)` — то же, что переходник `tests/fixtures.py`: экземпляр
класса песочницы после `setUp()`, уборка — действиями `addCleanup` в
обратном порядке. Нужен для песочниц, у которых нет общей фикстуры
(`BriefStaleMapSandbox`, `ExternalBriefSandbox`).

`seed_unit_pult(root)` — главная копия пульта в каталоге песочницы
`TmpRootTest` (подменённый `config.ROOT`): закоммиченная карта
`COMMITTED_MAP`, модуль `orchestrator/m0.py`, конвенции и SPEC задачи
`T001` на диске.
"""
import subprocess

from orchestrator import store
from tests.sandbox import strip_dash_c

TASK = "T001"
MAP_REL = "docs/codebase-map.md"
STALE_NOTE = "КАРТА НЕАКТУАЛЬНА"
COMMITTED_SHA = "aaaa000011112222333344445555666677778888"
COMMITTED_MAP = (f"---\nbuilt_at_sha: {COMMITTED_SHA}\n---\n\n"
                 "# Codebase-map пульта\n\nзакоммиченная карта песочницы\n")
STALE_PATH = "orchestrator/m0.py"


def sandbox(cls):
    obj = cls()
    try:
        obj.setUp()
    except BaseException:
        run_cleanups(obj)
        raise
    yield obj
    errors = run_cleanups(obj)
    if errors:
        raise RuntimeError(f"уборка песочницы {cls.__name__} упала: {errors!r}")


def run_cleanups(obj) -> list:
    errors = []
    while obj._cleanups:
        function, args, kwargs = obj._cleanups.pop()
        try:
            function(*args, **kwargs)
        except Exception as exc:
            errors.append(exc)
    return errors


def seed_unit_pult(root) -> None:
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / MAP_REL).write_text(COMMITTED_MAP, encoding="utf-8")
    (root / "orchestrator").mkdir(parents=True, exist_ok=True)
    (root / "orchestrator" / "m0.py").write_text(
        '"""Модуль песочницы."""\n\n\ndef act():\n    return 1\n',
        encoding="utf-8")
    (root / "CLAUDE.md").write_text("# Конвенции проекта\n", encoding="utf-8")
    # Каталог задач песочницы: `TmpRootTest` подменяет `config.TASKS` на
    # `root / "tasks"` — документ песочничной задачи T001 кладётся туда
    # от временного корня, не от корня пульта.
    sandbox_task = root / "tasks" / TASK
    sandbox_task.mkdir(parents=True, exist_ok=True)
    (sandbox_task / "SPEC.md").write_text(
        "# SPEC\n\nМаркер-текста-SPEC.\n", encoding="utf-8")
    store.create_schema(store.db())


def recording_git(responses: dict, calls: list):
    """Заглушка `gitcmd.git`: подкоманда ищется в `responses` и отвечает
    `(код, stdout, stderr)`, прочее — пустой успех; каждый вызов (без `-C`)
    дописывается в `calls`. `responses` можно менять между вызовами."""
    def fake(*args: str) -> subprocess.CompletedProcess:
        args = strip_dash_c(args)
        calls.append(tuple(args))
        if args and args[0] in responses:
            rc, out, err = responses[args[0]]
            return subprocess.CompletedProcess(list(args), rc, out, err)
        return subprocess.CompletedProcess(list(args), 0, "", "")
    return fake


def map_alerts(conn) -> list:
    """(source, message) алертов `brief.codebase_map`."""
    return [(r["source"], r["message"] or "") for r in conn.execute(
        "SELECT source, message FROM alerts") if r["source"] == "brief.codebase_map"]
