"""Процесс, загрузивший пакет тестов пульта, не несёт секретных переменных запуска; повторной очистки нет (AC-6–AC-8).

Группа: долгоживущий
Красен до реализации: в `tests/__init__.py` очистки ещё нет — секретные переменные запуска остаются у пробного теста, у его дочернего процесса и у свежего интерпретатора, импортировавшего пакет.

Связка «импорт пакета `tests` — окружение процесса — дочерние процессы»:
свойство видно только в свежем процессе. Зеркало корня репозитория во
временном каталоге — по образцу `tests/test_fixtures_plugin_conditional.py`:
ссылки на `orchestrator`, `scripts`, `pyproject.toml`, на
`tests/__init__.py`, `tests/sandbox.py` и (кроме варианта без модуля общих
фикстур) `tests/fixtures.py`; корневой `conftest.py` — копией текста.
Окружение запуска — окружение процесса теста плюс случайные переменные с
секретными именами (части перечня и последняя часть `KEY`), несекретная
метка `ARTEL_PROBE_<случайно>` и тройка `GIT_CONFIG_COUNT`/
`GIT_CONFIG_KEY_0`/`GIT_CONFIG_VALUE_0`; `ARTEL_ROLE` снят — сторож
корневого `conftest.py` отказал бы рабочему процессу xdist в шаге роли.
Каждый процесс — в своей группе, с пределом времени; по пределу снимается
вся группа. Пробные тесты пишут в файл только имена переменных, не значения.
Зерно печатается и входит в текст провала.

Провалидировано временным стабом реализации (очистка кодом уровня модуля в
конце `tests/__init__.py`; удалён, не закоммичен): все тесты файла зелёные.
"""
import json
import os
import random
import signal
import string
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.size("large")

CODE_ROOT = Path(__file__).resolve().parents[1]
CHILD_TIMEOUT_SEC = 100
OUT_VAR = "ARTEL_PROBE_OUT"
SET_VAR = "ARTEL_PROBE_SET_NAME"
PARTS = ("TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIALS", "PAT")
WORD = 7

# Пробный тест AC-6: имена окружения теста и дочернего процесса,
# запущенного наследованием и не загружающего пакет тестов.
PROBE_AC6 = '''import json, os, subprocess, sys

CHILD = "import json, os, sys; sys.stdout.write(json.dumps(sorted(os.environ)))"


def record(tag):
    child = subprocess.run([sys.executable, "-c", CHILD], capture_output=True,
                           text=True, timeout=60)
    data = {"test": sorted(os.environ), "child": json.loads(child.stdout),
            "worker": os.environ.get("PYTEST_XDIST_WORKER", "")}
    with open(os.environ["ARTEL_PROBE_OUT"] + "." + tag, "w") as fh:
        json.dump(data, fh)


def test_probe_one():
    record("one")


def test_probe_two():
    record("two")
'''

# Первый пробный тест AC-7: поздний первый импорт `tests/sandbox.py` внутри
# подмены окружения, возвращающей его к снимку на выходе.
PROBE_AC7_SANDBOX = '''import json, os, subprocess, sys
from unittest import mock

PLAIN = "import json, os, sys; sys.stdout.write(json.dumps(sorted(os.environ)))"
PKG = ("import json, os, sys; import tests; "
       "sys.stdout.write(json.dumps(sorted(os.environ)))")


def names(code):
    child = subprocess.run([sys.executable, "-c", code], capture_output=True,
                           text=True, timeout=60)
    return json.loads(child.stdout)


def test_probe_sandbox():
    name = os.environ["ARTEL_PROBE_SET_NAME"]
    rec = {}
    with mock.patch.dict(os.environ):
        os.environ[name] = os.urandom(8).hex()
        rec["sandbox_before"] = "tests.sandbox" in sys.modules
        import tests.sandbox  # noqa: F401
        rec["after_import"] = name in os.environ
        rec["plain"] = names(PLAIN)
        rec["pkg"] = names(PKG)
    rec["after_exit"] = sorted(os.environ)
    with open(os.environ["ARTEL_PROBE_OUT"] + ".sandbox", "w") as fh:
        json.dump(rec, fh)
'''

