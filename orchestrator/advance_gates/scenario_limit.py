"""Предел сценариев в тестах задачи — чистые функции правил (SPEC
01M91CA9C5EH3P95VG355225VK; ADR-0033, поправка 02.12.2026, пп. А2, А4).

Перечень записи проекта (`record_rules`), признак сценария у тестовой
функции (`scenario_functions`), число вариантов `parametrize`
(`variant_count`), раздел SPEC «Долгоживущие сценарии» (`spec_declaration`,
`declared`), решение о пределе (`limit_findings`), узел проверки по тройкам
диффа (`scenario_findings`) и решение гейта (`gate_refusal`,
`counted_detail`). Входы — аргументы, выходы — значения: ни git, ни
журнала, ни файлов, ни процессов.

Чтение ветки (`branch_verdict`), условия проверки (`gate_setup`), запись
объявления на гейте SPEC (`approve_declaration`) и гейт переходов
(`scenario_gate`) — SPEC 01M937CTE780M4NFB842NJQCYV (ТА1б).
"""
import ast
import functools
import keyword
import re

from scripts import guard

from .. import gitcmd, repo_context, store, targets, test_lint, workspace
from ._base import GateRefusal
from .test_integrity import _pair

RECORD_FIELD = "scenarios"
DECLARED_ACTION = "объявлены долгоживущие сценарии"
COUNTED_ACTION = "сценарии тестов задачи посчитаны"
DEFAULT_LIMIT = 2
SECTION = "Долгоживущие сценарии"
LIMIT_MARKER = "Предел сценариев:"
VARIANTS_MARKER = "Предел вариантов:"
DECLARED_NONE = "нет"
REFUSAL_ACTION = "переход отклонён: предел сценариев"
GIT_REFUSAL_ACTION = "переход отклонён: предел сценариев — git не ответил"
RECORD_REFUSAL_ACTION = ("переход отклонён: предел сценариев — перечень "
                         "записи проекта")

_RECORD_PREFIX = f"поле {RECORD_FIELD} записи проекта: "
_NAME_LISTS = ("fixtures", "sandboxes", "launchers")
_MAX_VARIANTS = "max_variants"
_TESTS_PACKAGE = "tests"
_TEST_PREFIX = "test_"
_PYTEST_FIXTURE = "pytest.fixture"
_PYTEST_USEFIXTURES = "pytest.mark.usefixtures"
_SETUP_METHODS = ("setUp", "setUpClass")
_SPEC_CRITERIA_SECTION = "Критерии приёмки"
_SECTION_ERROR = f"раздел «{SECTION}»: "
_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


# --- перечень записи (требование 2) ---------------------------------------

def _is_identifier(value) -> bool:
    return isinstance(value, str) and value.isidentifier() and \
        not keyword.iskeyword(value)


def _is_dotted(value) -> bool:
    return isinstance(value, str) and all(
        _is_identifier(part) for part in value.split("."))


def _name_list_problem(field: str, value) -> str | None:
    if not isinstance(value, list):
        return f"{field} — ожидается список имён"
    valid = _is_dotted if field == "launchers" else _is_identifier
    for item in value:
        if not valid(item):
            kind = "точечное имя" if field == "launchers" else \
                "идентификатор Python"
            return f"{field} — элемент {item!r} не {kind}"
    repeated = sorted({item for item in value if value.count(item) > 1})
    if repeated:
        return f"{field} — повтор элемента {repeated[0]!r}"
    return None


def record_rules(entry: dict) -> tuple[dict | None, str | None]:
    """(правила, причина) по словарю записи проекта: поля `scenarios` нет —
    `(None, None)`; поле годно — `(правила, None)`; негодно — `(None,
    причина)` с началом «поле scenarios записи проекта: » и именем
    подполя."""
    if RECORD_FIELD not in entry:
        return None, None
    value = entry[RECORD_FIELD]
    if not isinstance(value, dict):
        return None, (f"{_RECORD_PREFIX}ожидается отображение с подполями "
                      f"{', '.join(_NAME_LISTS)}, {_MAX_VARIANTS}")
    for key in value:
        if key not in (*_NAME_LISTS, _MAX_VARIANTS):
            return None, f"{_RECORD_PREFIX}неизвестное подполе {key}"
    rules: dict = {}
    for field in _NAME_LISTS:
        items = value.get(field, [])
        problem = _name_list_problem(field, items)
        if problem:
            return None, _RECORD_PREFIX + problem
        rules[field] = tuple(items)
    limit = value.get(_MAX_VARIANTS)
    # `type(...) is int`: булево — подкласс `int`, а `"2"` и `2.0` принял
    # бы `int(...)`; запись несёт число, не то, что к нему приводится.
    if limit is not None and not (type(limit) is int and limit >= 1):
        return None, (f"{_RECORD_PREFIX}{_MAX_VARIANTS} — ожидается целое "
                      f"не меньше 1, а не {limit!r}")
    rules[_MAX_VARIANTS] = limit
    return rules, None


