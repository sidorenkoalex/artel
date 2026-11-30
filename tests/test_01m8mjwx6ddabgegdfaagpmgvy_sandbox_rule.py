"""Поле `sandbox` записи проекта принимает только `off`, пока песочницы нет: правило `targets.sandbox_error` и его подключение к чтению локального слоя и записи пульта.

Группа: долгоживущий
Красен до реализации: функции `targets.sandbox_error` нет — каждый тест падает на `AttributeError` при обращении к ней, а `targets.load()`/`targets.layers()` принимают `sandbox: required` без отказа; тесты AC-2 (б)–(г) (`off` строкой, запись без поля, значение не строка) держат прежнее поведение и зелены уже сейчас — различающую силу им даёт правило, которое может его сломать.

Модульные тесты без песочницы пульта: `config.TARGETS` и `config.PROJECTS`
подменены путями временного каталога pytest (фикстура `layers`), настоящий
`targets.yaml` и локальный слой главной копии не читаются. Файл локального
слоя тесты кладут по адресу `config.TARGETS.parent / ".artel" /
"targets.yaml"`.

Имя записи — случайное, с префиксом `p` (не `sandbox`: форма `'sandbox'`
совпала бы с `target 'sandbox'` в начале текста отказа). Случайное слово
набора сверки и имена — от зерна `random`; зерно печатается и входит в
текст провала. Ожидание отказа для каждого значения набора сверки берётся
из вывода `sandbox_error({"sandbox": значение})`, вызванного в самом тесте:
собственная проверка чтения, расходящаяся с функцией, даёт расхождение
исхода.
"""
import random

import pytest

from orchestrator import config, targets
from tests.sandbox import artel_target_entry

pytestmark = pytest.mark.size("small")

LETTERS = "abcdefghijkmnopqrstuvwxyz"
DEFERRED = "песочница не построена: docs/deferred/untrusted-project-isolation.md"
FIELD_FORMS = ("поле 'sandbox'", "поле 'policy.sandbox'")

# Набор сверки (общий пункт AC-2–AC-4): "random" — случайное слово, не `off`.
CHECK_SET = ["off", "required", "random", "OFF", " off"]


class Seed:
    """Зерно сценария: печатается и входит в текст провала."""

    def __init__(self):
        self.value = random.randrange(1 << 30)
        print(f"зерно: {self.value}")
        self.rng = random.Random(self.value)

    def msg(self, text) -> str:
        return f"зерно: {self.value}; {text}"

    def word(self, size: int = 6) -> str:
        return "".join(self.rng.choice(LETTERS) for _ in range(size))

    def name(self) -> str:
        return "p" + self.word()


@pytest.fixture
def seed():
    return Seed()


@pytest.fixture
def layers(tmp_path, monkeypatch):
    """`config.TARGETS` и `config.PROJECTS` — во временном каталоге."""
    monkeypatch.setattr(config, "TARGETS", tmp_path / "targets.yaml")
    monkeypatch.setattr(config, "PROJECTS", tmp_path / ".artel" / "projects")
    return tmp_path


def check_value(kind: str, seed: Seed) -> str:
    if kind == "random":
        return "s" + seed.word()
    return kind


def yaml_value(value: str) -> str:
    """Значение для YAML: с пробелами по краям — в кавычках (`yamlmini.scalar` срезает их)."""
    return f'"{value}"' if value != value.strip() else value


def local_file():
    return config.TARGETS.parent / ".artel" / "targets.yaml"


def write_repo(tail: str = "") -> None:
    config.TARGETS.write_text("targets:\n" + artel_target_entry() + tail,
                              encoding="utf-8")


