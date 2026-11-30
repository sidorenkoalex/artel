"""Правило «секретное имя переменной окружения» и узел окружения прогона раннера пульта (AC-1–AC-4).

Группа: долгоживущий
Красен до реализации: функции `stack.is_secret_env_name` ещё нет — обращение к атрибуту падает `AttributeError`, а `acceptance.place_env` отдаёт полную копию `os.environ` вместе с секретными именами.

Правило проверяется на самой функции (литералы критериев, реестр имён
секретов пульта и случайные имена — зерно печатается и входит в текст
провала). Узел — `with acceptance.place_env(command) as env:` без каталога
прогона: на время вызова в `os.environ` добавлены секретные имена,
случайная несекретная переменная и тройка `GIT_CONFIG_*`; ожидание — то же
окружение процесса без добавленных секретных имён.

Провалидировано временным стабом реализации (удалён, не закоммичен): все
тесты файла зелёные.
"""
import os
import random
import string
from types import MappingProxyType
from unittest import mock

import pytest

from orchestrator import acceptance, project_profile, stack, targets

pytestmark = pytest.mark.size("small")

# Части перечня критерия AC-4 (указание Оператора: каждая — отдельным случаем).
PARTS = ("TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIALS", "PAT")
# Длина случайной части имени: ни одна часть перечня и `KEY` не длины 7,
# случайная часть с ними не совпадёт.
WORD = 7


def word(rng: random.Random, k: int = WORD) -> str:
    return "".join(rng.choices(string.ascii_uppercase, k=k))


def seeded() -> tuple:
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    return seed, random.Random(seed)


def mixed_case(rng: random.Random, name: str) -> str:
    return "".join(c.lower() if rng.random() < 0.5 else c.upper() for c in name)


def secret_name(rng: random.Random, part: str) -> str:
    """Случайное имя, где `part` — часть в случайном месте имени."""
    pieces = ["ARTEL"] + [word(rng) for _ in range(rng.randint(0, 2))]
    pieces.insert(rng.randint(0, len(pieces)), part)
    if rng.random() < 0.5:
        pieces.append(word(rng))
    return "_".join(pieces)


@pytest.mark.parametrize("name", [
    "GITLAB_PERSONAL_ACCESS_TOKEN", "GH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN",
    "ANTHROPIC_API_KEY", "AWS_SECRET_ACCESS_KEY", "DB_PASSWORD",
    "MYSQL_PASSWD", "REGISTRY_CREDENTIALS", "GITLAB_PAT",
    "ARTEL_HOSTING_SUB_TOKEN_0", "gitlab_token",
    "CLIENT_SECRET_FILE", "APP_SECRET_PATH",
])
def test_ac1_secret_names_recognized(name):
    """Каждое имя критерия AC-1 (и два имени указания Оператора) правило признаёт секретным.

    `CLIENT_SECRET_FILE`, `APP_SECRET_PATH` — часть `SECRET` единственная
    часть перечня и стоит не последней; `ARTEL_HOSTING_SUB_TOKEN_0` —
    `TOKEN` не последней частью; `gitlab_token` — строчными.

    Ловит мутацию: часть `SECRET` убрана из перечня (краснеют
    `CLIENT_SECRET_FILE`, `APP_SECRET_PATH`); любая другая часть убрана из
    перечня (краснеет её имя); сравнение стало зависеть от регистра
    (`gitlab_token`); секретной считается только последняя часть имени
    (`ARTEL_HOSTING_SUB_TOKEN_0`, `CLIENT_SECRET_FILE`); снято правило
    «последняя часть `KEY`» (`ANTHROPIC_API_KEY`).
    """
    assert stack.is_secret_env_name(name) is True, name


def test_ac1_random_secret_names_recognized():
    """Случайные имена с частью перечня в случайном месте и в случайном регистре — секретные; так же с `KEY` последней частью.

    Ловит мутацию: секретной считается только последняя часть имени, или
    сравнение зависит от регистра — случайное имя с частью в середине или
    строчными буквами признаётся несекретным.
    """
    seed, rng = seeded()
    for _ in range(200):
        part = rng.choice(PARTS)
        name = mixed_case(rng, secret_name(rng, part))
        assert stack.is_secret_env_name(name) is True, f"{name}, зерно {seed}"
        keyed = mixed_case(rng, f"ARTEL_{word(rng)}_KEY")
        assert stack.is_secret_env_name(keyed) is True, f"{keyed}, зерно {seed}"


@pytest.mark.parametrize("name", [
    "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0", "GIT_CONFIG_COUNT", "PATH",
    "HOME", "TMPDIR", "PYTHONPATH", "PYTHONPYCACHEPREFIX", "ARTEL_ROLE",
    "SSH_AUTH_SOCK", "TOKENIZERS_PARALLELISM", "MONKEY",
    "ARTEL_PROBE_ABKEYCDE", "ARTEL_LEAK_SECRETS",
])
def test_ac2_plain_names_not_recognized(name):
    """Каждое имя критерия AC-2 правило признаёт несекретным.

    Ловит мутацию: поиск подстроки вместо сравнения целой части (краснеют
    `PATH` — `PAT`, `TOKENIZERS_PARALLELISM`, `MONKEY`,
    `ARTEL_PROBE_ABKEYCDE`, `ARTEL_LEAK_SECRETS`); часть `KEY` делает имя
    секретным в любом месте, а не только последней (`GIT_CONFIG_KEY_0`).
    """
    assert stack.is_secret_env_name(name) is False, name