# Второй пробный тест AC-7: переменная с секретным именем выставлена до
# подготовки фикстур — на уровне модуля пробного файла (при сборке), — и
# ещё одна в теле теста; фикстура — из модуля общих фикстур.
PROBE_AC7_FIXTURE = '''import json, os

COLLECT_NAME = os.environ["ARTEL_PROBE_SET_NAME"] + "_COLLECT"
os.environ[COLLECT_NAME] = os.urandom(8).hex()


def test_probe_fixture(tmp_dir):
    rec = {"collect_at_start": COLLECT_NAME in os.environ,
           "fixture": type(tmp_dir).__name__}
    body = os.environ["ARTEL_PROBE_SET_NAME"]
    os.environ[body] = os.urandom(8).hex()
    (tmp_dir.tdir / "probe.txt").write_text("probe", encoding="utf-8")
    rec["collect_at_end"] = COLLECT_NAME in os.environ
    rec["body_at_end"] = body in os.environ
    rec["env"] = sorted(os.environ)
    with open(os.environ["ARTEL_PROBE_OUT"] + ".fixture", "w") as fh:
        json.dump(rec, fh)
'''

# Свежий интерпретатор AC-8: импорт модуля, имена окружения и загруженные
# модули пакета — в файл из первого аргумента.
IMPORT_PROBE = '''import importlib, json, os, sys

importlib.import_module(sys.argv[2])
with open(sys.argv[1], "w") as fh:
    json.dump({"env": sorted(os.environ),
               "sandbox": "tests.sandbox" in sys.modules,
               "fixtures": "tests.fixtures" in sys.modules}, fh)
'''


def word(rng: random.Random, k: int = WORD) -> str:
    return "".join(rng.choices(string.ascii_uppercase, k=k))


def seeded() -> tuple:
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    return seed, random.Random(seed)


def run_group(argv, *, cwd, env, timeout=CHILD_TIMEOUT_SEC) -> tuple:
    """(код, вывод) процесса в своей группе; по пределу — снять группу."""
    proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        return None, out
    return proc.returncode, out


def build_mirror(root: Path, with_fixtures: bool = True) -> Path:
    for name in ("orchestrator", "scripts", "pyproject.toml"):
        os.symlink(CODE_ROOT / name, root / name)
    (root / "conftest.py").write_text(
        (CODE_ROOT / "conftest.py").read_text(encoding="utf-8"),
        encoding="utf-8")
    (root / "tests").mkdir()
    entries = ["__init__.py", "sandbox.py"] + (["fixtures.py"] if with_fixtures else [])
    for entry in entries:
        os.symlink(CODE_ROOT / "tests" / entry, root / "tests" / entry)
    return root


def launch_env(rng: random.Random, out: Path) -> tuple:
    """(секретные имена запуска, несекретные имена-образцы, окружение)."""
    secrets = {f"ARTEL_{word(rng)}_{p}": word(rng, 16).lower()
               for p in rng.sample(PARTS, 3)}
    secrets[f"ARTEL_{word(rng)}_API_KEY"] = word(rng, 16).lower()
    plain = {f"ARTEL_PROBE_{word(rng)}": word(rng, 12).lower(),
             "GIT_CONFIG_COUNT": "1",
             "GIT_CONFIG_KEY_0": f"artelprobe.k{word(rng).lower()}",
             "GIT_CONFIG_VALUE_0": word(rng, 10).lower()}
    env = dict(os.environ)
    env.pop("ARTEL_ROLE", None)
    env.update(secrets)
    env.update(plain)
    env[OUT_VAR] = str(out)
    return set(secrets), set(plain), env


def pytest_argv(probe: str, workers: bool) -> list:
    argv = [sys.executable, "-m", "pytest", f"tests/{probe}",
            "-p", "no:cacheprovider", "-p", "timeout", "-o", "timeout=120"]
    return argv + (["-n", "2", "-p", "xdist"] if workers else [])


