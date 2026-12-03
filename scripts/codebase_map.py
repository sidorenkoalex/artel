#!/usr/bin/env python3
"""Codebase-map пульта: детерминированная карта модулей пакетов.

Использование:
    python3 scripts/codebase_map.py
Корень дерева, которое картируется, — `git rev-parse --show-toplevel` от
каталога САМОГО сценария (SPEC 01M4G8KPP8DVNBCPGCAPSVMAKZ, требование 1),
не от cwd: 05.10 сценарий рабочей копии задачи, запущенный из каталога
документов задачи внутри главной копии пульта, переписал карту главной
копии. Подкаталог запуска не важен и прежним путём (SPEC
01M1SAA01YRRTWAVADT2F81RRQ, AC-4/AC-7, инцидент 05.09 с cwd внутри
`tasks/<id>/acceptance_tests/`). Пульт и CI зовут сценарий того дерева,
которое картируют, — результат тот же, что раньше давал cwd.

Перебирает `orchestrator/`, `scripts/`, `tests/` РЕКУРСИВНО — вместе с
модулями подпакетов (`orchestrator/doctor/`, `orchestrator/advance_gates/`,
`orchestrator/providers/`): требование «только верхний уровень» из SPEC
T027 устарело, когда подпакеты появились в фазе R, и 34 модуля переставали
быть видны и карте, и брифу роли. Служебные каталоги (`__pycache__`,
скрытые) в перечень не входят. Разбор — статический (`ast`), файлы не исполняются
и не импортируются: содержимое чужого дерева — данные, не код для запуска.
Выход: `<корень дерева сценария>/docs/codebase-map.md`. Код возврата: 0 — успех, иначе — сбой
(ADR-0003 3б: карта никогда не выдаётся за актуальную молча).
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

MODULE_DIRS = ("orchestrator", "scripts", "tests")
OUTPUT_PATH = Path("docs") / "codebase-map.md"
NO_DOCSTRING_MARK = "нет docstring"
# Каталоги, чьё содержимое в перечень модулей не входит: байткод-кэш и
# любые скрытые служебные каталоги внутри зоны карты.
SERVICE_DIR_NAMES = ("__pycache__",)


class ModuleInfo:
    def __init__(self, rel_path, purpose, public_functions, imports):
        self.rel_path = rel_path
        self.purpose = purpose
        self.public_functions = public_functions
        self.imports = imports  # dotted-имена, до резолюции в перечень


def _is_service_path(rel_path: Path) -> bool:
    """Путь лежит внутри служебного каталога — байткод-кэша или скрытого."""
    return any(part in SERVICE_DIR_NAMES or part.startswith(".")
               for part in rel_path.parts[:-1])


def discover_module_paths(root: Path) -> list:
    """Отсортированный список путей .py-модулей перечня, включая подпакеты.

    Ключ сортировки — кортеж сегментов относительного пути, а не имя
    файла: только так модули одного подпакета идут в карте непрерывным
    блоком (SPEC 01M3FTQ16M3VVXPPFCC0BGA39V, AC-4), а не расходятся по
    алфавиту между модулями верхнего уровня. Для модулей верхнего уровня
    порядок при этом прежний — у них общий префикс, а последний сегмент
    и есть имя файла.
    """
    paths = []
    for directory in MODULE_DIRS:
        dir_path = root / directory
        if not dir_path.is_dir():
            continue
        found = [p for p in dir_path.rglob("*.py")
                 if not _is_service_path(p.relative_to(root))]
        paths.extend(sorted(found, key=lambda p: p.relative_to(root).parts))
    return paths


def module_dotted_name(rel_path: Path) -> str:
    """Путь модуля -> dotted-имя для сопоставления с import-выражениями.

    Имя строится по пути ЦЕЛИКОМ (`orchestrator/doctor/preflight.py` ->
    `orchestrator.doctor.preflight`): иначе модуль подпакета не совпал бы
    ни с одним реальным import-выражением.

    `__init__.py` пакета называется именем его директории
    (`orchestrator`, `orchestrator.doctor`), а не `…__init__` — так на
    него ссылаются `import orchestrator` и `from . import config` внутри
    пакета.
    """
    if rel_path.stem == "__init__":
        return module_package_name(rel_path)
    return ".".join(rel_path.parts[:-1] + (rel_path.stem,))


def module_package_name(rel_path: Path) -> str:
    """Dotted-имя пакета, ВНУТРИ которого лежит модуль — база, против
    которой резолвятся его относительные импорты (`orchestrator/doctor/
    preflight.py` -> `orchestrator.doctor`)."""
    return ".".join(rel_path.parts[:-1])


def extract_purpose(tree: ast.Module) -> str:
    docstring = ast.get_docstring(tree)
    if not docstring:
        return NO_DOCSTRING_MARK
    first_line = docstring.strip().splitlines()[0].strip()
    return first_line or NO_DOCSTRING_MARK


def extract_public_functions(tree: ast.Module) -> list:
    """Публичные функции верхнего уровня — только `tree.body`, не
    `ast.walk`: методы классов и вложенные def'ы не входят в перечень."""
    names = [
        node.name for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not node.name.startswith("_")
    ]
    return sorted(names)


