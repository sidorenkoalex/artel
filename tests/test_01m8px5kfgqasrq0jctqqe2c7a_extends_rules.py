"""Функции решения раннера `compose` для `extends`: правило ключей, разбор ссылок, разрешение пути, версия правила перекрытия.

Группа: долгоживущий
Красен до реализации: на базе ветки до подтяжки main функции `compose_key_refusal` нет вовсе (AttributeError), после подтяжки она отказывает на любом `extends` и не принимает второго аргумента, функций `acceptance.compose_extends_refs` и `acceptance.compose_extends_path` нет (AttributeError), `COMPOSE_OVERRIDE_RULE` — версия 4 со словами «ссылки include/extends запрещены».

Малые тесты: функции зовутся напрямую на текстах и строках путей; ни git,
ни БД пульта, ни процессов, ни файлов. Имена сервисов, файлов, шаг отступа
и число служебных строк перед вставкой — из `random` при каждом запуске;
зерно печатается и входит в текст провала.

Номер строки ключа `extends` в ожиданиях известен по построению текста:
вставка ставится после заданного числа строк, и номер каждой строки
`extends:` считается при сборке.
"""
import posixpath
import random
import re
import string

import pytest

from orchestrator import acceptance, project_profile

pytestmark = pytest.mark.size("small")

# AC-8: ci — существующие тесты SPEC 01M70S13 зелёные в полном наборе: исполняет зелёный CI кодовой ветки; их неизменность держат гейт неослабления и зоны SPEC (2-е решение гейта, решение 4: тестом не проверяется)

LETTERS = string.ascii_lowercase
OLD_KEY_TEXT = "ссылки include и extends запрещены"
FORM_TEXT = "форма не разрешена"
INCLUDE_TEXT = "ключ include запрещён"
# Литерал версии правила перекрытия на main — база ветки задачи после
# подтяжки main (SPEC, «Материалы»: в origin/main — «4: »).
RULE_V4 = (
    "4: services -ports +labels +init; networks +internal +labels, default "
    "добавляется; отказ: network_mode, volumes_from, container_name, сеть "
    "external, чужое name сети и тома, driver_opts тома local, сокет Docker "
    "в bind, secrets.file, configs.file; вне дерева прогона: источник bind, "
    "secrets.file, configs.file, build.context (и адрес git), "
    "build.additional_contexts (кроме service:); неверная форма поля; "
    "привилегии: privileged, pid/ipc/userns_mode/cgroup/uts host, "
    "security_opt unconfined/label disable, cap_add, devices, build.ssh, "
    "build.privileged, build.entitlements; защищённые пути проекта: "
    "compose_file, compose_env_template; ссылки include/extends запрещены, "
    "env_file под no_paths")


def word(rng, k: int = 6) -> str:
    return "".join(rng.choices(LETTERS, k=k))


@pytest.fixture
def rng():
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    generator = random.Random(seed)
    generator.seed_value = seed
    return generator


class Text:
    """Сборщик текста `compose_file` построчно: номер строки каждого `extends:` запоминается при сборке."""

    def __init__(self, rng):
        self.rng = rng
        self.step = rng.choice((2, 4))
        self.lines: list[str] = []
        self.extends_lines: list[int] = []
        self.files: list[str] = []

    def pad(self, n: int) -> str:
        return " " * (self.step * n)

    def add(self, *lines: str) -> None:
        self.lines.extend(lines)

    def service(self, level: int = 1) -> str:
        name = f"svc{word(self.rng)}"
        self.add(f"{self.pad(level)}{name}:", f"{self.pad(level + 1)}image: busybox")
        for _ in range(self.rng.randrange(0, 4)):
            self.add(f"{self.pad(level + 1)}working_dir: /w{word(self.rng)}")
        return name

    def block(self, level: int, order: str, file: str | None = None) -> None:
        """Разрешённый блок `extends` на уровне `level`: поля `file:`/`service:` в порядке `order` ("fs" или "sf")."""
        file = file or f"{word(self.rng)}/{word(self.rng)}.yml"
        fields = {"f": f"{self.pad(level + 1)}file: {file}",
                  "s": f"{self.pad(level + 1)}service: base{word(self.rng)}"}
        self.add(f"{self.pad(level)}extends:")
        self.extends_lines.append(len(self.lines))
        self.add(*(fields[k] for k in order))
        self.files.append(file)

    def raw_block(self, level: int, fields: list[tuple[int, str]]) -> int:
        """Блок `extends` с полями заданного текста на отступах `level + delta`; номер строки ключа."""
        self.add(f"{self.pad(level)}extends:")
        line = len(self.lines)
        self.add(*(f"{self.pad(level + delta)}{text}" for delta, text in fields))
        return line

    def text(self) -> str:
        return "\n".join(self.lines) + "\n"