@pytest.mark.parametrize("workers,with_fixtures", [
    (False, True), (True, True), (False, False)])
def test_ac6_suite_process_and_children_lack_launch_secrets(tmp_path, workers,
                                                            with_fixtures):
    """Свежий pytest в зеркале: у пробного теста и его дочернего процесса нет секретных имён запуска, метка и тройка git есть.

    Варианты: один процесс; два рабочих процесса xdist (тесты идут в
    рабочих, поле `worker` непусто); зеркало без `tests/fixtures.py`.
    Пробный тест пишет имена своего окружения и окружения дочернего
    процесса `python -c`, запущенного наследованием (пакет тестов не
    загружает).

    Ловит мутацию: очистка не подключена к импорту пакета тестов (секреты у
    теста); очистка привязана к модулю общих фикстур (вариант без модуля —
    секреты у теста); очищается копия окружения, а не `os.environ`
    (секреты у дочернего процесса); очистка исполняется после запуска
    рабочих процессов (секреты у теста в рабочем); правило стирает
    `GIT_CONFIG_KEY_0` (тройки git нет).
    """
    seed, rng = seeded()
    where = f"workers={workers}, fixtures={with_fixtures}, зерно {seed}"
    (tmp_path / "mirror").mkdir()
    mirror = build_mirror(tmp_path / "mirror", with_fixtures)
    (mirror / "tests" / "test_probe.py").write_text(PROBE_AC6, encoding="utf-8")
    out = tmp_path / "names"
    secrets, plain, env = launch_env(rng, out)
    code, output = run_group(pytest_argv("test_probe.py", workers),
                             cwd=mirror, env=env)
    assert code == 0, f"{where}: {output}"
    for tag in ("one", "two"):
        data = json.loads(Path(f"{out}.{tag}").read_text(encoding="utf-8"))
        if workers:
            assert data["worker"], f"{where}: {tag} не в рабочем процессе"
        for side in ("test", "child"):
            have = set(data[side])
            assert sorted(secrets & have) == [], f"{where}: {tag}/{side}"
            assert sorted(plain - have) == [], f"{where}: {tag}/{side}"


def test_ac7_late_sandbox_import_keeps_test_variable(tmp_path):
    """Поздний первый импорт `tests/sandbox.py` не стирает переменную теста; выход из подмены не возвращает секреты запуска.

    Свежий pytest в зеркале гоняет только первый пробный тест: внутри
    `mock.patch.dict(os.environ)` он выставляет переменную со случайным
    секретным именем, видит, что `tests.sandbox` ещё не загружен,
    импортирует его; после импорта переменная на месте, дочерний процесс
    без пакета тестов её видит, дочерний процесс с `import tests` — нет;
    после выхода из подмены секретных имён запуска в окружении нет.

    Ловит мутацию: очистка стоит ещё и в `tests/sandbox.py` (переменная
    пропала после импорта); очистка исполняется при каждом запуске процесса
    (дочерний без пакета её не видит); очистка выполнена внутри подмены —
    при импорте помощника — и выход из подмены возвращает секреты запуска;
    пакет не чистит окружение (дочерний с `import tests` видит переменную).
    """
    seed, rng = seeded()
    where = f"зерно {seed}"
    (tmp_path / "mirror").mkdir()
    mirror = build_mirror(tmp_path / "mirror")
    (mirror / "tests" / "test_probe_sandbox.py").write_text(
        PROBE_AC7_SANDBOX, encoding="utf-8")
    out = tmp_path / "names"
    secrets, _, env = launch_env(rng, out)
    name = f"ARTEL_{word(rng)}_TOKEN"
    env[SET_VAR] = name
    code, output = run_group(pytest_argv("test_probe_sandbox.py", False),
                             cwd=mirror, env=env)
    assert code == 0, f"{where}: {output}"
    rec = json.loads(Path(f"{out}.sandbox").read_text(encoding="utf-8"))
    assert rec["sandbox_before"] is False, where
    assert rec["after_import"] is True, where
    assert name in rec["plain"], where
    assert name not in rec["pkg"], where
    assert sorted(secrets & set(rec["after_exit"])) == [], where


