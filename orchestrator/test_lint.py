"""Линт детерминизма тестов: ожидание по часам и чтение живых файлов репозитория.

Разбор перенесён из `tests/test_invariants.py::DeterministicTestsLintTest`
(SPEC 01M5MVSP9YW0DYA4YQ1KSG0AHF, решение Оператора 23.10.2026): тот же
разбор зовут инвариант дерева `tests/` и guard на выходе `tests_writing`
до лока планки и долгоживущих файлов. Только стандартная библиотека: модуль
импортирует guard, а модули `orchestrator` импортируют guard — импорт
`orchestrator` отсюда замкнул бы цикл.

Здесь же — правила метки размера долгоживущих файлов (ADR-0032 п. 2; SPEC
01M6XHJH6EJ8D0BR5PRNGZAY8C): `heavy_sandbox_names`, `size_findings` и
разбор `pytestmark`, перенесённый из guard (guard берёт его отсюда).
"""
import ast
import re

PYTESTMARK_NAME = "pytestmark"
PYTEST_MODULE = "pytest"


def is_pytestmark_assign(node: ast.AST, *, annotated: bool = False) -> bool:
    """Присваивание `pytestmark = …`; `annotated` — и `pytestmark: T = …`
    (с значением)."""
    if annotated and isinstance(node, ast.AnnAssign):
        return (node.value is not None and isinstance(node.target, ast.Name)
                and node.target.id == PYTESTMARK_NAME)
    return isinstance(node, ast.Assign) and any(
        isinstance(t, ast.Name) and t.id == PYTESTMARK_NAME
        for t in node.targets)


def pytestmark_marks(body: list, *, annotated: bool = False) -> list:
    """Элементы последнего присваивания `pytestmark = …` тела `body`
    (модуля или класса) — одна марка либо элементы списка/кортежа."""
    value = None
    for node in body:
        if is_pytestmark_assign(node, annotated=annotated):
            value = node.value
    if value is None:
        return []
    return value.elts if isinstance(value, (ast.List, ast.Tuple)) else [value]


def pytest_aliases(tree: ast.Module) -> dict:
    """{имя: точечное имя pytest, к которому оно привязано}: `import
    pytest as pt` → `pt: pytest`, `from pytest import mark as m` → `m:
    pytest.mark`. Само `pytest` видно всегда."""
    names = {PYTEST_MODULE: PYTEST_MODULE}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname and alias.name.split(".", 1)[0] == PYTEST_MODULE:
                    names[alias.asname] = alias.name
        elif isinstance(node, ast.ImportFrom) and not node.level and \
                node.module and \
                node.module.split(".", 1)[0] == PYTEST_MODULE:
            for alias in node.names:
                if alias.name != "*":
                    names[alias.asname or alias.name] = \
                        f"{node.module}.{alias.name}"
    return names

CLOCK_CALLS = ("monotonic", "time", "monotonic_ns", "time_ns")
LIVE_FILES = ("targets.yaml", "roles.yaml", "model_sets.yaml",
              ".artel/targets.yaml")
# Имена `config`, равные имени живого файла (относительный путь от
# корня, а не путь песочницы).
LIVE_FILE_CONFIG_ATTRS = ("MODEL_SETS_REL", "TARGETS_LOCAL_REL")


def _is_time_module(node) -> bool:
    return ((isinstance(node, ast.Name) and node.id == "time")
            or (isinstance(node, ast.Attribute) and node.attr == "time"))


def _is_clock_call(node, from_time: set) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute):
        return (func.attr in CLOCK_CALLS
                and _is_time_module(func.value))
    return isinstance(func, ast.Name) and func.id in from_time & set(
        CLOCK_CALLS)


def _is_sleep_call(node, from_time: set) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute):
        return func.attr == "sleep" and _is_time_module(func.value)
    return isinstance(func, ast.Name) and func.id == "sleep" and (
        "sleep" in from_time)


def _zero_pause(call: ast.Call) -> bool:
    args = list(call.args) + [k.value for k in call.keywords]
    return (len(args) == 1 and isinstance(args[0], ast.Constant)
            and not isinstance(args[0].value, bool)
            and args[0].value == 0)


def _walk_own(node):
    """Узлы `node` без тел вложенных функций и классов — у вложенной
    функции свой обход (её нарушение адресуется той же функцией
    верхнего уровня)."""
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        for child in ast.iter_child_nodes(current):
            if current is not node and isinstance(
                    current, (ast.FunctionDef, ast.AsyncFunctionDef,
                              ast.Lambda, ast.ClassDef)):
                continue
            stack.append(child)


def _from_time_names(tree) -> set:
    return {alias.asname or alias.name for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module == "time"
            for alias in node.names}


def _wall_clock_waits(func, from_time: set) -> list:
    """Строки ожидания по часам внутри функции `func` (вместе с
    вложенными функциями)."""
    found = []
    for node in ast.walk(func):
        if _is_sleep_call(node, from_time) and not _zero_pause(node):
            found.append(f"строка {node.lineno}: time.sleep с ненулевой "
                         f"паузой")
        elif isinstance(node, (ast.While, ast.For, ast.AsyncFor)):
            # Условие цикла и условия `if` в его теле: срок проверяется
            # там; сравнение меток времени в утверждении — не ожидание.
            checks = [node.test] if isinstance(node, ast.While) else []
            checks += [sub.test for stmt in node.body
                       for sub in _walk_own(stmt)
                       if isinstance(sub, ast.If)]
            if any(_is_clock_call(sub, from_time)
                   for check in checks for sub in ast.walk(check)):
                found.append(f"строка {node.lineno}: цикл до срока по "
                             f"time.monotonic()/time.time()")
    return found


def _mentions_file(node, owner=None) -> bool:
    """Выражение несёт `__file__`; `owner` — предикат получателя атрибута
    `<модуль>.__file__` (без него годится атрибут любого модуля)."""
    return any(isinstance(sub, ast.Name) and sub.id == "__file__"
               or isinstance(sub, ast.Attribute) and sub.attr == "__file__"
               and (owner is None or owner(sub.value))
               for sub in ast.walk(node))