def local_record(name: str, sandbox: str | None) -> str:
    """Запись локального слоя в трёх разделах; `sandbox` — сырой текст YAML значения или None (поля нет)."""
    line = "" if sandbox is None else f"      sandbox: {sandbox}\n"
    return (f"  {name}:\n"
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


def write_local(name: str, sandbox: str | None) -> None:
    write_repo()
    path = local_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("targets:\n" + local_record(name, sandbox), encoding="utf-8")


def repo_record(name: str, sandbox: str | None) -> str:
    """Плоская запись пульта в `targets.yaml`; `sandbox` — сырой текст YAML значения или None."""
    line = "" if sandbox is None else f"    sandbox: {sandbox}\n"
    return (f"  {name}:\n    forge: github\n"
            f"    url: https://localhost/team/{name}\n"
            f"    base: main\n    token_slot: {name}-token\n"
            "    no_paths: []\n    project_skills: []\n"
            "    merge_gate: operator\n" + line)


def refusal(call) -> str:
    with pytest.raises(targets.TargetsError) as exc:
        call()
    return str(exc.value)


# ------------------------------------------------------------ AC-1

def test_ac1_absent_or_off_no_refusal(seed):
    """Плоская запись без ключа `sandbox` и запись с `sandbox: 'off'` — отказа нет, вывод — пустая строка.

    Сценарий: несколько плоских записей со случайными прочими полями —
    без ключа `sandbox` и с ключом, равным `'off'`; `sandbox_error` каждой
    возвращает `""`.

    Ловит мутацию: функция отказывает записи без поля (умолчание
    подставляется и не совпадает с `off`) или читает `off` как ложь и
    отказывает ему — вывод непуст.
    """
    for _ in range(5):
        entry = {seed.word(): seed.word() for _ in range(seed.rng.randrange(4))}
        assert targets.sandbox_error(dict(entry)) == "", seed.msg(entry)
        assert targets.sandbox_error(dict(entry, sandbox="off")) == "", seed.msg(entry)


@pytest.mark.parametrize("value", ["required", "box", "OFF", " off", "off ",
                                   "Off", "", "offf", "random"])
def test_ac1_other_values_refused_with_value_and_deferred(seed, value):
    """Любое значение `sandbox`, отличное от `'off'`, — непустая причина со значением и ссылкой на отложенный документ.

    Сценарий: плоская запись с `sandbox` из перечня критерия (`required`,
    `box`, `OFF`, ` off`, `off `) и прочими отличными от `off` значениями
    (`Off`, пустая строка, `offf`, случайное слово); вывод `sandbox_error`
    непуст, содержит само значение и «песочница не построена:
    docs/deferred/untrusted-project-isolation.md».

    Ловит мутацию: значение приводится `strip()`/`lower()` перед сравнением
    — `OFF`, ` off`, `off ` проходят с пустым выводом; правило проверяет
    только `== 'required'` — `box` и случайное слово проходят; причина не
    называет значение или ссылку на документ.
    """
    value = "s" + seed.word() if value == "random" else value
    entry = {seed.word(): seed.word(), "sandbox": value}
    reason = targets.sandbox_error(entry)
    assert reason, seed.msg(repr(value))
    assert value in reason, seed.msg((value, reason))
    assert DEFERRED in reason, seed.msg(reason)


# ------------------------------------------------------------ AC-2

@pytest.mark.parametrize("kind", CHECK_SET)
def test_ac2_local_layer_follows_sandbox_error(layers, seed, kind):
    """Чтение локального слоя отказывает на `policy.sandbox` тогда и только тогда, когда отказывает `sandbox_error`.

    Сценарий: запись локального слоя со случайным именем и
    `policy.sandbox` из набора сверки (`off`, `required`, случайное слово,
    `OFF`, ` off` — последнее в кавычках). Вывод `sandbox_error({"sandbox":
    значение})` непуст — `targets.load()` отказывает `TargetsError`, текст
    содержит этот вывод; пуст — запись читается. У отказа на `required` текст
    называет имя записи, поле формой «поле 'sandbox'» или «поле
    'policy.sandbox'» и значение `required`.

    Ловит мутацию: сведение слоя проверяет значение своей проверкой,
    расходящейся с `sandbox_error` (только `== 'required'`, `strip`,
    `lower`) — `OFF`/` off`/случайное слово читаются без отказа; текст
    отказа не называет поле — совпадение даёт только имя записи.
    """
    name = seed.name()
    value = check_value(kind, seed)
    write_local(name, yaml_value(value))
    expected = targets.sandbox_error({"sandbox": value})
    if not expected:
        assert name in targets.load(), seed.msg(value)
        return
    text = refusal(targets.load)
    assert expected in text, seed.msg((expected, text))
    if value == "required":
        assert name in text, seed.msg(text)
        assert any(form in text for form in FIELD_FORMS), seed.msg(text)
        assert "required" in text, seed.msg(text)


def test_ac2_local_off_reads_as_string(layers, seed):
    """Запись слоя с `policy.sandbox: off` читается, значение в сведённой записи — строка `'off'`.

    Ловит мутацию: `off` при сведении или проверке читается как ложь
    (`False`) или теряется — в записи `targets.load()` не строка `'off'`.
    """
    name = seed.name()
    write_local(name, "off")
    value = targets.load()[name]["sandbox"]
    assert isinstance(value, str) and value == "off", seed.msg(repr(value))


def test_ac2_local_without_field_has_no_key(layers, seed):
    """Запись слоя без `policy.sandbox` читается, в сведённой записи ключа `sandbox` нет.

    Ловит мутацию: правило подставляет умолчание (`sandbox: off`) в
    сведённую запись либо отказывает записи без поля.
    """
    name = seed.name()
    write_local(name, None)
    record = targets.load()[name]
    assert "sandbox" not in record, seed.msg(record)


@pytest.mark.parametrize("raw", ['""', "5", "true"])
def test_ac2_local_not_string_names_policy_field(layers, seed, raw):
    """`policy.sandbox` — пустая строка, число или булево: отказ называет `'policy.sandbox'`, запись и файл слоя.

    Сценарий: запись слоя со случайным именем, `policy.sandbox` в YAML —
    `""`, `5` или `true`; `targets.load()` отказывает `TargetsError`, текст
    содержит точную подстроку `'policy.sandbox'` (в одинарных кавычках), имя
    записи и путь файла локального слоя.

    Ловит мутацию: новое правило заменило прежнюю проверку и называет поле
    без префикса блока (`'sandbox'`) — точной формы `'policy.sandbox'` в
    тексте нет; отказ называет `targets.yaml` репозитория вместо файла слоя.
    """
    name = seed.name()
    write_local(name, raw)
    text = refusal(targets.load)
    assert "'policy.sandbox'" in text, seed.msg(text)
    assert name in text, seed.msg(text)
    assert str(local_file()) in text, seed.msg(text)


# ------------------------------------------------------------ AC-3

@pytest.mark.parametrize("reader", ["load", "layers"])
@pytest.mark.parametrize("kind", CHECK_SET)
def test_ac3_repo_record_follows_sandbox_error(layers, seed, kind, reader):
    """Запись пульта в `config.TARGETS`: `load()` и `layers()` отказывают на `sandbox` тогда и только тогда, когда отказывает `sandbox_error`.

    Сценарий: плоская запись со случайным именем и `sandbox` из набора
    сверки в `targets.yaml` временного каталога, локального слоя нет.
    Вывод `sandbox_error({"sandbox": значение})` непуст — чтение
    (`targets.load()` либо `targets.layers()`) отказывает `TargetsError`,
    текст содержит этот вывод, а у `required` — имя записи, «поле
    'sandbox'» и `required`; пуст — запись читается, значение — строка
    `'off'` и в `load()[<имя>]`, и в записи слоя репозитория из `layers()`.

    Ловит мутацию: проверка вписана в `load()`, а не в `check` —
    `layers()` принимает `required`; `check` проверяет значение своей
    проверкой, расходящейся с `sandbox_error`; текст отказа не называет
    поле — совпадение даёт только имя записи.
    """
    name = seed.name()
    value = check_value(kind, seed)
    write_repo(repo_record(name, yaml_value(value)))
    expected = targets.sandbox_error({"sandbox": value})
    call = targets.load if reader == "load" else targets.layers
    if not expected:
        result = call()
        record = result[name] if reader == "load" else result[0][name]
        assert isinstance(record["sandbox"], str), seed.msg(record)
        assert record["sandbox"] == "off", seed.msg(record)
        return
    text = refusal(call)
    assert expected in text, seed.msg((expected, text))
    if value == "required":
        assert name in text, seed.msg(text)
        assert "поле 'sandbox'" in text, seed.msg(text)
        assert "required" in text, seed.msg(text)