def extract_imported_dotted_names(tree: ast.Module, package: str) -> set:
    """Dotted-имена, на которые модуль похоже ссылается импортом.

    `ast.walk`, не только `tree.body`: импорт бывает под `if`/`try`
    (см. orchestrator/artel.py).

    `package` — dotted-имя пакета самого модуля (`orchestrator` для
    модуля верхнего уровня, `orchestrator.doctor` для модуля подпакета).
    Относительный импорт уровня N отсчитывается от него вверх на N-1
    сегментов: `from . import x` внутри `orchestrator.doctor` —
    `orchestrator.doctor.x`, `from .. import y` — `orchestrator.y`.
    Уровень глубже корня пакета указывать некуда, такой импорт
    пропускается.
    """
    referenced = set()
    package_parts = package.split(".") if package else []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                referenced.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                if not node.module:
                    continue
                base = node.module
            elif node.level <= len(package_parts):
                anchor = ".".join(
                    package_parts[:len(package_parts) - node.level + 1])
                base = f"{anchor}.{node.module}" if node.module else anchor
            else:
                continue
            referenced.add(base)
            for alias in node.names:
                referenced.add(f"{base}.{alias.name}")
    return referenced


def parse_module(path: Path, root: Path) -> ModuleInfo:
    rel_path = path.relative_to(root)
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(rel_path))
    purpose = extract_purpose(tree)
    public_functions = extract_public_functions(tree)
    imports = extract_imported_dotted_names(tree, module_package_name(rel_path))
    return ModuleInfo(rel_path, purpose, public_functions, imports)


def build_modules(root: Path) -> list:
    modules = [parse_module(p, root) for p in discover_module_paths(root)]
    dotted_to_module = {module_dotted_name(m.rel_path): m for m in modules}

    resolved_imports = {}
    imported_by = {m.rel_path.as_posix(): [] for m in modules}
    for module in modules:
        # `__init__.py` исключён как ЦЕЛЬ зависимости (SPEC T034, требование
        # 8, ревью T027): `from . import x, y` резолвит уровень-1 импорт без
        # имени (см. `extract_imported_dotted_names`) в том числе к голому
        # имени пакета — почти каждый модуль пакета попутно "импортирует"
        # __init__.py, и он же оказывается в «Импортируется» почти у всех.
        # Это шум формы, а не сигнал о зависимости от содержимого файла;
        # единственный код-потребитель карты (`orchestrator/brief.py`)
        # встраивает карту целиком и по этим спискам не ходит — исключение
        # им ничего не ломает.
        targets = sorted({
            dotted_to_module[d].rel_path.as_posix()
            for d in module.imports
            if d in dotted_to_module and dotted_to_module[d] is not module
            and dotted_to_module[d].rel_path.name != "__init__.py"
        })
        resolved_imports[module.rel_path.as_posix()] = targets
        for target in targets:
            imported_by[target].append(module.rel_path.as_posix())

    for key in imported_by:
        imported_by[key].sort()

    return modules, resolved_imports, imported_by


