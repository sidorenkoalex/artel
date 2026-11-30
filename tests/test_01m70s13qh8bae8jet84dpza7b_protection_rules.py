"""Функции решения раннера `compose`: защищённость полей записи, ключи `include`/`extends`, `env_file` сервисов, версия правила перекрытия.

Группа: долгоживущий
Красен до реализации: функций `acceptance.compose_protection_refusal`, `acceptance.compose_key_refusal` и `acceptance.compose_env_file_refusal` ещё нет (AttributeError), `COMPOSE_OVERRIDE_RULE` несёт версию не больше 3 и не называет защищённые поля и ссылки.

Малые тесты: функции зовутся напрямую, дерево — временный каталог теста
(`tmp_path`) с обычными файлами и символьными ссылками; ни git, ни БД
пульта, ни процессов. Имена каталогов, файлов и сервисов — из `random` при
каждом запуске; зерно печатается и входит в текст провала.

Ожидание защищённости пути считается той формулой, которую называет
требование 1 SPEC, — `config.is_protected_path(путь, перечень)`: функция
решения обязана совпасть с ней, а не с простым префиксом.
"""
import json
import os
import random
import re
import string
from pathlib import Path

import pytest

from orchestrator import acceptance, config, project_profile

pytestmark = pytest.mark.size("small")

LETTERS = string.ascii_lowercase
FIX_HINT = "no_paths"
SHAPE = "неверная форма поля"
# Литерал версии правила перекрытия на main 4a90f245 (SPEC, требование 8).
RULE_V3 = (
    "3: services -ports +labels +init; networks +internal +labels, default "
    "добавляется; отказ: network_mode, volumes_from, container_name, сеть "
    "external, чужое name сети и тома, driver_opts тома local, сокет Docker "
    "в bind, secrets.file, configs.file; вне дерева прогона: источник bind, "
    "secrets.file, configs.file, build.context (и адрес git), "
    "build.additional_contexts (кроме service:); неверная форма поля; "
    "привилегии: privileged, pid/ipc/userns_mode/cgroup/uts host, "
    "security_opt unconfined/label disable, cap_add, devices, build.ssh, "
    "build.privileged, build.entitlements")


def word(rng, k: int = 6) -> str:
    return "".join(rng.choices(LETTERS, k=k))


@pytest.fixture
def rng():
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    generator = random.Random(seed)
    generator.seed_value = seed
    return generator