def _is_live_name(node) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        value = node.value.strip("/")
        return (value in LIVE_FILES or value == "docs"
                or value.startswith("docs/"))
    return (isinstance(node, ast.Attribute)
            and node.attr in LIVE_FILE_CONFIG_ATTRS)


def _rooted(node, roots: set, owner=None) -> bool:
    """Выражение — путь от настоящего корня: несёт `__file__` или имя,
    связанное с таким путём (`owner` — как у `_mentions_file`)."""
    return _mentions_file(node, owner) or any(
        isinstance(sub, ast.Name) and sub.id in roots
        for sub in ast.walk(node))


def _path_parts(node) -> list | None:
    """Части выражения-пути: операнды цепочки `/`, получатель и
    аргументы `joinpath`/`os.path.join`; `None` — не путь."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return [*(_path_parts(node.left) or [node.left]),
                *(_path_parts(node.right) or [node.right])]
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if node.func.attr == "joinpath":
            return [node.func.value, *node.args]
        if node.func.attr == "join" and ast.unparse(node.func.value) in (
                "os.path", "path"):
            return list(node.args)
    return None


def _live_path(node, roots: set) -> bool:
    parts = _path_parts(node)
    return bool(parts) and any(_rooted(p, roots) for p in parts) and any(
        _is_live_name(p) for p in parts)


def _bound_names(statements, test) -> set:
    """Имена, связанные присваиванием в `statements` со значением,
    удовлетворяющим `test` (до неподвижной точки: имя от имени)."""
    names: set = set()
    assigns = [node for stmt in statements for node in ast.walk(stmt)
               if isinstance(node, (ast.Assign, ast.AnnAssign))
               and node.value is not None]
    changed = True
    while changed:
        changed = False
        for node in assigns:
            targets = node.targets if isinstance(node, ast.Assign) else [
                node.target]
            new = {t.id for t in targets if isinstance(t, ast.Name)} - names
            if new and test(node.value, names):
                names |= new
                changed = True
    return names


def _live_reads(func, module_roots: set, module_live: set) -> list:
    local_roots = _bound_names(
        func.body, lambda value, names: _rooted(
            value, module_roots | names))
    roots = module_roots | local_roots
    found = []
    for node in ast.walk(func):
        if _live_path(node, roots):
            found.append(f"строка {node.lineno}: путь к живому файлу "
                         f"репозитория {ast.unparse(node)}")
        elif (isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
              and node.id in module_live):
            found.append(f"строка {node.lineno}: имя модуля {node.id} — "
                         f"путь к живому файлу репозитория")
    return found


def top_level_functions(tree):
    """(«Класс::метод» или «функция», узел) — функции верхнего уровня
    модуля и методы его классов."""
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node.name, node
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    yield f"{node.name}::{item.name}", item


def _changed_functions(tree: ast.Module, base: str | None) -> list:
    """[(«Класс::метод» или «функция», узел)] функций `tree`, новых или
    изменённых относительно базы `base`: функция, чей узел без номеров
    строк совпадает с узлом функции того же адреса в базе, не входит. Без
    базы и с базой, которая не разбирается, — все функции."""
    base_dumps: dict = {}
    if base is not None:
        try:
            base_tree = ast.parse(base)
        except SyntaxError:
            base_tree = None
        if base_tree is not None:
            base_dumps = {name: ast.dump(func)
                          for name, func in top_level_functions(base_tree)}
    return [(name, func) for name, func in top_level_functions(tree)
            if base_dumps.get(name) != ast.dump(func)]


def findings(source: str, rel: str) -> dict:
    """{«файл::метод»: [нарушения]} исходника `source` файла `rel`.

    Код модуля вне функций (кроме определений имён) не исполняет
    ожиданий — его присваивания лишь связывают имена корня.
    `SyntaxError` разбора пробрасывается: пропуск сломанного файла решает
    вызывающий."""
    tree = ast.parse(source)
    from_time = _from_time_names(tree)
    module_stmts = [node for node in tree.body
                    if isinstance(node, (ast.Assign, ast.AnnAssign))]
    module_roots = _bound_names(
        module_stmts, lambda value, names: _rooted(value, names))
    module_live = _bound_names(
        module_stmts, lambda value, names: (
            _live_path(value, module_roots)
            or any(isinstance(sub, ast.Name) and sub.id in names
                   for sub in ast.walk(value))))
    result = {}
    for qualname, func in top_level_functions(tree):
        hits = (_wall_clock_waits(func, from_time)
                + _live_reads(func, module_roots, module_live))
        if hits:
            result[f"{rel}::{qualname}"] = hits
    return result


# Случайный вход без закреплённого зерна (SPEC 01M8W8S2RTQNM3BG6YGGKM585K;
# поправка ADR-0033, часть А, п. 5): входы `tests/` фиксированы — функции
# модулей `RANDOM_MODULES` не вызываются и не передаются значением, кроме
# конструктора `random.Random` с одним литералом зерна.
RANDOM_MODULES = ("random", "secrets")
SEEDED_CONSTRUCTOR = ("random", "Random")
# Классы без вызова — имя типа (аннотация, `isinstance`), не вход.
RANDOM_CLASSES = ("Random", "SystemRandom")
RANDOM_INPUT = "случайный вход без закреплённого зерна"
RANDOM_INPUT_HINT = ("входы перечисли литералами `parametrize` либо возьми "
                     "`random.Random(<литерал>)`")


def _random_bindings(tree) -> tuple[dict, dict]:
    """({имя модуля в файле: модуль}, {импортированное имя: (модуль,
    имя в модуле)}) для модулей `RANDOM_MODULES`, с псевдонимами."""
    modules: dict = {}
    imported: dict = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in RANDOM_MODULES:
                    modules[alias.asname or alias.name] = alias.name
        elif isinstance(node, ast.ImportFrom) and not node.level and \
                node.module in RANDOM_MODULES:
            for alias in node.names:
                if alias.name != "*":
                    imported[alias.asname or alias.name] = (node.module,
                                                            alias.name)
    return modules, imported


def _random_ref(node, modules: dict, imported: dict) -> tuple | None:
    """(модуль, имя) обращения к имени модуля `RANDOM_MODULES` либо
    `None`."""
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) \
            and node.value.id in modules:
        return modules[node.value.id], node.attr
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) \
            and node.id in imported:
        return imported[node.id]
    return None


def _seeded_call(call: ast.Call) -> bool:
    if len(call.args) != 1 or call.keywords:
        return False
    arg = call.args[0]
    return isinstance(arg, ast.Constant) and not isinstance(arg.value, bool) \
        and isinstance(arg.value, (int, str))


def _random_hits(node, modules: dict, imported: dict, tainted: set) -> list:
    """[(строка, выражение)] случайных входов узла `node`: вызов либо
    обращение без вызова к функции модуля и чтение имени из `tainted`.
    Аннотации не обходятся — это типы, не входы."""
    hits: list = []

    def visit(current) -> None:
        if isinstance(current, ast.Call):
            ref = _random_ref(current.func, modules, imported)
            if ref is not None:
                if not (ref == SEEDED_CONSTRUCTOR and _seeded_call(current)):
                    hits.append((current.lineno, ast.unparse(current)))
                for child in (*current.args, *current.keywords):
                    visit(child)
                return
        ref = _random_ref(current, modules, imported)
        if ref is not None:
            if ref[1] not in RANDOM_CLASSES:
                hits.append((current.lineno, ast.unparse(current)))
            return
        if isinstance(current, ast.Name) and \
                isinstance(current.ctx, ast.Load) and current.id in tainted:
            hits.append((current.lineno, current.id))
            return
        for field, value in ast.iter_fields(current):
            if field in ("annotation", "returns"):
                continue
            for child in (value if isinstance(value, list) else [value]):
                if isinstance(child, ast.AST):
                    visit(child)

    visit(node)
    return hits


def random_input_findings(source: str, rel: str, base: str | None = None) -> dict:
    """{«файл::функция»: [нарушения]} правила «случайный вход без
    закреплённого зерна» исходника `source` файла `rel`.

    Единица — функция верхнего уровня (или метод класса) всем узлом:
    декораторы, умолчания параметров, тело, вложенные функции и лямбды.
    Имя уровня модуля, которому присвоен случайный вход (прямо либо через
    другое такое имя), — вход и при чтении в функции. С базой `base`
    функция, совпадающая с одноимённой функцией базы разбором узла без
    номеров строк, не судится; база, которая не разбирается, — базы нет.
    `SyntaxError` разбора `source` пробрасывается, как у `findings`."""
    tree = ast.parse(source)
    changed = _changed_functions(tree, base)
    modules, imported = _random_bindings(tree)
    if not modules and not imported:
        return {}
    tainted = _bound_names(
        [node for node in tree.body
         if isinstance(node, (ast.Assign, ast.AnnAssign))],
        lambda value, names: bool(_random_hits(value, modules, imported,
                                               names)))
    result = {}
    for qualname, func in changed:
        hits = _random_hits(func, modules, imported, tainted)
        if hits:
            result[f"{rel}::{qualname}"] = [
                f"строка {line}: {RANDOM_INPUT} — {expr}; {RANDOM_INPUT_HINT}"
                for line, expr in hits]
    return result


# Метка размера долгоживущего файла (ADR-0032 п. 2). Корни песочниц с
# настоящим git или БД пульта: перечень `heavy_sandbox_names` — они и их
# подклассы, найденные в исходниках модулей песочниц дерева проверки.
SIZE_MARK = "pytest.mark.size"
USEFIXTURES_MARK = "pytest.mark.usefixtures"
SIZE_SMALL, SIZE_MEDIUM, SIZE_LARGE = "small", "medium", "large"
SIZE_NAMES = (SIZE_SMALL, SIZE_MEDIUM, SIZE_LARGE)
HEAVY_SANDBOX_ROOTS = ("RealGitSandbox", "InitializedTmpRootTest",
                       "SchemaTmpRootTest", "SchemaSeededTmpRootTest",
                       "TaskIdSchemaConnTmpRootTest")
HEAVY_FIXTURES = ("real_git", "origin_real_git", "initialized_tmp_root")
PROCESS_MODULES = ("subprocess", "multiprocessing")
OS_PROCESS_CALLS = ("os.system", "os.popen", "os.fork")
OS_SPAWN_PREFIX = "os.spawn"
SUBPROCESS_CALLS = ("run", "Popen", "call", "check_call", "check_output")
CHILD_ARTEL_SUFFIX = "artel.py"
CHILD_PYTEST = "pytest"
SIZE_NO_MARK = ("нет метки размера — объяви `pytestmark = "
                "pytest.mark.size(\"small\")` (\"medium\", \"large\") на "
                "уровне модуля")
SIZE_SEVERAL = "несколько меток размера"
SIZE_CHILD = "дочерний artel.py или pytest в среднем файле"
# Путь модуля песочниц в дереве проверки: `tests/sandbox.py`,
# `tests/*_sandbox.py`.
SANDBOX_SOURCE_PATH = re.compile(r"tests/([^/]*_)?sandbox\.py")


def is_sandbox_source_path(rel: str) -> bool:
    return SANDBOX_SOURCE_PATH.fullmatch(rel) is not None


def _dotted(node) -> str:
    """`a.b.c` узла имени или атрибута; пустая строка — не имя."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return ""
    parts.append(node.id)
    return ".".join(reversed(parts))


