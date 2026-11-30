"""Команда `target-set <имя> policy.sandbox <значение>`: значение, отличное от `off`, отвергается правилом записи проекта, `off` записывается.

Группа: долгоживущий
Красен до реализации: правила значения `sandbox` нет — `target-set <имя> policy.sandbox required` проходит, пишет `required` в файл слоя и оставляет копию; тест успешной записи `off` зелен уже сейчас и получает различающую силу вместе с правилом.

Связка, которую держит файл: «диспетчер `artel.main` — команда
`target-set` — сверка записи `targets`» в песочнице `initialized_tmp_root`
(`tests.sandbox.InitializedTmpRootTest`: пути `config` — `TARGETS`, `LOGS`,
`DB`, `PROJECTS` — во временном каталоге, БД со схемой). Настоящий
локальный слой главной копии не читается и не пишется. Команда зовётся как
из командной строки: `sys.argv` подменён, `artel.main()`. Файл локального
слоя — `config.TARGETS.parent / ".artel" / "targets.yaml"`; копии — файлы
`targets-*.yaml` в `config.LOGS`.

Имя записи — случайное с префиксом `p` (не `sandbox`), от зерна `random`;
зерно печатается и входит в текст провала.
"""
import random
import sys
from unittest import mock

import pytest

from orchestrator import artel, config, yamlmini
from tests.sandbox import artel_target_entry

pytestmark = pytest.mark.size("medium")

LETTERS = "abcdefghijkmnopqrstuvwxyz"
DEFERRED = "песочница не построена: docs/deferred/untrusted-project-isolation.md"
FIELD_FORMS = ("поле 'sandbox'", "поле 'policy.sandbox'")


class Seed:
    """Зерно сценария: печатается и входит в текст провала."""

    def __init__(self):
        self.value = random.randrange(1 << 30)
        print(f"зерно: {self.value}")
        self.rng = random.Random(self.value)

    def msg(self, text) -> str:
        return f"зерно: {self.value}; {text}"

    def name(self) -> str:
        return "p" + "".join(self.rng.choice(LETTERS) for _ in range(6))


@pytest.fixture
def seed():
    return Seed()


@pytest.fixture
def cli(initialized_tmp_root, capsys):
    """Песочница путей `config` с БД пульта и вызов команды как из командной строки."""

    def run(*argv) -> tuple:
        code = 0
        with mock.patch.object(sys, "argv", ["artel.py", *argv]):
            try:
                artel.main()
            except SystemExit as exc:
                code = exc.code
        out = capsys.readouterr()
        text = "\n".join(str(part) for part in (code, out.out, out.err))
        return (code in (0, None)), text

    return run


def local_file():
    return config.TARGETS.parent / ".artel" / "targets.yaml"


def copies() -> list:
    if not config.LOGS.is_dir():
        return []
    return sorted(config.LOGS.glob("targets-*.yaml"))


def write_layers(name: str, sandbox: str | None) -> None:
    line = "" if sandbox is None else f"      sandbox: {sandbox}\n"
    text = ("targets:\n"
            f"  {name}:\n"
            "    description:\n      base: main\n      components:\n"
            "        app:\n          runner: pytest-own\n"
            "          command: [python3, -m, pytest]\n"
            "          report: junit-xml\n          paths: ^app/\n"
            "          long_lived: app/tests/test_<id>_<name>.py\n"
            "    policy:\n      no_paths: []\n      project_skills: []\n"
            "      merge_gate: operator\n" + line +
            "    machine:\n      forge: github\n"
            f"      url: https://localhost/team/{name}\n"
            f"      token_slot: {name}-token\n")
    config.TARGETS.write_text("targets:\n" + artel_target_entry(), encoding="utf-8")
    local_file().parent.mkdir(parents=True, exist_ok=True)
    local_file().write_text(text, encoding="utf-8")


@pytest.mark.parametrize("before", [None, "off"])
def test_ac4_target_set_required_refused(cli, seed, before):
    """`target-set <имя> policy.sandbox required` — отказ со ссылкой на отложенный документ и именем поля, файл слоя прежний, копии нет.

    Сценарий: запись локального слоя со случайным именем без поля
    `policy.sandbox` либо с `policy.sandbox: off`; команда завершается
    ненулевым кодом, вывод содержит «песочница не построена:
    docs/deferred/untrusted-project-isolation.md» и «поле 'sandbox'» или
    «поле 'policy.sandbox'»; байты файла слоя прежние, копий
    `targets-*.yaml` в `config.LOGS` нет.

    Ловит мутацию: текст отказа не называет поле — совпадение даёт только
    имя записи; правило не подключено к сверке `target-set` — `required`
    записан в файл, оставлена копия.
    """
    name = seed.name()
    write_layers(name, before)
    raw = local_file().read_bytes()
    ok, out = cli("target-set", name, "policy.sandbox", "required")
    assert not ok, seed.msg(out)
    assert DEFERRED in out, seed.msg(out)
    assert any(form in out for form in FIELD_FORMS), seed.msg(out)
    assert local_file().read_bytes() == raw, seed.msg(out)
    assert copies() == [], seed.msg(out)


def test_ac4_target_set_off_written(cli, seed):
    """`target-set <имя> policy.sandbox off` — команда успешна, у записи в файле слоя `policy.sandbox` равно `off`.

    Сценарий: запись локального слоя со случайным именем без поля
    `policy.sandbox`; после команды файл слоя разбирается, у записи
    `policy.sandbox == 'off'`.

    Ловит мутацию: правило отвергает и `off` (перевёрнутое условие,
    сравнение с `'OFF'` или с ложью) — команда отказывает, поле не
    записано.
    """
    name = seed.name()
    write_layers(name, None)
    ok, out = cli("target-set", name, "policy.sandbox", "off")
    assert ok, seed.msg(out)
    data = yamlmini.mapping(local_file().read_text(encoding="utf-8"))
    assert data["targets"][name]["policy"]["sandbox"] == "off", seed.msg(data)