def snapshot(root: Path) -> dict:
    """Состав и содержимое дерева (ссылки — их цель), без перехода по ссылкам."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            path = Path(dirpath) / name
            rel = str(path.relative_to(root))
            if path.is_symlink():
                out[rel] = ("link", os.readlink(path))
            elif path.is_file():
                out[rel] = ("file", path.read_bytes())
            else:
                out[rel] = ("dir", None)
    return out


class Tree:
    """Дерево прогона во временном каталоге: каталог записи, свободный каталог, файл вне дерева."""

    def __init__(self, base: Path, rng):
        self.rng = rng
        self.root = (base / f"tree_{word(rng)}").resolve()
        self.outside = (base / f"out_{word(rng)}").resolve()
        self.deploy = f"deploy_{word(rng)}"
        self.free = f"free_{word(rng)}"
        self.compose = f"{self.deploy}/compose_{word(rng)}.yaml"
        self.template = f"{self.deploy}/env_{word(rng)}.template"
        self.free_file = f"{self.free}/plain_{word(rng)}.env"
        self.outside_file = self.outside / f"far_{word(rng)}.env"
        for rel in (self.compose, self.template, self.free_file):
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{word(rng)}=1\n", encoding="utf-8")
        self.outside.mkdir(parents=True)
        self.outside_file.write_text("FAR=1\n", encoding="utf-8")

    def link(self, rel: str, target: str) -> str:
        path = self.root / rel
        path.symlink_to(target)
        return rel


# --------------------------------------------------------------- AC-1

MASK_CASES = ["prefix", "exact", "any_name", "dir_star", "foreign", "only_compose",
              "only_template"]


def perimeter(tree: Tree, case: str) -> tuple:
    compose_name = tree.compose.rsplit("/", 1)[1]
    template_name = tree.template.rsplit("/", 1)[1]
    return {
        "prefix": (f"{tree.deploy}/",),
        "exact": (tree.compose, tree.template),
        "any_name": (f"**/{compose_name}", f"**/{template_name}"),
        "dir_star": (f"{tree.deploy}/**",),
        "foreign": (f"{tree.free}/", f"other_{word(tree.rng)}.yaml"),
        "only_compose": (tree.compose,),
        "only_template": (f"**/{template_name}",),
    }[case]


def assert_names(refusal: str, field: str, path: str, where: str) -> None:
    assert field in refusal, f"{where}: отказ не называет поле {field}: {refusal!r}"
    assert path in refusal, f"{where}: отказ не называет путь {path}: {refusal!r}"
    assert FIX_HINT in refusal and "внести путь" in refusal, \
        f"{where}: нет способа исправить: {refusal!r}"


@pytest.mark.parametrize("case", MASK_CASES)
def test_ac1_protection_by_formula_names_each_unprotected_field(tmp_path, rng, case):
    """Перечень защищённых путей каждого вида — решение совпадает с формулой `is_protected_path` по каждому полю.

    Виды перечня: каталог-префикс, точные пути, маска `**/<имя>`, маска
    `<каталог>/**`, перечень мимо обоих путей, защищено только одно поле.
    Пустая строка — ровно когда оба поля защищены по формуле; иначе текст
    называет каждое незащищённое поле, его путь и способ исправить и не
    называет защищённое поле. Файлы дерева после вызова те же.

    Ловит мутацию: формула защищённости заменена простым префиксом
    (маска `**/<имя>` перестаёт защищать — отказ там, где формула даёт
    «защищён»).
    Ловит мутацию: текст называет оба поля, когда не защищено одно, или
    пропускает второе незащищённое поле.
    """
    tree = Tree(tmp_path, rng)
    protected = perimeter(tree, case)
    before = snapshot(tree.root)
    refusal = acceptance.compose_protection_refusal(
        f"proj{word(rng)}", str(tree.root), tree.compose, tree.template, protected)
    where = f"{case}, перечень {protected}, зерно {rng.seed_value}"
    fields = {"compose_file": tree.compose, "compose_env_template": tree.template}
    bad = {f: p for f, p in fields.items()
           if not config.is_protected_path(p, protected)}
    if not bad:
        assert refusal == "", f"{where}: {refusal!r}"
    else:
        assert refusal, f"{where}: отказа нет"
        for field, path in bad.items():
            assert_names(refusal, field, path, where)
        for field in set(fields) - set(bad):
            assert field not in refusal, \
                f"{where}: отказ называет защищённое поле {field}: {refusal!r}"
    assert snapshot(tree.root) == before, f"{where}: дерево изменено"


SYMLINK_CASES = ["to_free_file", "to_outside_tree", "to_protected_file",
                 "dotdot_outside"]


@pytest.mark.parametrize("case", SYMLINK_CASES)
def test_ac1_template_symlink_and_dotdot_checked_by_realpath(tmp_path, rng, case):
    """Поле шаблона — ссылка под перечнем или путь через `..`: решение по `realpath`, а не по литералу поля.

    Перечень — каталог записи (префикс). Ссылка под ним на файл дерева вне
    перечня и ссылка на файл вне дерева — отказ с полем
    `compose_env_template`; ссылка на файл дерева под перечнем — пусто;
    путь поля `<каталог записи>/../../<файл вне дерева>` (литерал начинается
    с защищённого каталога) — отказ.

    Ловит мутацию: поле записи сверяется литералом пути без `realpath`
    (ссылка под перечнем на чужой файл и путь с `..` проходят).
    """
    tree = Tree(tmp_path, rng)
    protected = (f"{tree.deploy}/",)
    link_rel = f"{tree.deploy}/link_{word(rng)}.template"
    if case == "to_free_file":
        template = tree.link(link_rel, os.path.relpath(
            tree.root / tree.free_file, (tree.root / link_rel).parent))
    elif case == "to_outside_tree":
        template = tree.link(link_rel, str(tree.outside_file))
    elif case == "to_protected_file":
        template = tree.link(link_rel, tree.template.rsplit("/", 1)[1])
    else:
        rel_out = os.path.relpath(tree.outside_file, tree.root / tree.deploy)
        template = f"{tree.deploy}/{rel_out}"
    before = snapshot(tree.root)
    refusal = acceptance.compose_protection_refusal(
        f"proj{word(rng)}", str(tree.root), tree.compose, template, protected)
    where = f"{case}, шаблон {template}, зерно {rng.seed_value}"
    if case == "to_protected_file":
        assert refusal == "", f"{where}: {refusal!r}"
    else:
        assert refusal, f"{where}: отказа нет"
        assert "compose_env_template" in refusal, f"{where}: {refusal!r}"
        assert "compose_file" not in refusal, f"{where}: {refusal!r}"
    assert snapshot(tree.root) == before, f"{where}: дерево изменено"


@pytest.mark.parametrize("case", ["none_perimeter", "empty_project"])
def test_ac1_unresolved_context_or_empty_project_closed(tmp_path, rng, case):
    """Перечень `None` (контекст не разрешился) или пустое имя проекта — непустой отказ при защищённых по виду путях.

    Пути полей лежат в каталоге, который для заданного перечня защищён, —
    отказ даёт только закрытость по умолчанию.

    Ловит мутацию: перечень `None` читается как «перечень по умолчанию» или
    пустой перечень без отказа, пустое имя проекта не проверяется.
    """
    tree = Tree(tmp_path, rng)
    protected = None if case == "none_perimeter" else (f"{tree.deploy}/",)
    project = f"proj{word(rng)}" if case == "none_perimeter" else ""
    refusal = acceptance.compose_protection_refusal(
        project, str(tree.root), tree.compose, tree.template, protected)
    assert refusal, f"{case}: отказа нет, зерно {rng.seed_value}"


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


def test_ac7_rule_version_bumped_and_names_new_rules():
    """`COMPOSE_OVERRIDE_RULE` — новая версия, больше 3, называет защищённые поля и ссылки.

    Ловит мутацию: правила добавлены, а строка версии не изменена (или
    номер не увеличен) — итоги, сохранённые до правил, переиспользуются;
    строка не называет `compose_env_template` или `env_file`.
    """
    rule = acceptance.COMPOSE_OVERRIDE_RULE
    assert rule != RULE_V3
    match = re.match(r"(\d+): ", rule)
    assert match and int(match.group(1)) > 3, rule[:40]
    for wordform in ("compose_file", "compose_env_template", "include",
                     "extends", "env_file"):
        assert wordform in rule, f"нет {wordform}: {rule}"


def test_ac7_result_key_differs_from_previous_rule(rng, monkeypatch):
    """Ключ итога полного набора одной записи `compose` и одного дерева при прежнем литерале правила и при действующем — разный.

    Ловит мутацию: версия правила не входит в ключ итога или константа
    оставлена прежней — ключ совпадает, старый итог переиспользуется.
    """
    profile = compose_profile(rng)
    tree = "".join(rng.choices("0123456789abcdef", k=40))
    current = acceptance.report_suite_result_key(tree, profile, True)
    monkeypatch.setattr(acceptance, "COMPOSE_OVERRIDE_RULE", RULE_V3)
    previous = acceptance.report_suite_result_key(tree, profile, True)
    where = f"зерно {rng.seed_value}"
    assert current is not None and previous is not None, where
    assert current != previous, where


# --------------------------------------------------------------- AC-9

KEY_REFUSED = [
    ("include", "include:\n  - other.yaml"),
    ("extends", "    extends:\n      service: base"),
    ("include", "  - include: x.yaml"),
    ("extends", "  @SVC@: {extends: {file: a.yaml}}"),
    ("include", "x-top: {a: b, include: y}"),
    ("include", '"include": ['),
    ("extends", "    'extends': base"),
    ("include", "? include"),
    ("include", "    # include: x"),
]
KEY_ALLOWED = [
    '    command: ["pytest", "--include-x"]',
    "x-include:\n  a: b",
    "    a.extends: b",
    "    my_include: b",
    "Include:\n  - other.yaml",
    "includes:\n  - other.yaml",
    "    image: busybox",
]


def compose_text(rng, inserted: str) -> tuple:
    """(текст `compose_file`, номер первой строки вставки с 1) — вставка среди служебных строк без цифр."""
    svc = f"svc{word(rng)}"
    head = ["services:", f"  {svc}:", "    image: busybox"]
    head += [f"    working_dir: /w{word(rng)}" for _ in range(rng.randrange(0, 5))]
    tail = [f"  db{word(rng)}:", "    image: postgres"]
    lines = head + inserted.replace("@SVC@", svc).split("\n") + tail
    return "\n".join(lines) + "\n", len(head) + 1


@pytest.mark.parametrize("key, inserted", KEY_REFUSED)
def test_ac9_key_forms_refused_with_key_and_line(rng, key, inserted):
    """Ключ `include`/`extends` в любой форме правила — отказ с ключом и номером строки.

    Формы: верхний `include:`, `extends:` на отступе, элемент списка,
    потоковая `{extends: …}`, `, include:` в потоковой форме, JSON
    `"include":`, `'extends':`, явный ключ `? include`, комментарий
    `# include: x`. Номер строки — с 1, вставка — после случайного числа
    служебных строк.

    Ловит мутацию: граница слова не проверяется (`x-include:` принят за
    ключ) или проверяется по `\\b` (`a.extends:` принят за ключ).
    Ловит мутацию: ключ ищется только на нулевом отступе или только в
    блочной форме — потоковая, кавычечная форма и комментарий проходят.
    """
    text, line = compose_text(rng, inserted)
    refusal = acceptance.compose_key_refusal(text)
    where = f"{inserted!r}, строка {line}, зерно {rng.seed_value}"
    assert refusal, f"{where}: отказа нет"
    assert key in refusal, f"{where}: {refusal!r}"
    assert re.search(rf"(?<!\d){line}(?!\d)", refusal), f"{where}: {refusal!r}"


@pytest.mark.parametrize("inserted", KEY_ALLOWED)
def test_ac9_non_key_words_allowed(rng, inserted):
    """Слово `include`/`extends` не ключом правила — пустая строка.

    Случаи: аргумент `--include-x` без двоеточия, `x-include:`,
    `a.extends:`, `my_include:`, `Include:` с заглавной, `includes:`, текст
    без этих слов.

    Ловит мутацию: граница слова не проверяется (`x-include:` принят за
    ключ) или проверяется по `\\b` (`a.extends:` принят за ключ).
    Ловит мутацию: поиск без учёта регистра (`Include:` отказан).
    """
    text, _line = compose_text(rng, inserted)
    refusal = acceptance.compose_key_refusal(text)
    assert refusal == "", f"{inserted!r}, зерно {rng.seed_value}: {refusal!r}"


# --------------------------------------------------------------- AC-10

ENV_CASES = [
    # (случай, ожидается отказ, текст формы)
    ("in_tree_outside_perimeter", True, False),
    ("outside_tree", True, False),
    ("outside_tree_dotdot", True, False),
    ("relative_path", True, False),
    ("braced_variable", True, False),
    ("bare_variable", True, False),
    ("required_false_outside", True, False),
    ("string_element", True, True),
    ("extra_key", True, True),
    ("no_path", True, True),
    ("path_not_string", True, True),
    ("perimeter_prefix", False, False),
    ("perimeter_exact", False, False),
    ("equals_compose_env_file", False, False),
    ("format_raw_inside", False, False),
    ("format_raw_outside", True, False),
]


def env_case(tree: Tree, case: str, env_rel: str) -> tuple:
    """(элемент `env_file`, перечень, путь для текста отказа или None)."""
    root = str(tree.root)
    inside = f"{root}/{tree.deploy}/vars_{word(tree.rng)}.env"
    free = f"{root}/{tree.free_file}"
    prefix = (f"{tree.deploy}/",)
    if case == "in_tree_outside_perimeter":
        return {"path": free, "required": True}, prefix, free
    if case == "outside_tree":
        path = str(tree.outside_file)
        return {"path": path, "required": True}, prefix, path
    if case == "outside_tree_dotdot":
        path = f"{root}/{tree.deploy}/../../{tree.outside_file.parent.name}/" \
               f"{tree.outside_file.name}"
        return {"path": path, "required": True}, prefix, path
    if case == "relative_path":
        path = f"{tree.deploy}/vars.env"
        return {"path": path, "required": True}, prefix, path
    if case == "braced_variable":
        path = f"{root}/{tree.deploy}/${{EFV}}/y.env"
        return {"path": path, "required": True}, prefix, path
    if case == "bare_variable":
        path = f"{root}/{tree.deploy}/$EFV.env"
        return {"path": path, "required": True}, prefix, path
    if case == "required_false_outside":
        return {"path": free, "required": False}, prefix, free
    if case == "string_element":
        return inside, prefix, None
    if case == "extra_key":
        return {"path": inside, "required": True, "extra": 1}, prefix, None
    if case == "no_path":
        return {"required": True}, prefix, None
    if case == "path_not_string":
        return {"path": 5, "required": True}, prefix, None
    if case == "perimeter_prefix":
        return {"path": inside, "required": True}, prefix, None
    if case == "perimeter_exact":
        rel = inside[len(root) + 1:]
        return {"path": inside, "required": True}, (rel,), None
    if case == "equals_compose_env_file":
        return ({"path": f"{root}/{env_rel}", "required": True},
                (f"{tree.free}/",), None)
    if case == "format_raw_inside":
        return {"path": inside, "required": True, "format": "raw"}, prefix, None
    if case == "format_raw_outside":
        return {"path": free, "required": True, "format": "raw"}, prefix, free
    raise ValueError(f"неизвестный случай {case}")


@pytest.mark.parametrize("case, refused, shape", ENV_CASES)
def test_ac10_env_file_elements_decided_per_service(tmp_path, rng, case, refused,
                                                    shape):
    """Элемент `env_file` одного сервиса среди годных — решение по форме, переменной, дереву и перечню.

    Вывод `config --no-interpolate` (словарь) несёт несколько сервисов:
    сервис без `env_file`, сервис с годным элементом под перечнем и сервис
    случая. Отказ называет сервис случая и путь; элемент иной формы
    (строка, лишний ключ, нет `path`, `path` не строка) — текст «неверная
    форма поля» с именем сервиса. Под перечнем, равный `compose_env_file`,
    `format: raw` под перечнем — пусто. Файлы дерева после вызова те же.

    Ловит мутацию: лишний ключ элемента `env_file` не проверяется.
    Ловит мутацию: путь `env_file` вне дерева пропускается (в том числе
    через `..`, если сверка без `realpath`).
    Ловит мутацию: путь с переменной сверяется как обычный (`${EFV}` под
    защищённым каталогом проходит).
    Ловит мутацию: путь сверяется простым префиксом, а не
    `is_protected_path` (относительный путь проходит).
    Ловит мутацию: `required: false` снимает проверку пути.
    """
    tree = Tree(tmp_path, rng)
    env_rel = f"{tree.deploy}/.env.{word(rng)}"
    (tree.root / env_rel).write_text("COPY=1\n", encoding="utf-8")
    element, protected, named_path = env_case(tree, case, env_rel)
    good = f"{tree.root}/{tree.deploy}/good_{word(rng)}.env"
    services = {f"plain{word(rng)}": {"image": "busybox"},
                f"good{word(rng)}": {"env_file": [{"path": good,
                                                   "required": True}]}}
    target = f"case{word(rng)}"
    services[target] = {"image": "busybox", "env_file": [element]}
    order = list(services.items())
    rng.shuffle(order)
    cfg = {"name": f"artel-{word(rng)}", "services": dict(order)}
    if case in ("perimeter_exact", "equals_compose_env_file"):
        # Точный перечень: годный сервис — своим путём; копия
        # `compose_env_file` под перечень не входит.
        protected = protected + (good[len(str(tree.root)) + 1:],)
    before = snapshot(tree.root)
    cfg_before = json.dumps(cfg, sort_keys=True)
    refusal = acceptance.compose_env_file_refusal(cfg, str(tree.root), env_rel,
                                                  protected)
    where = f"{case}: {element!r}, перечень {protected}, зерно {rng.seed_value}"
    if not refused:
        assert refusal == "", f"{where}: {refusal!r}"
    else:
        assert refusal, f"{where}: отказа нет"
        assert target in refusal, f"{where}: сервис не назван: {refusal!r}"
        if shape:
            assert SHAPE in refusal, f"{where}: {refusal!r}"
        else:
            assert named_path in refusal, f"{where}: путь не назван: {refusal!r}"
    assert snapshot(tree.root) == before, f"{where}: дерево изменено"
    assert json.dumps(cfg, sort_keys=True) == cfg_before, f"{where}: вывод изменён"


def test_ac10_none_perimeter_closed(tmp_path, rng):
    """Перечень `None` — непустой отказ и при элементе, годном для каталога записи.

    Ловит мутацию: перечень `None` читается как пустой перечень без отказа
    (сервис без `env_file` или путь копии проходят без контекста проекта).
    """
    tree = Tree(tmp_path, rng)
    env_rel = f"{tree.deploy}/.env.{word(rng)}"
    path = f"{tree.root}/{tree.deploy}/vars.env"
    cfg = {"services": {f"svc{word(rng)}": {"env_file": [
        {"path": path, "required": True}]}}}
    refusal = acceptance.compose_env_file_refusal(cfg, str(tree.root), env_rel,
                                                  None)
    assert refusal, f"зерно {rng.seed_value}"