def _base_name(node) -> str:
    """Имя класса базы — последний сегмент (`sb.RealGitSandbox` →
    `RealGitSandbox`)."""
    return _dotted(node).rsplit(".", 1)[-1]


def heavy_sandbox_names(sources: dict) -> frozenset:
    """Имена корней `HEAVY_SANDBOX_ROOTS`, определённых в исходниках
    `sources` ({путь: текст} модулей песочниц), и всех их подклассов там же
    — через примеси и цепочки, в том числе между файлами. Классы всех
    исходников собираются до обхода: результат не зависит от порядка
    словаря. Сломанный исходник пропускается."""
    bases: dict[str, set] = {}
    for text in sources.values():
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                bases.setdefault(node.name, set()).update(
                    _base_name(b) for b in node.bases)
    heavy = {name for name in bases if name in HEAVY_SANDBOX_ROOTS}
    changed = True
    while changed:
        changed = False
        for name, own in bases.items():
            if name not in heavy and own & heavy:
                heavy.add(name)
                changed = True
    return frozenset(heavy)


def _mark_name(node, aliases: dict) -> str:
    """Каноническое имя pytest марки (`pt.mark.size(…)` →
    `pytest.mark.size`); пустая строка — не имя pytest."""
    if isinstance(node, ast.Call):
        node = node.func
    first, sep, rest = _dotted(node).partition(".")
    bound = aliases.get(first)
    return f"{bound}{sep}{rest}" if bound else ""


