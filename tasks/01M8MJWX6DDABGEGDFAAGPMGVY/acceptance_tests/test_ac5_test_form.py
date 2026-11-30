"""Форма тестов задачи: тесты AC-1–AC-4 — в долгоживущих файлах `tests/` с префиксом задачи, у каждого строка «Ловит мутацию», записи проектов читаются только в песочнице.

Группа: разовый
Зелёный с рождения: долгоживущие файлы задачи пишет сам test_author в этом же шаге — планка держит их форму, чтобы правка разработчика не сняла заявки мутаций и не увела чтение записей из песочницы.

Проверка статическая, по тексту файлов рабочей копии (`CODE_ROOT` помощника
пульта), без git и без импорта самих тестов: `ast` разбирает каждый
`tests/test_01m8mjwx6ddabgegdfaagpmgvy_*.py`.
"""
import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT  # noqa: E402

pytestmark = pytest.mark.size("small")

PREFIX = "test_01m8mjwx6ddabgegdfaagpmgvy_"
# Фикстуры pytest и песочницы `tests/fixtures.py`, уводящие пути `config`
# (или дающие временный каталог для их подмены) от главной копии.
SANDBOX_FIXTURES = {"tmp_path", "tmp_root", "initialized_tmp_root", "tmp_dir"}
# Обращения, которые читают записи проектов или пути `config`.
READER_ATTRS = {"load", "layers", "target", "main", "local_path", "TARGETS"}


def task_files() -> list:
    return sorted((Path(CODE_ROOT) / "tests").glob(PREFIX + "*.py"))


def parsed():
    return [(path, ast.parse(path.read_text(encoding="utf-8"))) for path in task_files()]


def is_fixture(node) -> bool:
    for deco in node.decorator_list:
        target = deco.func if isinstance(deco, ast.Call) else deco
        if isinstance(target, ast.Attribute) and target.attr == "fixture":
            return True
    return False


def arg_names(node) -> set:
    return {a.arg for a in node.args.args}


def touches_records(node, readers: set) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Attribute) and sub.attr in READER_ATTRS:
            return True
        if isinstance(sub, ast.Name) and (sub.id == "config" or sub.id in readers):
            return True
    return False


def module_functions(tree) -> list:
    return [n for n in tree.body if isinstance(n, ast.FunctionDef)]


def test_ac5_long_lived_files_hold_ac1_to_ac4():
    """Тесты AC-1–AC-4 лежат в долгоживущих файлах задачи с именем в нижнем регистре.

    Сценарий: в `tests/` рабочей копии есть файлы
    `test_01m8mjwx6ddabgegdfaagpmgvy_<имя>.py`, `<имя>` — из `[a-z0-9_]`; их
    функции модуля покрывают `test_ac1_…`–`test_ac4_…`, каждый файл несёт
    строку `Группа: долгоживущий`.

    Ловит мутацию: тесты критерия перенесены в планку или в файл без
    префикса задачи — функций `test_ac<n>_` в файлах задачи нет; файл
    назван в верхнем регистре — шаблон его не находит.
    """
    files = parsed()
    assert files, f"нет файлов {PREFIX}*.py в {Path(CODE_ROOT) / 'tests'}"
    names = set()
    for path, tree in files:
        rest = path.stem[len(PREFIX):]
        assert rest and all(c in "abcdefghijklmnopqrstuvwxyz0123456789_" for c in rest), path
        assert "Группа: долгоживущий" in (ast.get_docstring(tree) or ""), path
        names |= {f.name for f in module_functions(tree)}
    for n in range(1, 5):
        assert any(name.startswith(f"test_ac{n}_") for name in names), (n, sorted(names))


def test_ac5_every_test_has_mutation_claim():
    """Каждая тестовая функция файлов задачи несёт в докстринге строку «Ловит мутацию: …».

    Ловит мутацию: у добавленного или переписанного теста строка заявки
    снята или заменена формой «Зелёный с рождения» — функция найдена без
    «Ловит мутацию:».
    """
    missing = []
    for path, tree in parsed():
        for fn in module_functions(tree):
            if fn.name.startswith("test_") and "Ловит мутацию:" not in (ast.get_docstring(fn) or ""):
                missing.append(f"{path.name}::{fn.name}")
    assert task_files() and not missing, missing


def test_ac5_records_read_only_in_sandbox():
    """Тест, читающий записи проектов или пути `config`, берёт песочницу — фикстуру временного каталога.

    Сценарий: для каждого файла задачи помощники модуля, которые обращаются
    к `config` или к чтению записей (`load`, `layers`, `target`, `main`,
    `local_path`, `TARGETS`), — «читатели» (транзитивно); фикстура
    «песочная», если берёт `tmp_path`/`tmp_root`/`initialized_tmp_root`/
    `tmp_dir` или другую песочную фикстуру. Тестовая функция, которая
    касается читателя, обязана брать песочную фикстуру. В тексте файлов нет
    `config.ROOT` и `Path(__file__)` — якорей на главную копию.

    Ловит мутацию: тест вызывает `targets.load()` без фикстуры подмены
    путей — читает настоящий `targets.yaml` главной копии; путь записи
    якорён на `config.ROOT`.
    """
    bad = []
    for path, tree in parsed():
        text = path.read_text(encoding="utf-8")
        for anchor in ("config.ROOT", "Path(__file__)"):
            if anchor in text:
                bad.append(f"{path.name}: {anchor}")
        funcs = module_functions(tree)
        fixtures = {f.name: f for f in funcs if is_fixture(f)}
        sandboxed = set()
        changed = True
        while changed:
            changed = False
            for name, fn in fixtures.items():
                if name not in sandboxed and arg_names(fn) & (SANDBOX_FIXTURES | sandboxed):
                    sandboxed.add(name)
                    changed = True
        helpers = [f for f in funcs if not f.name.startswith("test_") and f.name not in fixtures]
        readers = set()
        changed = True
        while changed:
            changed = False
            for fn in helpers:
                if fn.name not in readers and touches_records(fn, readers):
                    readers.add(fn.name)
                    changed = True
        readers |= {n for n, f in fixtures.items() if touches_records(f, readers)}
        for fn in funcs:
            if not fn.name.startswith("test_"):
                continue
            args = arg_names(fn)
            if touches_records(fn, readers) or args & readers:
                if not args & (SANDBOX_FIXTURES | sandboxed):
                    bad.append(f"{path.name}::{fn.name}")
    assert task_files() and not bad, bad