def allowed_text(rng, case: str) -> Text:
    """Текст с разрешёнными блоками `extends` случая `case` (AC-1 и AC-2)."""
    t = Text(rng)
    t.add("services:")
    if case == "file_service":
        t.service()
        t.block(2, "fs")
        t.service()
    elif case == "service_file":
        t.service()
        t.block(2, "sf")
        t.service()
    elif case in ("two_refs", "three_refs"):
        for _ in range(2 if case == "two_refs" else 3):
            t.service()
            t.block(2, rng.choice(("fs", "sf")))
    elif case == "x_section":
        t.service()
        t.add(f"x-common{word(rng)}:")
        t.block(1, rng.choice(("fs", "sf")))
        t.add("networks:", f"{t.pad(1)}default: {{}}")
    elif case == "last_in_text":
        t.service()
        t.block(2, rng.choice(("fs", "sf")))
    else:
        raise ValueError(f"неизвестный случай {case}")
    return t


ALLOWED_CASES = ["file_service", "service_file", "two_refs", "three_refs",
                 "x_section", "last_in_text"]


def bad_block(rng, case: str) -> tuple:
    """(текст, номер строки ключа `extends`) для формы `extends` вне требования 1."""
    t = Text(rng)
    t.add("services:")
    t.service()
    f = f"{word(rng)}.yml"
    s = f"base{word(rng)}"
    fields = {
        "file_only": [(1, f"file: {f}")],
        "third_field": [(1, f"file: {f}"), (1, f"service: {s}"),
                        (1, f"image: {word(rng)}")],
        "repeated_file": [(1, f"file: {f}"), (1, f"service: {s}"),
                          (1, f"file: {f}")],
        "repeated_service": [(1, f"service: {s}"), (1, f"file: {f}"),
                             (1, f"service: {s}")],
        "quoted_double": [(1, f'file: "{f}"'), (1, f"service: {s}")],
        "quoted_single": [(1, f"file: {f}"), (1, f"service: '{s}'")],
        "dollar_braced": [(1, f"file: ${{D{word(rng).upper()}}}/{f}"),
                          (1, f"service: {s}")],
        "dollar_bare": [(1, f"file: {f}"), (1, f"service: ${word(rng)}")],
        "comment_file": [(1, f"file: {f} # {word(rng)}"), (1, f"service: {s}")],
        "comment_service": [(1, f"file: {f}"), (1, f"service: {s} #{word(rng)}")],
        "different_indents": [(1, f"file: {f}"), (2, f"service: {s}")],
    }[case]
    line = t.raw_block(2, fields)
    t.service()
    return t.text(), line


BAD_CASES = ["file_only", "third_field", "repeated_file", "repeated_service",
             "quoted_double", "quoted_single", "dollar_braced", "dollar_bare",
             "comment_file", "comment_service", "different_indents"]

INCLUDE_FORMS = [
    "include:\n  - other.yaml",
    "include: [{path: x.yaml, env_file: y.env}]",
    "  - include: x.yaml",
    '"include": [',
    "? include",
    "    # include: x",
]


def has_line(refusal: str, line: int) -> bool:
    return re.search(rf"(?<!\d){line}(?!\d)", refusal) is not None


# --------------------------------------------------------------- AC-1

@pytest.mark.parametrize("case", ALLOWED_CASES)
def test_ac1_allowed_block_forms_pass_key_rule(rng, case):
    """Текст с разрешёнными блоками `extends` (оба порядка полей, несколько ссылок, раздел `x-`) — правило ключей пусто и с одним, и с двумя аргументами.

    Шаг отступа (2 или 4), число служебных строк сервиса и значения полей —
    случайные; поля блока — на одном отступе, большем отступа `extends`.

    Ловит мутацию: `extends` по-прежнему отказывается всегда (прежнее
    правило оставлено) — правило ключей непусто.
    Ловит мутацию: разрешён только порядок `file:` → `service:` — случай
    `service_file` получает отказ.
    """
    t = allowed_text(rng, case)
    text = t.text()
    name = f"deploy/{word(rng)}.yml"
    where = f"{case}, зерно {rng.seed_value}:\n{text}"
    assert acceptance.compose_key_refusal(text) == "", where
    assert acceptance.compose_key_refusal(text, name) == "", where