def _size_value(mark) -> str | None:
    """Имя размера марки — строковый литерал единственного аргумента;
    `None` — не строковый литерал."""
    if isinstance(mark, ast.Call) and len(mark.args) == 1 \
            and not mark.keywords and isinstance(mark.args[0], ast.Constant) \
            and isinstance(mark.args[0].value, str):
        return mark.args[0].value
    return None


def _size_shown(mark) -> str:
    value = _size_value(mark)
    if value is not None:
        return f"\"{value}\""
    if isinstance(mark, ast.Call):
        args = [*mark.args, *(k.value for k in mark.keywords)]
        return ", ".join(ast.unparse(a) for a in args) or ast.unparse(mark)
    return ast.unparse(mark)


def _module_size_marks(tree: ast.Module, aliases: dict) -> list:
    return [m for m in pytestmark_marks(tree.body, annotated=True)
            if _mark_name(m, aliases) == SIZE_MARK]


def has_module_size_mark(source: str) -> bool:
    """Исходник несёт метку размера на уровне модуля (любого значения);
    сломанный исходник — не несёт."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    return bool(_module_size_marks(tree, pytest_aliases(tree)))


def _test_size_marks(tree: ast.Module, aliases: dict) -> list:
    """Метки размера тестов и классов: декораторы и `pytestmark` тела
    класса."""
    marks = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef)):
            candidates = list(node.decorator_list)
            if isinstance(node, ast.ClassDef):
                candidates += pytestmark_marks(node.body, annotated=True)
            marks += [m for m in candidates
                      if _mark_name(m, aliases) == SIZE_MARK]
    return marks


def _imported_names(tree: ast.Module) -> dict:
    """{локальное имя: исходное имя} импортов `from x import y as z`."""
    return {alias.asname or alias.name: alias.name
            for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
            for alias in node.names if alias.name != "*"}


def _heavy_classes(tree: ast.Module, heavy: frozenset) -> list:
    """[(строка, класс, песочница перечня)] классов файла, наследующих имя
    из `heavy` прямо, через псевдоним импорта или цепочку локальных
    классов. Локальный класс с именем из перечня — свой класс файла, не
    песочница."""
    imported = _imported_names(tree)
    classes = [node for node in ast.walk(tree)
               if isinstance(node, ast.ClassDef)]
    local = {node.name for node in classes}
    reached: dict[str, str] = {}
    changed = True
    while changed:
        changed = False
        for node in classes:
            if node.name in reached:
                continue
            for base in node.bases:
                name = (imported.get(base.id, base.id)
                        if isinstance(base, ast.Name) else _base_name(base))
                sandbox = reached.get(name) or (
                    name if name in heavy and name not in local else "")
                if sandbox:
                    reached[node.name] = sandbox
                    changed = True
                    break
    return [(node.lineno, node.name, reached[node.name])
            for node in classes if node.name in reached]


def _function_params(func) -> list:
    args = func.args
    return [a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)]


def _small_findings(tree: ast.Module, heavy: frozenset, aliases: dict) -> list:
    found = []
    for line, cls, sandbox in _heavy_classes(tree, heavy):
        found.append((line, f"малый файл: класс {cls} наследует {sandbox} — "
                            f"песочница настоящего git или БД пульта"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for param in _function_params(node):
                if param in HEAVY_FIXTURES:
                    found.append((node.lineno, f"малый файл: {node.name} "
                                               f"берёт фикстуру {param}"))
        elif isinstance(node, ast.Call):
            if _mark_name(node, aliases) == USEFIXTURES_MARK:
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and \
                            arg.value in HEAVY_FIXTURES:
                        found.append((node.lineno, f"малый файл: usefixtures "
                                                   f"берёт фикстуру "
                                                   f"{arg.value}"))
            called = _dotted(node.func)
            if called in OS_PROCESS_CALLS or called.startswith(OS_SPAWN_PREFIX):
                found.append((node.lineno, f"малый файл вызывает {called} — "
                                           f"процессы"))
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = ([alias.name for alias in node.names]
                       if isinstance(node, ast.Import) else [node.module or ""])
            for module in {m.split(".", 1)[0] for m in modules}:
                if module in PROCESS_MODULES:
                    found.append((node.lineno, f"малый файл импортирует "
                                               f"{module} — процессы"))
    return found


def _is_child_literal(node, pytest_only: bool = False) -> bool:
    """Литерал дочернего `…artel.py` или `"pytest"`; `pytest_only` — только
    `"pytest"`."""
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and (
        node.value == CHILD_PYTEST or not pytest_only
        and node.value.endswith(CHILD_ARTEL_SUFFIX))


def _carries_child(node, names: set, pytest_only: bool = False) -> bool:
    return any(_is_child_literal(sub, pytest_only)
               or isinstance(sub, ast.Name) and sub.id in names
               for sub in ast.walk(node))


def _subprocess_calls(tree: ast.Module) -> set:
    """Точечные имена вызовов `SUBPROCESS_CALLS` с учётом псевдонима
    модуля и `from subprocess import …`."""
    calls = {f"subprocess.{name}" for name in SUBPROCESS_CALLS}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "subprocess" and alias.asname:
                    calls |= {f"{alias.asname}.{n}" for n in SUBPROCESS_CALLS}
        elif isinstance(node, ast.ImportFrom) and node.module == "subprocess":
            calls |= {alias.asname or alias.name for alias in node.names
                      if alias.name in SUBPROCESS_CALLS}
    return calls


def _medium_findings(tree: ast.Module) -> list:
    """Вызовы `subprocess` с литералом `…artel.py`/`"pytest"` в любом узле
    аргументов либо с именем модуля или той же функции, присвоенным
    выражению с таким литералом."""
    calls = _subprocess_calls(tree)
    module_names = _bound_names(
        [n for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign))],
        lambda value, names: _carries_child(value, names))
    scopes = [(tree, module_names)]
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            scopes.append((node, module_names | _bound_names(
                node.body, lambda value, names: _carries_child(
                    value, module_names | names))))
    found = []
    for scope, names in scopes:
        for node in _walk_own(scope):
            if isinstance(node, ast.Call) and _dotted(node.func) in calls and \
                    any(_carries_child(arg, names) for arg in
                        [*node.args, *(k.value for k in node.keywords)]):
                found.append((node.lineno,
                              f"{SIZE_CHILD}: {_dotted(node.func)}"))
    return found


def size_findings(source: str, label: str, heavy: frozenset) -> list:
    """[(строка, нарушение)] метки размера исходника `source` файла
    `label` (ADR-0032 п. 2): метка на уровне модуля — одна на файл, имя из
    `SIZE_NAMES` строковым литералом; ресурсы файла ей не противоречат —
    малый без песочниц перечня `heavy` (`heavy_sandbox_names`), их фикстур
    и процессов, средний без дочернего `artel.py` и pytest. Проверка
    статическая — сигнал, не гарантия. Сломанный исходник — без нарушений:
    его называет сухой сбор. Метку файла к тексту добавляет вызывающий."""
    del label
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    aliases = pytest_aliases(tree)
    module_marks = _module_size_marks(tree, aliases)
    if not module_marks:
        return [(1, SIZE_NO_MARK)]
    marks = module_marks + _test_size_marks(tree, aliases)
    if len(marks) > 1:
        shown = ", ".join(_size_shown(m) for m in marks)
        return [(marks[1].lineno, f"{SIZE_SEVERAL}: {shown} — у файла одна "
                                  f"метка на уровне модуля")]
    mark = module_marks[0]
    size = _size_value(mark)
    if size is None:
        return [(mark.lineno, f"имя размера {_size_shown(mark)} — не "
                              f"строковый литерал из {', '.join(SIZE_NAMES)}")]
    if size not in SIZE_NAMES:
        return [(mark.lineno, f"имя размера {_size_shown(mark)} вне "
                              f"{', '.join(SIZE_NAMES)}")]
    if size == SIZE_SMALL:
        return sorted(set(_small_findings(tree, heavy, aliases)))
    if size == SIZE_MEDIUM:
        return sorted(set(_medium_findings(tree)))
    return []


# Предмет теста — настоящие файлы набора (SPEC 01M8XRC92XWVHVVWW1T4Q6B2R8;
# ADR-0033 пп. 11, 13): функция `tests/` не обходит каталог `tests/` от
# `__file__`, не зовёт тестовую функцию другого файла набора и не запускает
# pytest или загрузчик unittest по настоящему файлу набора.
SUITE_SUBJECT = "предмет теста — настоящие файлы набора"
SUITE_SUBJECT_HINT = "разовая проверка — в документы задачи (ADR-0033 п.11)"
SUITE_WALK = "обход каталога tests/"
SUITE_CALL = "вызов теста другого файла набора"
SUITE_RUN = "запуск pytest или загрузчика unittest по файлу набора"
SUITE_PACKAGE = "tests"
WALK_METHODS = ("glob", "rglob", "iterdir", "walk")
GLOB_METHODS = ("glob", "rglob")
# Функции обхода каталога; путь — первый аргумент.
WALK_FUNCTIONS = ("os.walk", "os.listdir", "os.scandir", "glob.glob",
                  "glob.iglob")
# Методы и функции, которые не меняют каталог пути.
PATH_SAME_METHODS = ("resolve", "absolute", "expanduser")
PATH_SAME_FUNCTIONS = ("Path", "PurePath", "PosixPath", "str", "abspath",
                       "realpath", "normpath", "fspath")
TEST_RUNNERS = ("run", "debug")
LOADER_MODULE_CALLS = ("loadTestsFromModule", "loadTestsFromName",
                       "loadTestsFromNames", "discover")
LOADER_CASE_CALL = "loadTestsFromTestCase"
IMPORT_CALLS = ("import_module", "__import__")
TEMPORARY_NAMES = ("tmp_path", "tmp_path_factory")
TEMPFILE_MODULE = "tempfile"
GLOB_CHARS = ("*", "?", "[")
# Сегмент переменной цикла по перечню каталогов вне `tests` и сегмент,
# который литералом не определяется.
LOOP_SEGMENT = "<перечень каталогов>"
UNKNOWN_SEGMENT = None


def _is_suite_module(dotted: str) -> bool:
    return dotted == SUITE_PACKAGE or dotted.startswith(f"{SUITE_PACKAGE}.")


def _suite_imports(statements) -> tuple[dict, dict]:
    """({имя в файле: модуль `tests`/`tests.<имя>`}, {импортированное имя:
    (модуль `tests.<имя>`, имя в модуле)}) импортов в `statements`."""
    modules: dict = {}
    names: dict = {}
    for stmt in statements:
        for node in ast.walk(stmt):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if _is_suite_module(alias.name):
                        modules[alias.asname or alias.name] = alias.name
            elif isinstance(node, ast.ImportFrom) and not node.level and \
                    node.module and _is_suite_module(node.module):
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    local = alias.asname or alias.name
                    if node.module == SUITE_PACKAGE:
                        modules[local] = f"{SUITE_PACKAGE}.{alias.name}"
                    else:
                        names[local] = (node.module, alias.name)
    return modules, names


def _name_values(statements) -> dict:
    """{имя: [выражения, с которыми оно связано]}: присваивание, `:=` и
    цель `with … as` в `statements` (с вложенными узлами)."""
    values: dict = {}
    for stmt in statements:
        for node in ast.walk(stmt):
            pairs = []
            if isinstance(node, ast.Assign):
                pairs = [(t, node.value) for t in node.targets]
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                pairs = [(node.target, node.value)]
            elif isinstance(node, ast.NamedExpr):
                pairs = [(node.target, node.value)]
            elif isinstance(node, ast.withitem) and node.optional_vars:
                pairs = [(node.optional_vars, node.context_expr)]
            for target, value in pairs:
                if isinstance(target, ast.Name):
                    values.setdefault(target.id, []).append(value)
    return values


def _loop_iterables(func) -> dict:
    """{имя переменной цикла: [перебираемые выражения]} — `for` оператора,
    генератора и включения в `func`."""
    loops: dict = {}
    for node in ast.walk(func):
        if isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)) and \
                isinstance(node.target, ast.Name):
            loops.setdefault(node.target.id, []).append(node.iter)
    return loops


def _module_statements(tree: ast.Module) -> list:
    """Операторы уровня модуля вне функций и классов."""
    return [node for node in tree.body
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                                     ast.ClassDef))]


class _SuiteModule:
    """Связывания уровня модуля для правила — один разбор на файл."""

    def __init__(self, tree: ast.Module, own_module: str):
        statements = _module_statements(tree)
        self.env = _name_values(statements)
        self.modules, self.names = _suite_imports(statements)
        self.own_module = own_module
        assigns = [n for n in tree.body
                   if isinstance(n, (ast.Assign, ast.AnnAssign))]
        self.roots = _bound_names(assigns, lambda value, bound: _rooted(
            value, bound, self.owner))
        self.pytest_names = _bound_names(assigns, lambda value, bound: (
            _carries_child(value, bound, pytest_only=True)))
        self.subprocess_calls = _subprocess_calls(tree)
        self.aliases = pytest_aliases(tree)
        self.tempfile_modules = {TEMPFILE_MODULE}
        self.tempfile_names: set = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self.tempfile_modules |= {
                    alias.asname for alias in node.names
                    if alias.name == TEMPFILE_MODULE and alias.asname}
            elif isinstance(node, ast.ImportFrom) and \
                    node.module == TEMPFILE_MODULE:
                self.tempfile_names |= {alias.asname or alias.name
                                        for alias in node.names}

    def owner(self, node) -> bool:
        """Получатель `<модуль>.__file__` — пакет `tests` или модуль
        `tests.<имя>` (по полному имени или имени импорта)."""
        dotted = _dotted(node)
        return _is_suite_module(dotted) or dotted in self.modules


class _SuiteScope(_SuiteModule):
    """Связывания одной функции для правила: имена модуля и функции (имя
    параметра заслоняет имя модуля), импорты модулей `tests`, корни от
    `__file__`, списки с `"pytest"`."""

    def __init__(self, module: _SuiteModule, func):
        self.__dict__.update(module.__dict__)
        params = set(_function_params(func))
        self.env = {name: values for name, values in module.env.items()
                    if name not in params}
        self.env.update(_name_values([func]))
        self.loops = _loop_iterables(func)
        local_modules, local_names = _suite_imports([func])
        self.modules = {**module.modules, **local_modules}
        self.names = {**module.names, **local_names}
        module_roots = module.roots - params
        self.roots = module_roots | _bound_names(
            func.body, lambda value, bound: _rooted(
                value, module_roots | bound, self.owner))
        module_pytest = module.pytest_names - params
        self.pytest_names = module_pytest | _bound_names(
            func.body, lambda value, bound: _carries_child(
                value, module_pytest | bound, pytest_only=True))

    def values(self, name: str) -> list:
        return self.env.get(name, [])

    def suite_ref(self, dotted: str) -> tuple | None:
        """(модуль `tests.<имя>`, [сегменты внутри модуля]) обращения
        `dotted`; модуль своего файла, модули песочниц и не модули набора —
        `None`."""
        if not dotted:
            return None
        parts = dotted.split(".")
        if parts[0] in self.names:
            module, name = self.names[parts[0]]
            path = [name, *parts[1:]]
        else:
            for size in range(len(parts), 0, -1):
                prefix = ".".join(parts[:size])
                if prefix in self.modules:
                    module, path = self.modules[prefix], parts[size:]
                    break
            else:
                return None
            if module == SUITE_PACKAGE:
                if not path:
                    return None
                module, path = f"{SUITE_PACKAGE}.{path[0]}", path[1:]
        if module == self.own_module or is_sandbox_source_path(
                module.replace(".", "/") + ".py"):
            return None
        return module, path


def _expanded(node, scope: _SuiteScope, seen: frozenset = frozenset()):
    """Узлы `node` и выражений, с которыми связаны его имена (по цепочке)."""
    for sub in ast.walk(node):
        yield sub
        if isinstance(sub, ast.Name) and sub.id not in seen:
            for value in scope.values(sub.id):
                yield from _expanded(value, scope, seen | {sub.id})


def _string_values(node, scope: _SuiteScope,
                   seen: frozenset = frozenset()) -> list | None:
    """Строки литерала, литерального кортежа или списка строк либо имени,
    связанного с таким литералом; `None` — не такой литерал."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, (ast.Tuple, ast.List)):
        if all(isinstance(e, ast.Constant) and isinstance(e.value, str)
               for e in node.elts):
            return [e.value for e in node.elts]
        return None
    if isinstance(node, ast.Name) and node.id not in seen:
        values = scope.values(node.id)
        if len(values) == 1:
            return _string_values(values[0], scope, seen | {node.id})
    return None


