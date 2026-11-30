"""Восемь мест запуска раннера пульта отдают pytest окружение без секретных имён (AC-5).

Группа: долгоживущий
Красен до реализации: узел окружения `_pytest_env` отдаёт полную копию `os.environ`, и добавленные на время вызова секретные имена доходят до подменённого запуска pytest в каждом месте; функции `stack.is_secret_env_name` ещё нет.

Связка «место запуска — узел окружения — запуск процесса»: места те же,
что в существующем тесте неизменности прогона профиля `pult-pytest`
(`acceptance.run`, `acceptance.collect`, `acceptance.run_repeat`,
`acceptance.run_plank`, `acceptance.run_full_suite` без наблюдения, с
наблюдением и с записью в файл лога, сторона двустороннего прогона
`two_sided.run` на настоящем репозитории песочницы `real_git`), тем же
способом дойти до каждого. Запуск pytest читается из подменённого модуля
`subprocess` у `acceptance` и `two_sided`.

На время вызова в `os.environ` — те же переменные, что в AC-4: три
секретных имени разных частей перечня (хотя бы одно вне реестра
`targets.secret_env_names()`), случайная несекретная переменная, тройка
`GIT_CONFIG_*` и случайный `PYTHONPATH`. Ожидание (указание Оператора):
окружение места без служебных переменных места равно `os.environ` на время
вызова без секретных имён — правило берётся вызовом
`stack.is_secret_env_name` в самом тесте; добавленные секретные имена
сверх того сверяются литерально. Зерно печатается и входит в текст провала.

Провалидировано временным стабом реализации (удалён, не закоммичен): все
восемь мест зелёные.
"""
import os
import random
import string
import subprocess
from pathlib import Path
from types import MappingProxyType
from unittest import mock

import pytest

from orchestrator import acceptance, project_profile, stack, targets
from orchestrator.advance_gates import two_sided

pytestmark = pytest.mark.size("medium")

PARTS = ("TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIALS", "PAT")
WORD = 7
PLACES = ("acceptance.run", "acceptance.collect", "acceptance.run_repeat",
          "acceptance.run_plank", "run_full_suite без наблюдения",
          "run_full_suite с наблюдением", "run_full_suite в файл лога",
          "two_sided.run")
TWO_SIDED = PLACES[7]
LOGGED = PLACES[6]
OBSERVED = PLACES[5]
PS_ROW = "1 0 0.0 00:01 /bin/probe\n"

MODULE = '''import unittest


class ProbeTest(unittest.TestCase):
    def test_probe(self):
        self.assertTrue(True)
'''


class FakeProc:
    pid = 2_000_000_000
    returncode = 0
    stdout = stderr = stdin = None

    def __init__(self, argv):
        self.args = argv

    def communicate(self, input=None, timeout=None):
        return "1 passed in 0.01s", ""

    def wait(self, timeout=None):
        return 0

    def poll(self):
        return 0

    def kill(self):
        pass

    terminate = kill

    def send_signal(self, sig):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeSubprocess:
    """Замена модуля `subprocess` у `acceptance` и `two_sided`: вызовы
    pytest (`run` и `Popen`) запоминаются с окружением; прочие `run`
    (`/bin/ps`) — строка процесса."""

    PIPE = subprocess.PIPE
    STDOUT = subprocess.STDOUT
    DEVNULL = subprocess.DEVNULL
    TimeoutExpired = subprocess.TimeoutExpired
    SubprocessError = subprocess.SubprocessError
    CalledProcessError = subprocess.CalledProcessError
    CompletedProcess = subprocess.CompletedProcess

    def __init__(self):
        self.calls: list = []

    def remember(self, argv, kwargs) -> bool:
        argv = [str(a) for a in argv]
        if "pytest" not in argv:
            return False
        self.calls.append({"argv": argv, "env": dict(kwargs.get("env") or {})})
        return True

    def run(self, argv, **kwargs):
        if not self.remember(argv, kwargs):
            return subprocess.CompletedProcess(argv, 0, PS_ROW, "")
        return subprocess.CompletedProcess(argv, 0, "1 passed in 0.01s", "")

    def Popen(self, argv, **kwargs):
        self.remember(argv, kwargs)
        return FakeProc(argv)


def word(rng: random.Random, k: int = WORD) -> str:
    return "".join(rng.choices(string.ascii_uppercase, k=k))


def secret_name(rng: random.Random, part: str) -> str:
    pieces = ["ARTEL", word(rng)]
    pieces.insert(rng.randint(0, len(pieces)), part)
    return "_".join(pieces)


def added_env(rng: random.Random) -> tuple:
    """(секретные имена, все добавляемые переменные) — состав AC-4."""
    secrets = {secret_name(rng, p): word(rng, 16).lower()
               for p in rng.sample(PARTS, 3)}
    added = dict(secrets)
    added[f"ARTEL_PROBE_{word(rng)}"] = word(rng, 12).lower()
    added["GIT_CONFIG_COUNT"] = "1"
    added["GIT_CONFIG_KEY_0"] = f"artelprobe.k{word(rng).lower()}"
    added["GIT_CONFIG_VALUE_0"] = word(rng, 10).lower()
    added["PYTHONPATH"] = f"/{word(rng, 10).lower()}"
    return secrets, added