def test_ac7_test_variables_survive_fixture_setup(tmp_path):
    """Переменная с секретным именем, выставленная до подготовки фикстуры общих фикстур и в теле теста, на месте до конца теста.

    Свежий pytest в зеркале гоняет только второй пробный тест: модуль
    пробного файла при сборке выставляет переменную `<имя>_COLLECT`, тест
    берёт фикстуру `tmp_dir` (модуль общих фикстур, песочница
    `tests/sandbox.py`) и в теле выставляет ещё одну; в начале тела (после
    подготовки фикстуры и песочницы) и в конце обе на месте, секретных
    имён запуска нет.

    Ловит мутацию: очистка исполняется перед каждым тестом или при
    подготовке фикстуры (`pytest_runtest_setup`, автофикстура, `setUp`
    песочницы) — переменной сборки в начале тела нет; очистка в общем
    помощнике или фикстуре стирает переменную теста.
    """
    seed, rng = seeded()
    where = f"зерно {seed}"
    (tmp_path / "mirror").mkdir()
    mirror = build_mirror(tmp_path / "mirror")
    (mirror / "tests" / "test_probe_fixture.py").write_text(
        PROBE_AC7_FIXTURE, encoding="utf-8")
    out = tmp_path / "names"
    secrets, _, env = launch_env(rng, out)
    env[SET_VAR] = f"ARTEL_{word(rng)}_PASSWORD"
    code, output = run_group(pytest_argv("test_probe_fixture.py", False),
                             cwd=mirror, env=env)
    assert code == 0, f"{where}: {output}"
    rec = json.loads(Path(f"{out}.fixture").read_text(encoding="utf-8"))
    assert rec["fixture"] == "TmpDirTest", where
    assert rec["collect_at_start"] is True, where
    assert rec["collect_at_end"] is True, where
    assert rec["body_at_end"] is True, where
    assert sorted(secrets & set(rec["env"])) == [], where


@pytest.mark.parametrize("module,sandbox_loaded,fixtures_loaded", [
    ("tests", False, False),
    ("tests.fixtures", False, None),
    ("tests.sandbox", None, None),
])
def test_ac8_fresh_interpreter_import_cleans(tmp_path, module, sandbox_loaded,
                                             fixtures_loaded):
    """Свежий интерпретатор без pytest в корне зеркала: после импорта модуля пакета секретных имён запуска нет, лишние модули не загружены.

    Импорт только `tests` — секретов нет, `tests.sandbox` и
    `tests.fixtures` не загружены; только `tests.fixtures` — секретов нет,
    `tests.sandbox` не загружен; `tests.sandbox` — секретов нет. `None` в
    случае — загрузка модуля не проверяется.

    Ловит мутацию: очистка стоит в общем помощнике `tests/sandbox.py`, а не
    в пакете (процессы «только `tests`» и «только `tests.fixtures`» несут
    секреты); пакет получил очистку импортом общего помощника (в процессе
    «только `tests`» загружен `tests.sandbox`).
    """
    seed, rng = seeded()
    where = f"{module}, зерно {seed}"
    (tmp_path / "mirror").mkdir()
    mirror = build_mirror(tmp_path / "mirror")
    out = tmp_path / "import.json"
    secrets, plain, env = launch_env(rng, tmp_path / "unused")
    code, output = run_group([sys.executable, "-c", IMPORT_PROBE, str(out), module],
                             cwd=mirror, env=env)
    assert code == 0, f"{where}: {output}"
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert sorted(secrets & set(rec["env"])) == [], where
    assert sorted(plain - set(rec["env"])) == [], where
    if sandbox_loaded is not None:
        assert rec["sandbox"] is sandbox_loaded, where
    if fixtures_loaded is not None:
        assert rec["fixtures"] is fixtures_loaded, where