def _is_catalog(segment) -> bool:
    return isinstance(segment, str) and segment not in ("", ".", "..") and \
        not any(char in segment for char in GLOB_CHARS)


def _segments(node, scope: _SuiteScope) -> list:
    """Сегменты части пути после корня: литерал (`/` внутри делит), имя,
    связанное с литералом, переменная цикла по перечню каталогов вне
    `tests`; иначе — неизвестный сегмент."""
    if isinstance(node, ast.Name) and node.id in scope.loops and \
            node.id not in scope.env:
        values = [_string_values(it, scope) for it in scope.loops[node.id]]
        if any(v is None for v in values):
            return [UNKNOWN_SEGMENT]
        flat = [s for v in values for s in v]
        if any(".." in s.split("/") for s in flat):
            return [".."]
        if flat and all(_is_catalog(s) and s != SUITE_PACKAGE for s in flat):
            return [LOOP_SEGMENT]
        return [UNKNOWN_SEGMENT]
    values = _string_values(node, scope)
    if values is not None and len(values) == 1 and \
            isinstance(node, (ast.Constant, ast.Name)):
        return [s for s in values[0].split("/") if s not in ("", ".")]
    return [UNKNOWN_SEGMENT]


def _up(info, steps: int):
    """Путь `info` на `steps` шагов вверх: сначала снимаются сегменты."""
    if info is None:
        return None
    level, segments = info
    segments = list(segments)
    while steps and segments:
        segments.pop()
        steps -= 1
    return (None if level is None else level + steps), segments