@pytest.mark.parametrize("case", BAD_CASES)
def test_ac1_forms_outside_rule_refused_with_line(rng, case):
    """Форма `extends` вне требования 1 — отказ с ключом `extends`, номером строки ключа и словами «форма не разрешена».

    Случаи: блок только с `file:`, третье поле, повторённое поле, значение
    в кавычках, значение с `$`, значение с комментарием, поля на разных
    отступах. Текст отказа не несёт прежних слов «ссылки include и extends
    запрещены».

    Ловит мутацию: блок принимается по одному полю `file:` (лишние,
    повторённые поля и поля на разных отступах не проверяются) — отказа нет.
    Ловит мутацию: значение поля не проверяется на кавычки, `$` и
    комментарий — отказа нет.
    Ловит мутацию: прежний текст отказа оставлен — нет «форма не
    разрешена», есть «ссылки include и extends запрещены».
    """
    text, line = bad_block(rng, case)
    refusal = acceptance.compose_key_refusal(text)
    where = f"{case}, строка {line}, зерно {rng.seed_value}:\n{text}\n{refusal!r}"
    assert refusal, f"{where}: отказа нет"
    assert "extends" in refusal, where
    assert has_line(refusal, line), where
    assert FORM_TEXT in refusal, where
    assert OLD_KEY_TEXT not in refusal, where


@pytest.mark.parametrize("inserted", [
    "    extends:\n      service: base",
    "  other: {extends: {file: a.yaml, service: s}}",
    "    'extends': base",
    "    extends: base",
    "    ? extends",
    "    # extends: x",
])
def test_ac1_existing_refused_extends_forms_still_refused(rng, inserted):
    """Прежние отказные формы `extends` (блок без `file:`, потоковая, в кавычках, строковая, явный ключ, комментарий) — по-прежнему отказ со словами «форма не разрешена».

    Ловит мутацию: разрешение формы проверяет только наличие `service:` или
    только наличие слова `file` в строке — потоковая форма или блок без
    `file:` проходит.
    """
    svc = f"svc{word(rng)}"
    head = ["services:", f"  {svc}:", "    image: busybox"]
    head += [f"    working_dir: /w{word(rng)}" for _ in range(rng.randrange(0, 4))]
    text = "\n".join(head + inserted.split("\n") + [f"  db{word(rng)}:",
                                                     "    image: postgres"]) + "\n"
    line = len(head) + 1
    refusal = acceptance.compose_key_refusal(text)
    where = f"{inserted!r}, строка {line}, зерно {rng.seed_value}: {refusal!r}"
    assert refusal and "extends" in refusal, where
    assert has_line(refusal, line), where
    assert FORM_TEXT in refusal, where


@pytest.mark.parametrize("inserted", INCLUDE_FORMS)
def test_ac1_include_refused_in_any_form(rng, inserted):
    """`include` в любой форме — отказ со словами «ключ include запрещён» и номером строки, и рядом с разрешённым блоком `extends`.

    Ловит мутацию: правило `include` ослаблено заодно с `extends` (отказ
    только на нулевом отступе или только в блочной форме).
    Ловит мутацию: прежний текст отказа оставлен — нет «ключ include
    запрещён».
    """
    t = allowed_text(rng, "file_service")
    before = len(t.lines)
    t.add(*inserted.split("\n"))
    text = t.text()
    line = before + 1
    refusal = acceptance.compose_key_refusal(text)
    where = f"{inserted!r}, строка {line}, зерно {rng.seed_value}: {refusal!r}"
    assert refusal and "include" in refusal, where
    assert INCLUDE_TEXT in refusal, where
    assert has_line(refusal, line), where
    assert OLD_KEY_TEXT not in refusal, where