def prepare(sandbox, rng: random.Random) -> dict:
    """Модуль набора в репозитории песочницы, ветка стороны и её база."""
    module_rel = f"tests/test_probe_{word(rng).lower()}.py"
    module = sandbox.root / module_rel
    module.parent.mkdir(parents=True, exist_ok=True)
    module.write_text(MODULE, encoding="utf-8")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "набор артели")
    branch = f"probe-{word(rng).lower()}"
    sandbox.git("branch", branch)
    return {"module_rel": module_rel, "branch": branch,
            "base": sandbox.git("rev-parse", "HEAD").strip()}


def invoke(place: str, root: Path, case: dict, profile, scratch: Path):
    module = str(root / case["module_rel"])
    if place == "acceptance.run":
        return acceptance.run(scratch, cwd=root, extra=[module],
                              command=profile, file_times={})
    if place == "acceptance.collect":
        return acceptance.collect(scratch, cwd=root, extra=[module],
                                  command=profile)
    if place == "acceptance.run_repeat":
        return acceptance.run_repeat([module], root, command=profile)
    if place == "acceptance.run_plank":
        return acceptance.run_plank([module], root, profile=profile)
    if place == TWO_SIDED:
        method = two_sided.Method(case["module_rel"], case["module_rel"],
                                  "ProbeTest::test_probe", MODULE, MODULE)
        return two_sided.run(root, case["branch"], case["base"], [method],
                             profile=profile)
    kwargs = {"command": profile}
    if place == LOGGED:
        kwargs["log"] = scratch / "suite.log"
    if place == OBSERVED:
        with acceptance.observed_full_suite():
            return acceptance.run_full_suite(root, **kwargs)
    return acceptance.run_full_suite(root, **kwargs)


@pytest.mark.parametrize("place", PLACES)
def test_ac5_each_launch_place_passes_cleaned_env(real_git, tmp_path, place):
    """В каждом месте запуска окружение, переданное pytest, — окружение вызова без секретных имён плюс служебные переменные места.

    Профиль раннера пульта со случайной командой; в `os.environ` на время
    вызова — переменные состава AC-4. У каждого вызова pytest места:
    добавленных секретных имён нет; без `PYTHONPYCACHEPREFIX` (есть), без
    `PYTHONUNBUFFERED=1` у прогона в файл лога и без ключа
    `two_sided.REPORT_ENV` и каталога плагина в начале `PYTHONPATH` у
    стороны окружение равно окружению вызова без имён, которые правило
    признаёт секретными.

    Ловит мутацию: одно из мест запуска собирает окружение в обход узла
    (`dict(os.environ)` у этого места) — секретные имена доходят до
    pytest, случай этого места краснеет; место убирает секретные имена само,
    но теряет несекретную переменную или тройку git — равенство с
    ожиданием расходится.
    """
    seed =random.randrange(1 << 32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    where = f"{place}, зерно {seed}"
    case = prepare(real_git, rng)
    profile = project_profile.Profile(
        command=(f"/opt/{word(rng).lower()}/bin/python", "-m", "pytest"),
        long_lived_dir="tests", long_lived_name="test_<id>_<name>.py",
        weakening_scope=("tests/**",), mutation_claim_scope=("tests/**",),
        runner=targets.PROFILE_RUNNER_DEFAULT, workdir="",
        env=MappingProxyType({}))
    secrets, added = added_env(rng)
    fake = FakeSubprocess()
    with mock.patch.dict(os.environ, added), \
            mock.patch.object(acceptance, "subprocess", fake), \
            mock.patch.object(two_sided, "subprocess", fake):
        for name in ("PYTHONPYCACHEPREFIX", "PYTHONUNBUFFERED",
                     two_sided.REPORT_ENV):
            os.environ.pop(name, None)
        caller = dict(os.environ)
        invoke(place, real_git.root, case, profile, tmp_path)
    assert fake.calls, f"{where}: pytest не запускался"
    for call in fake.calls:
        env = dict(call["env"])
        assert sorted(set(secrets) & set(env)) == [], where
        expected = {k: v for k, v in caller.items()
                    if not stack.is_secret_env_name(k)}
        if place == LOGGED:
            expected["PYTHONUNBUFFERED"] = "1"
        assert "PYTHONPYCACHEPREFIX" in env, where
        env.pop("PYTHONPYCACHEPREFIX")
        if place == TWO_SIDED:
            assert two_sided.REPORT_ENV in env, where
            env.pop(two_sided.REPORT_ENV)
            plugin, sep, rest = env.get("PYTHONPATH", "").partition(os.pathsep)
            assert plugin and sep, f"{where}: {env.get('PYTHONPATH')!r}"
            env["PYTHONPATH"] = rest
        assert env == expected, where