def _joined(info, parts: list, scope: _SuiteScope):
    if info is None:
        return None
    level, segments = info
    return level, [*segments, *(s for p in parts for s in _segments(p, scope))]


def _root_info(node, scope: _SuiteScope, seen: frozenset = frozenset()):
    """(шагов вверх от `__file__` файла `tests/` либо `None` — уровень не
    определяется, [сегменты после корня]); `None` — путь не от `__file__`.
    Один шаг — каталог `tests/`, два и больше — корень репозитория."""
    if isinstance(node, ast.Name):
        if node.id == "__file__":
            return 0, []
        if node.id in seen:
            return None
        for value in scope.values(node.id):
            info = _root_info(value, scope, seen | {node.id})
            if info is not None:
                return info
        if any(_rooted(it, scope.roots, scope.owner)
               for it in scope.loops.get(node.id, ())):
            return None, []
        return None
    if isinstance(node, ast.Attribute):
        if node.attr == "__file__":
            return (0, []) if scope.owner(node.value) else None
        if node.attr == "parent":
            return _up(_root_info(node.value, scope, seen), 1)
    if isinstance(node, ast.Subscript) and \
            isinstance(node.value, ast.Attribute) and \
            node.value.attr == "parents":
        info = _root_info(node.value.value, scope, seen)
        index = node.slice
        if info is not None and isinstance(index, ast.Constant) and \
                type(index.value) is int and index.value >= 0:
            return _up(info, index.value + 1)
        return None if info is None else (None, [])
    parts = _path_parts(node)
    if parts:
        return _joined(_root_info(parts[0], scope, seen), parts[1:], scope)
    if isinstance(node, ast.Call):
        func = node.func
        name = _dotted(func).rsplit(".", 1)[-1]
        if isinstance(func, ast.Attribute) and \
                func.attr in PATH_SAME_METHODS and not node.args:
            return _root_info(func.value, scope, seen)
        if name in PATH_SAME_FUNCTIONS and node.args and not node.keywords:
            return _joined(_root_info(node.args[0], scope, seen),
                           node.args[1:], scope)
        if name == "dirname" and len(node.args) == 1:
            return _up(_root_info(node.args[0], scope, seen), 1)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and \
            isinstance(node.right, ast.Constant) and \
            isinstance(node.right.value, str):
        return _joined(_root_info(node.left, scope, seen), [node.right],
                       scope)
    if isinstance(node, ast.JoinedStr) and node.values and \
            isinstance(node.values[0], ast.FormattedValue) and \
            all(isinstance(v, ast.Constant) for v in node.values[1:]):
        rest = ast.Constant("".join(v.value for v in node.values[1:]))
        return _joined(_root_info(node.values[0].value, scope, seen), [rest],
                       scope)
    return (None, []) if _rooted(node, scope.roots, scope.owner) else None