@pytest.mark.parametrize("kind", ["include", "extends"])
def test_ac1_refusal_names_file_argument(rng, kind):
    """Вызов с одним аргументом называет `compose_file`, со вторым аргументом `name` — называет `name`.

    Ловит мутацию: второй аргумент принят, но в текст не подставлен (везде
    «compose_file») — или подставлен и при вызове с одним аргументом.
    """
    if kind == "include":
        text = f"include:\n  - {word(rng)}.yaml\n"
    else:
        text, _line = bad_block(rng, "file_only")
    name = f"deploy/{word(rng)}/{word(rng)}.yml"
    one = acceptance.compose_key_refusal(text)
    two = acceptance.compose_key_refusal(text, name)
    where = f"{kind}, зерно {rng.seed_value}: {one!r} / {two!r}"
    assert "compose_file" in one, where
    assert name in two, where
    assert "compose_file" not in two, where


@pytest.mark.parametrize("case", ALLOWED_CASES)
def test_ac1_key_rule_agrees_with_refs(rng, case):
    """Для текста без отказа правила ключей разбор ссылок даёт ровно по одной паре на каждый ключ `extends`, с тем же номером строки.

    Тексты — случаи AC-1 и AC-2 (оба порядка полей, две и три ссылки,
    раздел `x-`, блок в конце текста); число ключей и их строки известны по
    построению.

    Ловит мутацию: разрешённая форма принимается правилом ключей, но не
    возвращается разбором ссылок (порядок `service:` → `file:` или вторая
    ссылка текста) — пар меньше, чем ключей.
    """
    t = allowed_text(rng, case)
    text = t.text()
    where = f"{case}, зерно {rng.seed_value}:\n{text}"
    assert acceptance.compose_key_refusal(text) == "", where
    refs = acceptance.compose_extends_refs(text)
    assert len(refs) == len(t.extends_lines), f"{where}\n{refs!r}"
    assert [line for line, _value in refs] == t.extends_lines, f"{where}\n{refs!r}"


# --------------------------------------------------------------- AC-2

@pytest.mark.parametrize("case", ALLOWED_CASES)
def test_ac2_refs_listed_in_line_order(rng, case):
    """Разбор ссылок возвращает пары (номер строки ключа `extends` с 1, значение `file:`) в порядке строк.

    Случаи: оба порядка полей, две и три ссылки на разных сервисах, ссылка
    в разделе `x-`.

    Ловит мутацию: вторая и следующие ссылки текста не возвращаются (разбор
    останавливается на первой) — подключённые файлы не проверяются.
    Ловит мутацию: порядок `service:` → `file:` не распознан — пары нет.
    Ловит мутацию: номер строки считается с 0 или берётся строка поля
    `file:`, а не ключа `extends`.
    """
    t = allowed_text(rng, case)
    refs = acceptance.compose_extends_refs(t.text())
    expected = list(zip(t.extends_lines, t.files))
    assert [tuple(r) for r in refs] == expected, \
        f"{case}, зерно {rng.seed_value}:\n{t.text()}\n{refs!r}"


def test_ac2_text_without_extends_gives_empty_list(rng):
    """Текст без `extends` — пустой список.

    Ловит мутацию: в выводе пары по полям `file:` вне блока `extends`
    (например, `secrets.file`).
    """
    text = ("services:\n  svc:\n    image: busybox\n"
            f"secrets:\n  s{word(rng)}:\n    file: ./{word(rng)}.txt\n")
    assert acceptance.compose_extends_refs(text) == [], f"зерно {rng.seed_value}"


# --------------------------------------------------------------- AC-3

PATH_OK = [
    # (каталог ссылки, значение `file:`)
    ("@D@", "@F@.yml"),
    ("@D@", "./@F@.yml"),
    ("@D@", "@S@/@F@.yml"),
    ("@D@/@S@", "../@F@.yml"),
    ("@D@", "../@O@/@F@.yml"),
    ("", "@F@.yml"),
    ("", "@S@/../@F@.yml"),
]
PATH_REFUSED = [
    ("@D@", "/@O@/@F@.yml"),
    ("@D@", "../../@F@.yml"),
    ("", "../@F@.yml"),
    ("@D@/@S@", "../../../@O@/@F@.yml"),
]


def fill(rng, template: str, names: dict) -> str:
    for key, value in names.items():
        template = template.replace(key, value)
    return template


def names_for(rng) -> dict:
    return {"@D@": f"d{word(rng)}", "@S@": f"s{word(rng)}",
            "@O@": f"o{word(rng)}", "@F@": f"f{word(rng)}"}