def map_stats(map_text: str) -> dict:
    """Статистика уже готового текста карты — чистая функция, без диска
    и git (01M1RFVWV6WWTXRC5F40K61632, требование 1, AC-1).

    Секция — тот же структурный разбор, что и сам формат `render()`:
    `## <путь>` до следующего `## ` или до конца текста. `bytes_by_dir`
    суммирует байты секций по каталогу верхнего уровня их пути;
    `top_sections` — пять самых крупных по убыванию размера.
    `bytes_projection` кладётся только если в модуле уже есть
    `project_for_brief` (AC-3) — на сегодня нет, ключ отсутствует
    целиком.
    """
    headers = re.findall(r"^## (.+)$", map_text, re.M)
    bytes_by_dir = {d: 0 for d in MODULE_DIRS}
    sizes = []
    search_start = 0
    for header in headers:
        marker = f"## {header}"
        start = map_text.index(marker, search_start)
        rest = map_text[start + len(marker):]
        next_marker = rest.find("\n## ")
        block = marker + (rest if next_marker == -1 else rest[:next_marker])
        size = len(block.encode("utf-8"))
        top_dir = header.split("/")[0]
        bytes_by_dir[top_dir] = bytes_by_dir.get(top_dir, 0) + size
        sizes.append((header, size))
        search_start = start + len(marker)

    top_sections = sorted(sizes, key=lambda item: -item[1])[:5]
    result = {
        "bytes_total": len(map_text.encode("utf-8")),
        "sections_total": len(headers),
        "bytes_by_dir": bytes_by_dir,
        "top_sections": [{"name": name, "bytes": size}
                         for name, size in top_sections],
    }
    project_for_brief = globals().get("project_for_brief")
    if project_for_brief is not None:
        result["bytes_projection"] = len(
            project_for_brief(map_text).encode("utf-8"))
    return result


_SECTION_START_RE = re.compile(r"(?m)^(?=## )")
_SECTION_FIELDS = ("purpose", "functions", "imports", "imported_by")
# Поля, оставляемые проекцией по виду секции (SPEC
# 01M1RFQ52S0VD22J628TXX96XS, требование 1, AC-2/AC-3) — единственное
# место правил проекции, таблица вместо регулярок по вызывающему коду.
_KEPT_FIELDS_BY_KIND = {
    "orchestrator": ("purpose", "functions", "imports"),
    "scripts": ("purpose", "functions", "imports"),
    "tests": (),
}


def _section_kind(rel: str) -> str | None:
    top = rel.split("/", 1)[0]
    return top if top in _KEPT_FIELDS_BY_KIND else None


def _project_section(section: str) -> str:
    """Одна секция `## <путь>\\n\\n...` — блоки полей разделены пустой
    строкой в том же порядке, в котором их пишет `render` (Назначение,
    Публичные функции, Импортирует, Импортируется), без пустых строк
    внутри блока (список функций — подряд идущие `- \\`имя\\``) — деление
    по `\\n\\n` режет ровно по границам полей. `rstrip("\\n")` перед
    делением снимает разницу в хвостовых переводах строк последней секции
    файла (`render` завершает документ ровно одним `\\n`, а не секцию
    отдельно) — иначе он прилипал бы к значению последнего поля и терялся
    бы вместе с ним, когда это поле как раз отбрасывается проекцией."""
    parts = section.rstrip("\n").split("\n\n")
    heading, field_blocks = parts[0], parts[1:1 + len(_SECTION_FIELDS)]
    rel = heading[len("## "):].strip()
    kind = _section_kind(rel)
    if kind == "tests":
        return ""
    if kind is None or len(field_blocks) < len(_SECTION_FIELDS):
        return section
    fields = dict(zip(_SECTION_FIELDS, field_blocks))
    kept = [heading] + [fields[name] for name in _KEPT_FIELDS_BY_KIND[kind]]
    return "\n\n".join(kept) + "\n\n"