def _walks_suite(call: ast.Call, scope: _SuiteScope) -> bool:
    """Вызов обходит каталог `tests/`: путь от `__file__` уровня `tests/`
    или ниже, уровня, который не определяется, либо от корня репозитория,
    первый сегмент-каталог которого не определён или равен `tests`."""
    func = call.func
    pattern: list = []
    if _dotted(func) in WALK_FUNCTIONS:
        args = [*call.args, *(k.value for k in call.keywords)]
        if not args:
            return False
        path = args[0]
    elif isinstance(func, ast.Attribute) and func.attr in WALK_METHODS:
        path = func.value
        if func.attr in GLOB_METHODS and call.args:
            pattern = _segments(call.args[0], scope)
    else:
        return False
    info = _root_info(path, scope)
    if info is None:
        return False
    level, segments = info
    if level is None or level <= 1:
        return True
    segments = [*segments, *pattern]
    if ".." in segments:
        return True
    first = segments[0] if segments else UNKNOWN_SEGMENT
    return not _is_catalog(first) or first == SUITE_PACKAGE


def _is_test_name(name: str) -> bool:
    return name.startswith(("test", "Test")) or name.endswith("Test")


def _calls_suite_test(call: ast.Call, scope: _SuiteScope) -> bool:
    """Вызов тестового имени модуля `tests.<имя>` — по последнему сегменту;
    `run`/`debug` — у тестового класса либо его экземпляра."""
    func = call.func
    if isinstance(func, ast.Attribute) and func.attr in TEST_RUNNERS and \
            isinstance(func.value, ast.Call):
        ref = scope.suite_ref(_dotted(func.value.func))
        return bool(ref and ref[1]) and _is_test_name(ref[1][-1])
    ref = scope.suite_ref(_dotted(func))
    if not ref or not ref[1]:
        return False
    path = ref[1]
    return _is_test_name(path[-1]) or (
        path[-1] in TEST_RUNNERS and len(path) > 1
        and _is_test_name(path[-2]))


def _list_node(node, scope: _SuiteScope, seen: frozenset = frozenset()):
    """Список или кортеж — сам узел либо выражение, с которым связано имя."""
    if isinstance(node, (ast.List, ast.Tuple)):
        return node
    if isinstance(node, ast.Name) and node.id not in seen:
        for value in scope.values(node.id):
            found = _list_node(value, scope, seen | {node.id})
            if found is not None:
                return found
    return None


def _flat_elements(node, scope: _SuiteScope,
                   seen: frozenset = frozenset()) -> list:
    """Элементы списка с раскрытыми `*имя`."""
    elements = []
    for element in node.elts:
        if isinstance(element, ast.Starred) and \
                isinstance(element.value, ast.Name) and \
                element.value.id not in seen:
            inner = _list_node(element.value, scope)
            if inner is not None:
                elements += _flat_elements(inner, scope,
                                           seen | {element.value.id})
                continue
        elements.append(element)
    return elements