# --- признак сценария (требование 3) ----------------------------------------

def _dotted(node) -> str:
    """Точечное имя цепочки Name/Attribute; пустая строка — не цепочка."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        head = _dotted(node.value)
        return f"{head}.{node.attr}" if head else ""
    return ""


def _module_bindings(body: list) -> dict:
    """{имя: узел определения либо точечное имя импорта} уровня модуля по
    порядку файла — последнее связывание побеждает, как у интерпретатора."""
    bindings: dict = {}
    for node in body:
        if isinstance(node, (*_FUNCTIONS, ast.ClassDef)):
            bindings[node.name] = node
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    bindings[alias.asname] = alias.name
                else:
                    head = alias.name.split(".", 1)[0]
                    bindings[head] = head
        elif isinstance(node, ast.ImportFrom) and not node.level and \
                node.module:
            for alias in node.names:
                if alias.name != "*":
                    bindings[alias.asname or alias.name] = \
                        f"{node.module}.{alias.name}"
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [
                node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    bindings.pop(target.id, None)
    return bindings


def _params(func) -> list[str]:
    args = func.args
    return [a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)]


class _Module:
    """Файл тестов в разборе: путь, дерево, привязки уровня модуля и
    псевдонимы pytest — контекст, в котором судится его определение."""

    def __init__(self, path: str, tree: ast.Module):
        self.path = path
        self.tree = tree
        self.bindings = _module_bindings(tree.body)
        self.aliases = test_lint.pytest_aliases(tree)

    def expand(self, dotted: str) -> str:
        """Точечное имя с раскрытым импортом первого звена."""
        head, _sep, rest = dotted.partition(".")
        bound = self.bindings.get(head)
        if not isinstance(bound, str):
            return dotted
        return f"{bound}.{rest}" if rest else bound

    def pytest_name(self, node) -> str:
        """Точечное имя декоратора/марки с раскрытым псевдонимом pytest."""
        dotted = _dotted(node.func if isinstance(node, ast.Call) else node)
        head, _sep, rest = dotted.partition(".")
        bound = self.aliases.get(head)
        if not dotted or bound is None:
            return dotted
        return f"{bound}.{rest}" if rest else bound

    def is_fixture(self, func) -> bool:
        return any(self.pytest_name(d) == _PYTEST_FIXTURE
                   for d in func.decorator_list)

    def is_autouse(self, func) -> bool:
        return any(isinstance(d, ast.Call)
                   and self.pytest_name(d) == _PYTEST_FIXTURE
                   and any(kw.arg == "autouse"
                           and isinstance(kw.value, ast.Constant)
                           and kw.value.value is True for kw in d.keywords)
                   for d in func.decorator_list)

    def usefixtures(self, marks) -> list[str]:
        return [arg.value for mark in marks if isinstance(mark, ast.Call)
                and self.pytest_name(mark) == _PYTEST_USEFIXTURES
                for arg in mark.args
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]


def _chain_text(chain: list[str]) -> str:
    text = f"песочница {chain[-1]}"
    return text if len(chain) == 1 else f"{text} ({' → '.join(chain)})"


class _Judge:
    """Признак сценария по правилам записи: разрешение имён через модули
    пакета `tests` из `load` и память исходов с защитой от циклов."""

    def __init__(self, rules: dict, load):
        self.fixtures = set(rules["fixtures"])
        self.sandboxes = set(rules["sandboxes"])
        self.launchers = set(rules["launchers"])
        self.load = load
        self.modules: dict = {}
        self.done: dict = {}
        self.active: set = set()
        self.cut = False

    def _memo(self, key, compute):
        """Исход `compute()` с памятью; ключ в обходе — «признака нет».
        Отрицательный исход, посчитанный при оборванном цикле, не
        запоминается: узел внутри цикла мог бы получить признак иным путём."""
        if key in self.done:
            return self.done[key]
        if key in self.active:
            self.cut = True
            return None
        self.active.add(key)
        outer, self.cut = self.cut, False
        try:
            result = compute()
        finally:
            self.active.discard(key)
        if result is not None or not self.cut:
            self.done[key] = result
        self.cut = outer or self.cut
        return result

    def add(self, path: str, tree: ast.Module) -> _Module:
        self.modules[path] = _Module(path, tree)
        return self.modules[path]

    def module(self, path: str) -> _Module | None:
        if path not in self.modules:
            text = self.load(path) if self.load is not None else None
            tree = None
            if text is not None:
                try:
                    tree = ast.parse(text)
                except (SyntaxError, ValueError):
                    tree = None
            self.modules[path] = None if tree is None else _Module(path, tree)
        return self.modules[path]

    # Разрешение имени: пара (контекст модуля, узел определения) либо None.

    def resolve_name(self, ctx: _Module, name: str, seen=frozenset()):
        bound = ctx.bindings.get(name)
        if isinstance(bound, ast.AST):
            return ctx, bound
        if isinstance(bound, str) and (ctx.path, name) not in seen:
            return self.resolve_dotted(bound, seen | {(ctx.path, name)})
        return None

    def resolve_dotted(self, dotted: str, seen=frozenset()):
        parts = dotted.split(".")
        if parts[0] != _TESTS_PACKAGE or len(parts) < 3:
            return None
        ctx = self.module("/".join(parts[:-1]) + ".py")
        return None if ctx is None else self.resolve_name(ctx, parts[-1],
                                                          seen)

    def resolve_expr(self, ctx: _Module, node):
        dotted = _dotted(node)
        if not dotted:
            return None
        head, _sep, rest = dotted.partition(".")
        if not rest:
            return self.resolve_name(ctx, head)
        bound = ctx.bindings.get(head)
        return self.resolve_dotted(f"{bound}.{rest}") if isinstance(
            bound, str) else None

    # Классы-песочницы.

    def sandbox_chain(self, ctx: _Module, cls: ast.ClassDef):
        """[класс, …, элемент перечня] наследования до песочницы либо
        None."""
        return self._memo(("class", ctx.path, id(cls)),
                          lambda: self._sandbox_chain(ctx, cls))

    def _sandbox_chain(self, ctx: _Module, cls: ast.ClassDef):
        if cls.name in self.sandboxes:
            return [cls.name]
        for base in cls.bases:
            sub = self.read_chain(ctx, base)
            if sub:
                return [cls.name] + sub
        return None

    def read_chain(self, ctx: _Module, node):
        """Цепочка песочницы, которую даёт чтение имени или атрибута."""
        resolved = self.resolve_expr(ctx, node)
        if resolved is not None:
            owner, found = resolved
            return self.sandbox_chain(owner, found) if isinstance(
                found, ast.ClassDef) else None
        dotted = _dotted(node)
        last = ctx.expand(dotted).rsplit(".", 1)[-1] if dotted else ""
        return [last] if last in self.sandboxes else None

    # Тела функций.

    def body_reason(self, ctx: _Module, func, owner):
        return self._memo(("body", ctx.path, id(func)),
                          lambda: self._body_reason(ctx, func, owner))

    def _body_reason(self, ctx: _Module, func, owner):
        for stmt in func.body:
            for node in ast.walk(stmt):
                reason = self._node_reason(ctx, node, owner)
                if reason:
                    return reason
        return None

    def _node_reason(self, ctx: _Module, node, owner):
        if isinstance(node, ast.Call):
            dotted = _dotted(node.func)
            if dotted and ctx.expand(dotted) in self.launchers:
                return f"запуск {ctx.expand(dotted)}"
            func = node.func
            if isinstance(func, ast.Name):
                helper = ctx.bindings.get(func.id)
                if isinstance(helper, _FUNCTIONS) and \
                        not helper.name.startswith(_TEST_PREFIX):
                    sub = self.body_reason(ctx, helper, None)
                    return f"помощник {helper.name}: {sub}" if sub else None
            elif isinstance(func, ast.Attribute) and owner is not None and \
                    isinstance(func.value, ast.Name) and \
                    func.value.id == "self":
                for item in owner.body:
                    if isinstance(item, _FUNCTIONS) and \
                            item.name == func.attr:
                        sub = self.body_reason(ctx, item, owner)
                        return f"метод {item.name}: {sub}" if sub else None
            return None
        if isinstance(node, (ast.Name, ast.Attribute)) and \
                isinstance(node.ctx, ast.Load):
            chain = self.read_chain(ctx, node)
            return _chain_text(chain) if chain else None
        return None

    # Фикстуры.

    def fixture_reason(self, ctx: _Module, name: str, owner):
        if name in self.fixtures:
            return f"фикстура {name}"
        found = None
        if owner is not None:
            found = next(((ctx, item, owner) for item in owner.body
                          if isinstance(item, _FUNCTIONS)
                          and item.name == name and ctx.is_fixture(item)),
                         None)
        if found is None:
            resolved = self.resolve_name(ctx, name)
            if resolved is not None and isinstance(resolved[1], _FUNCTIONS) \
                    and resolved[0].is_fixture(resolved[1]):
                found = (*resolved, None)
        if found is None:
            return None
        sub = self.fixture_def_reason(*found)
        return f"фикстура {name}: {sub}" if sub else None

    def fixture_def_reason(self, ctx: _Module, func, owner):
        return self._memo(("fixture", ctx.path, id(func)),
                          lambda: self._fixture_def_reason(ctx, func, owner))

    def _fixture_def_reason(self, ctx: _Module, func, owner):
        for param in _params(func):
            reason = self.fixture_reason(ctx, param, owner)
            if reason:
                return reason
        return self.body_reason(ctx, func, owner)

    # Тестовая функция.

    def test_reason(self, ctx: _Module, func, owner):
        if owner is not None:
            chain = self.sandbox_chain(ctx, owner)
            if chain:
                return f"класс {owner.name}: {_chain_text(chain)}"
        for param in _params(func):
            reason = self.fixture_reason(ctx, param, owner)
            if reason:
                return reason
        marks = list(func.decorator_list)
        if owner is not None:
            marks += owner.decorator_list + test_lint.pytestmark_marks(
                owner.body)
        marks += test_lint.pytestmark_marks(ctx.tree.body)
        for name in ctx.usefixtures(marks):
            reason = self.fixture_reason(ctx, name, owner)
            if reason:
                return f"марка usefixtures: {reason}"
        autouse = [(item, None) for item in ctx.tree.body
                   if isinstance(item, _FUNCTIONS)]
        if owner is not None:
            autouse += [(item, owner) for item in owner.body
                        if isinstance(item, _FUNCTIONS)]
        for item, item_owner in autouse:
            if ctx.is_fixture(item) and ctx.is_autouse(item):
                reason = self.fixture_def_reason(ctx, item, item_owner)
                if reason:
                    return f"autouse-фикстура {item.name}: {reason}"
        reason = self.body_reason(ctx, func, owner)
        if reason:
            return reason
        if owner is not None:
            for item in owner.body:
                if isinstance(item, _FUNCTIONS) and \
                        item.name in _SETUP_METHODS:
                    reason = self.body_reason(ctx, item, owner)
                    if reason:
                        return f"{item.name} класса {owner.name}: {reason}"
        return None


def scenario_functions(source: str, path: str, rules: dict,
                       load=None) -> dict[str, str]:
    """{имя тестовой функции («функция» либо «Класс::метод»): причина} —
    функции файла `path` с признаком сценария по правилам `rules`. `load` —
    «путь модуля пакета tests (`tests/<модуль>.py`) → текст либо None».
    `SyntaxError` разбора `source` пробрасывается."""
    tree = ast.parse(source)
    judge = _Judge(rules, load)
    ctx = judge.add(path, tree)
    tests: dict = {}
    # Те же имена, что у `guard.qualified_test_methods`, но с узлом класса:
    # признак зависит от класса-владельца.
    for node in tree.body:
        if isinstance(node, _FUNCTIONS) and node.name.startswith(_TEST_PREFIX):
            tests[node.name] = (node, None)
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, _FUNCTIONS) and \
                        item.name.startswith(_TEST_PREFIX):
                    tests[f"{node.name}{guard.TEST_NAME_SEP}{item.name}"] = (
                        item, node)
    found = {}
    for name, (func, owner) in tests.items():
        reason = judge.test_reason(ctx, func, owner)
        if reason:
            found[name] = reason
    return found


# --- число вариантов (требование 4) -------------------------------------------

@functools.lru_cache(maxsize=4)
def _variant_marks(source: str) -> dict:
    return guard.parametrize_variants(source)


@functools.lru_cache(maxsize=4)
def _module_literal_lengths(source: str) -> dict:
    """{имя: длина литерала списка/кортежа} имён уровня модуля, которым
    литерал присвоен ровно один раз; иное присваивание — длина `None`."""
    counts: dict = {}
    lengths: dict = {}
    for node in ast.parse(source).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and \
                node.value is not None:
            targets = node.targets if isinstance(node, ast.Assign) else [
                node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    counts[target.id] = counts.get(target.id, 0) + 1
                    lengths[target.id] = len(node.value.elts) if isinstance(
                        node.value, (ast.List, ast.Tuple)) else None
    return {name: lengths[name] if count == 1 else None
            for name, count in counts.items()}


def _mark_length(mark, literals: dict) -> int | None:
    if guard.PARAMETRIZE_VARIANTS_SLOT in mark.frame:
        return len(mark.variants)
    call = ast.parse(mark.frame, mode="eval").body
    argument = call.args[1] if len(call.args) > 1 else next(
        (kw.value for kw in call.keywords if kw.arg == "argvalues"), None)
    if isinstance(argument, ast.Name):
        return literals.get(argument.id)
    return None


def variant_count(source: str, name: str) -> int | None:
    """Произведение длин списков вариантов всех марок `parametrize`,
    действующих на функцию `name`; без марок — 1; число не определено —
    `None`."""
    marks = _variant_marks(source).get(name, ())
    if not marks:
        return 1
    literals = _module_literal_lengths(source)
    total = 1
    for mark in marks:
        length = _mark_length(mark, literals)
        if length is None:
            return None
        total *= length
    return total


# --- раздел SPEC «Долгоживущие сценарии» (требование 5) -----------------------

_DASH = r"[—–-]"
_ITEM_HEAD = re.compile(r"(?:[-*] )?(?:AC-\d|Предел сценариев|Предел вариантов)")
_CRITERION_ITEM = re.compile(
    rf"(?:[-*] )?AC-(\d+)(?:\s*:|\s+{_DASH})\s*(\S.*)?$")
_LIMIT_ITEM = re.compile(
    r"(?:[-*] )?(Предел сценариев|Предел вариантов)(:?)\s*(.*)$")
_LIMIT_VALUE = re.compile(rf"(\S+)\s+{_DASH}\s+\S")
_LIMIT_WORDS = (LIMIT_MARKER.rstrip(":"), VARIANTS_MARKER.rstrip(":"))


def _parse_items(lines) -> tuple[list, list, dict, list]:
    """(пункты как есть, номера критериев по порядку, {слова предела:
    [число либо None]}, ошибки формы) строк раздела."""
    items: list = []
    criteria: list = []
    limits: dict = {words: [] for words in _LIMIT_WORDS}
    errors: list = []
    for raw in lines:
        line = raw.rstrip()
        if not _ITEM_HEAD.match(line):
            continue
        items.append(line)
        limit = _LIMIT_ITEM.match(line)
        if limit is None:
            criterion = _CRITERION_ITEM.match(line)
            if criterion is None or not criterion.group(2):
                errors.append(f"пункт критерия без связки «{line}» — форма "
                              f"«AC-<n> — <связка>»")
            else:
                criteria.append(int(criterion.group(1)))
            continue
        words, colon, rest = limit.groups()
        if not colon:
            errors.append(f"пункт «{line}» без двоеточия после слов "
                          f"«{words}»")
            continue
        value = _LIMIT_VALUE.match(rest)
        token = value.group(1) if value else rest.split(" ", 1)[0]
        # Только ASCII: `str.isdigit` верна и для «²» (`int` его не берёт)
        # и для цифр других письменностей («٣» `int` читает как 3).
        number = int(token) if token.isascii() and token.isdigit() else None
        least = DEFAULT_LIMIT + 1 if words == _LIMIT_WORDS[0] else 1
        if number is None or number < least:
            errors.append(f"число пункта «{line}» — не целое не меньше "
                          f"{least}")
            number = None
        if value is None:
            errors.append(f"пункт «{line}» без обоснования — форма "
                          f"«{words}: <k> — <обоснование>»")
        limits[words].append(number)
    return items, criteria, limits, errors


def _first_number(values: list):
    return next((v for v in values if v is not None), None)


def spec_declaration(spec_text: str) -> tuple[str, list[str]]:
    """(текст записи, ошибки) раздела «Долгоживущие сценарии» SPEC: пункты
    как есть по строке; без пунктов — `DECLARED_NONE`; при ошибках — пустая
    строка."""
    body = guard.section_body(spec_text, SECTION)
    items, criteria, limits, errors = _parse_items(body.splitlines())
    known = {int(n) for n in guard.AC_ITEM.findall(
        guard.section_body(spec_text, _SPEC_CRITERIA_SECTION))}
    for number in sorted({n for n in criteria if criteria.count(n) > 1}):
        errors.append(f"критерий AC-{number} назван дважды")
    for number in sorted(set(criteria) - known):
        errors.append(f"критерия AC-{number} нет среди пунктов раздела "
                      f"«{_SPEC_CRITERIA_SECTION}»")
    for words, values in limits.items():
        if len(values) > 1:
            errors.append(f"вторая строка «{words}»")
    limit = _first_number(limits[_LIMIT_WORDS[0]]) or DEFAULT_LIMIT
    if len(set(criteria)) > limit:
        errors.append(f"критериев {len(set(criteria))} при пределе {limit} — "
                      f"больше называет только строка «{LIMIT_MARKER} <k> — "
                      f"<обоснование>»")
    if errors:
        return "", [_SECTION_ERROR + error for error in errors]
    return ("\n".join(items) if items else DECLARED_NONE), []


def declared(detail: str) -> tuple[set[int], int, int | None]:
    """(критерии, предел сценариев, предел вариантов либо None) текста
    записи `spec_declaration`."""
    _items, criteria, limits, _errors = _parse_items(detail.splitlines())
    return (set(criteria),
            _first_number(limits[_LIMIT_WORDS[0]]) or DEFAULT_LIMIT,
            _first_number(limits[_LIMIT_WORDS[1]]))


# --- решение о пределе (требование 6) -----------------------------------------

_CRITERION_LABEL = re.compile(r"test_ac(\d+)_")


def limit_findings(scenarios: list, declaration: str,
                   max_variants: int | None) -> list[str]:
    """Находки предела по сценариям `(узел, причина, число вариантов,
    добавлена)` в порядке диффа: число сценариев первым, затем по сценариям
    в порядке входа."""
    criteria, limit, declared_variants = declared(declaration)
    variants_limit = declared_variants if declared_variants is not None \
        else max_variants
    findings = []
    if len(scenarios) > limit:
        findings.append(f"сценариев {len(scenarios)} при пределе {limit}")
    for node, _reason, variants, added in scenarios:
        if added:
            name = node.rsplit(guard.TEST_NAME_SEP, 1)[-1]
            label = _CRITERION_LABEL.match(name)
            if label is None:
                findings.append(
                    f"{node}: сценарий без метки критерия — долгоживущий "
                    f"сценарий носит имя `test_ac<n>_…` критерия, названного "
                    f"в разделе SPEC «{SECTION}»")
            elif int(label.group(1)) not in criteria:
                findings.append(
                    f"{node}: сценарий критерия AC-{label.group(1)}, которого "
                    f"раздел SPEC «{SECTION}» не называет")
        if variants_limit is None:
            continue
        if variants is None:
            if added:
                findings.append(
                    f"{node}: число вариантов parametrize не определяется по "
                    f"тексту — перечисли варианты литералом списка в самой "
                    f"марке")
        elif variants > variants_limit:
            findings.append(f"{node}: вариантов parametrize {variants} при "
                            f"пределе {variants_limit}")
    return findings


# --- узел проверки (требование 7) ---------------------------------------------

def scenario_findings(triples: list, rules: dict, declaration: str,
                      load=None) -> tuple[list[str], list[str], int]:
    """(находки, строки сценариев «<узел> — <причина>», число судимых
    функций) по тройкам (путь головы, текст базы либо None, текст
    головы)."""
    findings: list = []
    lines: list = []
    entries: list = []
    judged = 0
    for path, base, head in triples:
        try:
            tree = ast.parse(head)
        except SyntaxError as exc:
            findings.append(f"{path}: файл не разбирается: {exc.msg} "
                            f"(строка {exc.lineno})")
            continue
        tests = guard.qualified_test_methods(head)
        base_tests = guard.qualified_test_methods(base)
        found = scenario_functions(head, path, rules, load)
        for name, _func in test_lint._changed_functions(tree, base):
            if name not in tests:
                continue
            judged += 1
            if name not in found:
                continue
            node = f"{path}{guard.TEST_NAME_SEP}{name}"
            entries.append((node, found[name], variant_count(head, name),
                            name not in base_tests))
            lines.append(f"{node} — {found[name]}")
    findings += limit_findings(entries, declaration, rules[_MAX_VARIANTS])
    return findings, lines, judged


# --- решение гейта (требование 8) ---------------------------------------------

def counted_detail(scenarios: list[str], judged: int, limit: int) -> str:
    """Текст записи счёта сценариев."""
    text = (f"сценариев {len(scenarios)} из {judged} добавленных и "
            f"изменённых тестовых функций tests/ при пределе {limit}")
    return f"{text}: {'; '.join(scenarios)}" if scenarios else text


def gate_refusal(task_id: str, record_reason: str | None,
                 git_failure: str | None, findings: list[str],
                 scenarios: list[str], judged: int,
                 limit: int) -> GateRefusal | None:
    """Отказ гейта предела сценариев: перечень записи, затем git, затем
    находки; иначе `None`."""
    if record_reason:
        return GateRefusal(
            RECORD_REFUSAL_ACTION, record_reason,
            f"почини поле {RECORD_FIELD} записи пульта в targets.yaml "
            f"(правит Оператор) и повтори artel.py advance {task_id}")
    if git_failure:
        return GateRefusal(
            GIT_REFUSAL_ACTION,
            f"{git_failure} — git не ответил, проверка предела сценариев "
            f"невозможна",
            f"разберись, почему git не ответил, и повтори artel.py advance "
            f"{task_id}")
    if findings:
        return GateRefusal(
            REFUSAL_ACTION,
            f"предел сценариев (ADR-0033, поправка 02.12.2026, п. А2): "
            f"{'; '.join(findings)}; сценариями посчитаны {len(scenarios)} "
            f"из {judged} добавленных и изменённых тестовых функций tests/: "
            f"{'; '.join(scenarios)}",
            f"долгоживущий сценарий — только функция `test_ac<n>_…` "
            f"критерия, названного в разделе SPEC «{SECTION}», и таких не "
            f"больше {limit}; каждый прочий сценарий перенеси в разовые "
            f"тесты документов задачи (строка «Группа: разовый»), либо "
            f"замени малым тестом функции из строки «Поверхность решения» — "
            f"без фикстур, песочниц и запусков из перечня записи пульта, "
            f"либо переименуй под названный критерий, если он проверяет "
            f"именно его; новый критерий-сценарий, сценарий сверх предела и "
            f"большее число вариантов вносятся строкой раздела SPEC только "
            f"до гейта SPEC — после него остаётся эскалация Оператору; затем "
            f"повтори artel.py advance {task_id}")
    return None


# --- чтение ветки (ТА1б, требование 2) ----------------------------------------

class _GitSilence(Exception):
    """Модуль из перечня дерева головы не прочитан посреди разбора узла."""


def _in_scope(path) -> bool:
    return bool(path) and path.startswith(f"{_TESTS_PACKAGE}/") and \
        path.endswith(".py")


def branch_verdict(branch: str, repo, rules: dict, declaration: str
                   ) -> tuple[str | None, list[str], list[str], int]:
    """(git_failure, находки, строки сценариев, число судимых функций) ветки
    `branch` против её базы сравнения. Отказ git — непустое название
    непрочитанного без находок: не пропуск (ADR-0002)."""
    def silent(what: str):
        return what, [], [], 0

    base = gitcmd.diff_base(branch, repo=repo)
    if base is None:
        return silent(f"база сравнения ветки {branch} не определена")
    entries = gitcmd.diff_name_status(base, branch, _TESTS_PACKAGE, repo=repo)
    if entries is None:
        return silent(f"дифф ветки {branch} против базы {base} не прочитан")
    triples: list = []
    for status, first, second in entries:
        base_path, head_path, _renamed = _pair(status, first, second)
        if not _in_scope(head_path):
            continue
        head, reason = gitcmd.show(branch, head_path, repo=repo)
        if head is None:
            return silent(f"{head_path} не прочитан на голове {branch}: "
                          f"{reason}")
        base_text = None
        if base_path is not None:
            base_text, reason = gitcmd.show(base, base_path, repo=repo)
            if base_text is None:
                return silent(f"{base_path} не прочитан в базе {base}: "
                              f"{reason}")
        triples.append((head_path, base_text, head))
    listing = gitcmd.ls_tree_files(branch, _TESTS_PACKAGE, repo=repo)
    if listing is None:
        return silent(f"перечень дерева {_TESTS_PACKAGE} головы {branch} не "
                      f"прочитан")
    known = set(listing)
    loaded: dict = {}

    def load(path: str) -> str | None:
        # Пути нет в дереве головы — модуля нет, а не сбой git.
        if path not in known:
            return None
        if path not in loaded:
            text, reason = gitcmd.show(branch, path, repo=repo)
            if text is None:
                raise _GitSilence(f"модуль {path} не прочитан на голове "
                                  f"{branch}: {reason}")
            loaded[path] = text
        return loaded[path]

    try:
        findings, scenarios, judged = scenario_findings(
            triples, rules, declaration, load)
    except _GitSilence as exc:
        return silent(str(exc))
    return None, findings, scenarios, judged


# --- условия проверки и запись объявления (ТА1б, требования 3, 5) -------------

def gate_setup(is_canary: bool, is_pult: bool, details: list[str],
               entry: dict) -> tuple[str | None, str | None, dict | None]:
    """(причина, объявление, правила): «не проверяется» — `(None, None,
    None)`; негодное поле — `(причина, None, None)`; проверяется —
    `(None, текст последней записи, правила)`."""
    if is_canary or not is_pult or not details:
        return None, None, None
    rules, reason = record_rules(entry)
    if reason:
        return reason, None, None
    if rules is None:
        return None, None, None
    return None, details[-1], rules


def approve_declaration(is_canary: bool, is_pult: bool, entry: dict | None,
                        spec_text: str) -> tuple[str | None, str | None]:
    """(текст записи, причина отказа) гейта SPEC: записи и отказа нет —
    `(None, None)`."""
    if is_canary or not is_pult or entry is None:
        return None, None
    rules, reason = record_rules(entry)
    if reason:
        return None, reason
    if rules is None:
        return None, None
    text, errors = spec_declaration(spec_text)
    if errors:
        return None, "; ".join(errors)
    return text, None


# --- гейт переходов (ТА1б, требование 4) --------------------------------------

def scenario_gate(conn, task_id: str, t) -> GateRefusal | None:
    """Предел сценариев ветки задачи на выходе из `tests_writing` и на
    `in_dev -> verifying`. Без записи объявления, у канарейки и внешнего
    проекта — `None` без чтения записи проекта и git; проход пишет запись
    счёта."""
    if t["is_canary"]:
        return None
    target = store.task_target(conn, task_id)
    if not repo_context.is_artel(target):
        return None
    details = [row["detail"] or "" for row in store.task_steps(conn, task_id)
               if row["action"] == DECLARED_ACTION]
    if not details:
        return None
    limit = declared(details[-1])[1]
    try:
        entry = targets.target(target)
    except targets.TargetsError as exc:
        return gate_refusal(task_id, str(exc), None, [], [], 0, limit)
    reason, declaration, rules = gate_setup(False, True, details, entry)
    if reason:
        return gate_refusal(task_id, reason, None, [], [], 0, limit)
    if rules is None:
        return None
    git_failure, findings, scenarios, judged = branch_verdict(
        t["branch"], workspace.task_repo(task_id), rules, declaration)
    refusal = gate_refusal(task_id, None, git_failure, findings, scenarios,
                           judged, limit)
    if refusal is None:
        store.journal(conn, task_id, "fsm", COUNTED_ACTION,
                      counted_detail(scenarios, judged, limit))
    return refusal