def project_for_brief(map_text: str) -> str:
    """Облегчённая проекция карты для брифа роли (SPEC
    01M1RFQ52S0VD22J628TXX96XS, требование 1): чистая функция
    строка-в-строку, без чтения диска и без git — вызывающий код
    (`orchestrator/brief.py`) сам решает, какой текст ей передать (уже
    сверенный на свежесть/регенерированный).

    Шапка и порядок/заголовки оставшихся секций не меняются (AC-4/AC-5).
    Для секций
    `orchestrator/*`/`scripts/*` остаются блоки «Назначение»/«Публичные
    функции»/«Импортирует», блок «Импортируется» удаляется (AC-2). Для
    секций `tests/*` удаляются и заголовок, и поля. Идемпотентна (AC-7):
    секция короче четырёх полей (уже спроецированная) возвращается как
    есть, а не режется повторно."""
    chunks = _SECTION_START_RE.split(map_text)
    header, sections = chunks[0], chunks[1:]
    return header + "".join(_project_section(s) for s in sections)


def git_head_sha(root: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root,
        capture_output=True, text=True, check=True)
    return result.stdout.strip()


def repo_root(cwd: Path) -> Path:
    """Корень git-дерева, содержащего `cwd` (SPEC 01M1SAA01YRRTWAVADT2F81RRQ,
    AC-4/AC-7): `git rev-parse --show-toplevel`, не сам `cwd` — единственный
    способ узнать корень, не зависящий от того, на какой глубине подкаталога
    запущен генератор."""
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=cwd,
        capture_output=True, text=True, check=True)
    return Path(result.stdout.strip()).resolve()


def render(modules, resolved_imports, imported_by, sha: str) -> str:
    lines = ["---", f"built_at_sha: {sha}", "---", "",
             "# Codebase-map пульта", "",
             "Автосгенерировано `scripts/codebase_map.py` — правки руками "
             "теряются при следующем запуске.", ""]

    for module in modules:
        rel = module.rel_path.as_posix()
        lines.append(f"## {rel}")
        lines.append("")
        lines.append(f"**Назначение:** {module.purpose}")
        lines.append("")
        if module.public_functions:
            lines.append("**Публичные функции:**")
            for name in module.public_functions:
                lines.append(f"- `{name}`")
        else:
            lines.append("**Публичные функции:** (нет)")
        lines.append("")

        imports_of = resolved_imports[rel]
        lines.append("**Импортирует:** " +
                     (", ".join(f"`{m}`" for m in imports_of) or "—"))
        lines.append("")

        importers = imported_by[rel]
        lines.append("**Импортируется:** " +
                     (", ".join(f"`{m}`" for m in importers) or "—"))
        lines.append("")

    return "\n".join(lines).rstrip("\n") + "\n"


def build_text(root: Path, sha: str) -> str:
    """Текст карты дерева `root` с `built_at_sha: <sha>` — в памяти, без
    записи на диск: им пользуются и `main`, и сборка брифа пульта (SPEC
    01M8WA24FQVXAAG8VJ1P7D3KW9, требование 2), которой запись в главную
    копию запрещена."""
    return render(*build_modules(root), sha)


def content_without_sha(text: str) -> str:
    """Текст карты без строк `built_at_sha:` — сверка содержимым: sha
    меняется на каждой сборке и сам по себе не отличие карты. Правило —
    как у `fsm_postmerge._map_content_without_sha`: оставшиеся строки
    склеены переводом строки, хвостовой перевод строки не сохраняется."""
    return "\n".join(line for line in text.splitlines()
                     if not line.startswith("built_at_sha:"))


def main() -> int:
    root = repo_root(Path(__file__).resolve().parent)
    sha = git_head_sha(root)
    text = build_text(root, sha)

    output_path = root / OUTPUT_PATH
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