def _is_literal(node, value: str) -> bool:
    return isinstance(node, ast.Constant) and node.value == value


def _suite_literal(node) -> bool:
    """Строковый литерал (или начало f-строки) `tests` либо `tests/…`."""
    if isinstance(node, ast.JoinedStr) and node.values:
        node = node.values[0]
    return isinstance(node, ast.Constant) and isinstance(node.value, str) \
        and (node.value == SUITE_PACKAGE
             or node.value.startswith(f"{SUITE_PACKAGE}/"))


def _temporary(node, scope: _SuiteScope) -> bool:
    """Выражение от временного каталога: `tmp_path`, `tmp_path_factory`,
    вызов функции модуля `tempfile` или имя, связанное с таким вызовом."""
    for sub in _expanded(node, scope):
        if isinstance(sub, ast.Name) and sub.id in TEMPORARY_NAMES:
            return True
        if isinstance(sub, ast.Call):
            module, _, name = _dotted(sub.func).rpartition(".")
            if module in scope.tempfile_modules or (
                    not module and name in scope.tempfile_names):
                return True
    return False


def _runs_pytest_on_suite(call: ast.Call, scope: _SuiteScope) -> bool:
    """Запуск pytest (pytest.main, функция `subprocess` либо список с
    `"pytest"` первым или после `"-m"`) с путём набора в списке."""
    arg = call.args[0] if call.args else next(
        (k.value for k in call.keywords if k.arg == "args"), None)
    listed = None if arg is None else _list_node(arg, scope)
    if listed is None:
        return False
    elements = _flat_elements(listed, scope)
    if _mark_name(call.func, scope.aliases) != f"{PYTEST_MODULE}.main":
        if not _carries_child(arg, scope.pytest_names, pytest_only=True):
            return False
        leading = any(_is_literal(e, CHILD_PYTEST) and (
            i == 0 or _is_literal(elements[i - 1], "-m"))
            for i, e in enumerate(elements))
        if not leading and _dotted(call.func) not in scope.subprocess_calls:
            return False
    cwd = next((k.value for k in call.keywords if k.arg == "cwd"), None)
    sandboxed = cwd is not None and _temporary(cwd, scope)
    return any(_rooted(e, scope.roots, scope.owner)
               or _suite_literal(e) and not sandboxed for e in elements)


def _suite_module_ref(node, scope: _SuiteScope,
                      seen: frozenset = frozenset()) -> bool:
    """Аргумент загрузчика называет модуль набора: литерал `tests.…` или
    `tests/…`, имя, связанное с ним, `import_module` от них, имя или модуль
    импорта из `tests`."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.startswith((f"{SUITE_PACKAGE}.",
                                      f"{SUITE_PACKAGE}/"))
    if isinstance(node, (ast.List, ast.Tuple)):
        return any(_suite_module_ref(e, scope, seen) for e in node.elts)
    if isinstance(node, ast.Call):
        name = _dotted(node.func).rsplit(".", 1)[-1]
        return name in IMPORT_CALLS and bool(node.args) and \
            _suite_module_ref(node.args[0], scope, seen)
    if isinstance(node, (ast.Name, ast.Attribute)):
        if scope.suite_ref(_dotted(node)) is not None:
            return True
        if isinstance(node, ast.Name) and node.id not in seen:
            return any(_suite_module_ref(v, scope, seen | {node.id})
                       for v in scope.values(node.id))
    return False


def _loads_suite(call: ast.Call, scope: _SuiteScope) -> bool:
    func = call.func
    if not isinstance(func, ast.Attribute):
        return False
    args = [*call.args, *(k.value for k in call.keywords)]
    if func.attr == LOADER_CASE_CALL:
        refs = [scope.suite_ref(_dotted(a)) for a in args]
        return any(ref and ref[1] for ref in refs)
    if func.attr not in LOADER_MODULE_CALLS:
        return False
    return any(_suite_module_ref(a, scope) for a in args) or (
        func.attr == "discover"
        and any(_root_info(a, scope) is not None for a in args))


SUITE_RULES = ((SUITE_WALK, _walks_suite), (SUITE_CALL, _calls_suite_test),
               (SUITE_RUN, _runs_pytest_on_suite), (SUITE_RUN, _loads_suite))


def _suite_subject_hits(func, scope: _SuiteScope) -> list:
    """[(строка, признак, вызов)] — по находке на признак и строку."""
    found: dict = {}
    for node in ast.walk(func):
        if isinstance(node, ast.Call):
            for kind, rule in SUITE_RULES:
                if rule(node, scope):
                    found.setdefault((node.lineno, kind),
                                     ast.unparse(node.func))
    return [(line, kind, found[line, kind]) for line, kind in sorted(found)]


def suite_subject_findings(source: str, rel: str,
                           base: str | None = None) -> dict:
    """{«файл::функция»: [нарушения]} правила «предмет теста — настоящие
    файлы набора» исходника `source` файла `rel` (ADR-0033 п. 13).

    Признаки у функции верхнего уровня (или метода класса) вместе с
    вложенными функциями: обход каталога `tests/` от `__file__`, вызов
    тестовой функции другого файла набора, запуск pytest или загрузчика
    unittest по настоящему файлу набора. Имя модуля или функции несёт
    выражение, с которым связано. С базой `base` судятся только новые и
    изменённые функции (`_changed_functions`). `SyntaxError` разбора
    `source` пробрасывается, как у `findings`."""
    tree = ast.parse(source)
    module = _SuiteModule(tree, rel.removesuffix(".py").replace("/", "."))
    result = {}
    for qualname, func in _changed_functions(tree, base):
        hits = _suite_subject_hits(func, _SuiteScope(module, func))
        if hits:
            result[f"{rel}::{qualname}"] = [
                f"строка {line}: {SUITE_SUBJECT}: {kind} — {expr}; "
                f"{SUITE_SUBJECT_HINT}" for line, kind, expr in hits]
    return result