@pytest.mark.parametrize("ref_dir, value", PATH_OK)
def test_ac3_path_resolved_from_ref_dir(rng, ref_dir, value):
    """Путь `file:` разрешается от каталога файла ссылки через `normpath` и возвращается от корня дерева с пустым отказом.

    Случаи: тот же каталог, `./`, подкаталог, `..`, приводимый внутрь
    дерева, файл ссылки в корне дерева.

    Ловит мутацию: путь берётся от корня дерева, а не от каталога файла
    ссылки — значение без каталога не получает префикс каталога.
    Ловит мутацию: `..` не приводится `normpath` — путь возвращается с `..`.
    """
    names = names_for(rng)
    ref_dir, value = fill(rng, ref_dir, names), fill(rng, value, names)
    ref_rel = posixpath.join(ref_dir, f"compose{word(rng, 3)}.yaml")
    expected = posixpath.normpath(posixpath.join(ref_dir, value))
    result = acceptance.compose_extends_path(ref_rel, value)
    assert tuple(result) == (expected, ""), \
        f"{ref_rel!r} + {value!r}, зерно {rng.seed_value}: {result!r}"


@pytest.mark.parametrize("ref_dir, value", PATH_REFUSED)
def test_ac3_absolute_or_escaping_path_refused(rng, ref_dir, value):
    """Абсолютный путь и путь, выводящий `..` за корень дерева, — пустой путь и непустой отказ.

    Ловит мутацию: абсолютный путь склеивается с каталогом ссылки и
    принимается (`os.path.join` отбрасывает каталог) — путь вне дерева.
    Ловит мутацию: проверка выхода за корень пропущена — `../` из корня
    возвращается путём с `..`.
    """
    names = names_for(rng)
    ref_dir, value = fill(rng, ref_dir, names), fill(rng, value, names)
    ref_rel = posixpath.join(ref_dir, f"compose{word(rng, 3)}.yaml")
    path, refusal = acceptance.compose_extends_path(ref_rel, value)
    where = f"{ref_rel!r} + {value!r}, зерно {rng.seed_value}: {(path, refusal)!r}"
    assert path == "", where
    assert refusal.strip(), where


# --------------------------------------------------------------- AC-7

def compose_profile(rng):
    left = f"src{word(rng)}"
    values = {"runner": "compose", "workdir": f"{left}/app",
              "long_lived_dir": f"{left}/app/tests",
              "long_lived_name": "test_<id>_<name>.py", "report": "junit-xml",
              "command": ["pytest"],
              "compose_file": "deploy/compose.yaml",
              "compose_service": f"svc{word(rng)}",
              "compose_env_file": "deploy/.env.run",
              "compose_env_template": "deploy/env.template",
              "compose_mount": f"{left}:/w{word(rng)}",
              "weakening_scope": [f"{left}/app/tests/**/*.py"],
              "mutation_claim_scope": [f"{left}/app/tests/test_*.py"]}
    return project_profile.Profile.from_values(values)


def test_ac7_rule_version_bumped_without_old_wording():
    """`COMPOSE_OVERRIDE_RULE` отличается от строки базы, номер версии в начале больше 4, прежних слов о запрете ссылок нет.

    Ловит мутацию: правило ключей изменено, а строка версии оставлена
    прежней (или номер не увеличен) — итоги, сохранённые при прежнем
    правиле, переиспользуются.
    Ловит мутацию: номер увеличен, но описание «ссылки include/extends
    запрещены» не заменено.
    """
    rule = acceptance.COMPOSE_OVERRIDE_RULE
    assert rule != RULE_V4
    match = re.match(r"(\d+): ", rule)
    assert match and int(match.group(1)) > 4, rule[:40]
    assert "ссылки include/extends запрещены" not in rule, rule


def test_ac7_result_key_differs_from_base_rule(rng, monkeypatch):
    """Ключ итога полного набора одной записи `compose` одного дерева при строке базы и при действующей строке — разный.

    Ловит мутацию: константа правила оставлена строкой базы — ключ
    совпадает, итог, посчитанный при запрете `extends`, переиспользуется.
    """
    profile = compose_profile(rng)
    tree = "".join(rng.choices("0123456789abcdef", k=40))
    current = acceptance.report_suite_result_key(tree, profile, True)
    monkeypatch.setattr(acceptance, "COMPOSE_OVERRIDE_RULE", RULE_V4)
    previous = acceptance.report_suite_result_key(tree, profile, True)
    where = f"зерно {rng.seed_value}"
    assert current is not None and previous is not None, where
    assert current != previous, where