def test_ac2_random_plain_names_not_recognized():
    """Случайные имена без частей перечня, с `KEY` не последней частью и с частью перечня внутри длинной части — несекретные.

    Ловит мутацию: поиск подстроки (часть `TOKEN` внутри `XTOKENY`
    делает имя секретным) или `KEY` в любом месте (`ARTEL_KEY_<слово>`).
    """
    seed, rng = seeded()
    for _ in range(200):
        glued = word(rng, 2) + rng.choice(PARTS + ("KEY",)) + word(rng, 2)
        pieces = ["ARTEL", glued, word(rng)]
        rng.shuffle(pieces)
        name = mixed_case(rng, "_".join(pieces))
        assert stack.is_secret_env_name(name) is False, f"{name}, зерно {seed}"
        keyed = mixed_case(rng, f"ARTEL_KEY_{word(rng)}")
        assert stack.is_secret_env_name(keyed) is False, f"{keyed}, зерно {seed}"


def test_ac3_registry_names_are_secret():
    """Каждое имя реестра `targets.secret_env_names()` правило признаёт секретным.

    Реестр читается в момент теста: новый провайдер со своим секретом
    попадает в проверку сам.

    Ловит мутацию: перечень сужен так, что секрет исполнителя
    (`CLAUDE_CODE_OAUTH_TOKEN`, `ANTHROPIC_API_KEY`) или токен хостинга
    (`GH_TOKEN`) из реестра перестал быть секретным именем.
    """
    names = sorted(targets.secret_env_names())
    assert names
    plain = [n for n in names if not stack.is_secret_env_name(n)]
    assert plain == [], plain


def pult_profile() -> project_profile.Profile:
    return project_profile.Profile(
        command=("python3", "-m", "pytest"), long_lived_dir="tests",
        long_lived_name="test_<id>_<name>.py",
        weakening_scope=("tests/**",), mutation_claim_scope=("tests/**",),
        runner=targets.PROFILE_RUNNER_DEFAULT, workdir="",
        env=MappingProxyType({}))


@pytest.mark.parametrize("command_kind", ["none", "pult-profile"])
@pytest.mark.parametrize("part", PARTS)
def test_ac4_place_env_drops_secret_names_keeps_rest(part, command_kind):
    """Узел отдаёт окружение процесса без секретных имён, прочее — как есть, `os.environ` не трогает.

    На время вызова в `os.environ` — три секретных имени разных частей
    перечня (часть случая плюс две другие; случайные имена — вне реестра
    `targets.secret_env_names()`), случайная несекретная переменная и
    тройка `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_0`/`GIT_CONFIG_VALUE_0`.
    `with acceptance.place_env(command) as env:` без каталога прогона —
    `command` нет или профиль раннера пульта. Отданный словарь без
    `PYTHONPYCACHEPREFIX` равен окружению процесса без добавленных секретных
    имён, `PYTHONPYCACHEPREFIX` есть; после выхода окружение процесса
    прежнее, секретные переменные в нём.

    Ловит мутацию: узел отдаёт полную копию (секретные имена в словаре);
    узел убирает только имена реестра (случайные секретные имена остаются);
    узел собирает окружение заново из короткого перечня имён (пропадают
    несекретная переменная и тройка git); узел удаляет переменные из
    `os.environ` (после выхода их нет).
    """
    seed, rng = seeded()
    others = rng.sample([p for p in PARTS if p != part], 2)
    secrets = {secret_name(rng, p): word(rng, 16).lower() for p in (part, *others)}
    assert set(secrets) - targets.secret_env_names(), f"зерно {seed}"
    added = dict(secrets)
    added[f"ARTEL_PROBE_{word(rng)}"] = word(rng, 12).lower()
    added["GIT_CONFIG_COUNT"] = "1"
    added["GIT_CONFIG_KEY_0"] = f"artelprobe.k{word(rng).lower()}"
    added["GIT_CONFIG_VALUE_0"] = word(rng, 10).lower()
    command = None if command_kind == "none" else pult_profile()
    with mock.patch.dict(os.environ, added):
        os.environ.pop("PYTHONPYCACHEPREFIX", None)
        before = dict(os.environ)
        with acceptance.place_env(command) as env:
            got = dict(env)
        after = dict(os.environ)
    where = f"часть {part}, {command_kind}, зерно {seed}"
    assert sorted(set(secrets) & set(got)) == [], where
    assert "PYTHONPYCACHEPREFIX" in got, where
    got.pop("PYTHONPYCACHEPREFIX")
    expected = {k: v for k, v in before.items() if k not in secrets}
    assert got == expected, where
    assert after == before, where
