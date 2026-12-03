#!/usr/bin/env python3
"""Деление полного набора `tests/` на части CI и склейка отчётов junit
частей (SPEC 01M8WG37MED5QWDVMJT07D6GA6, требования 1-2; ADR-0033, поправка
02.12; находка CR-2026-12-02-1).

Задание полного набора идёт одним заданием дольше цели 600 с; деление на
части по хэшу пути файла даёт задание частей около 480 с. Сценарий —
только стандартная библиотека, пакет пульта не импортирует (тот же
контракт, что у `scripts/plan_appendix_ci.py`), и живёт двумя жизнями —
сценарием и модулем `scripts.ci_suite_parts`.

Команды (`python3 scripts/ci_suite_parts.py <команда>`), коды: 0 — успех,
1 — отказ с причиной в stderr, 2 — неверные аргументы (возвратом `main`,
не `SystemExit`):

- `select --part K --parts N [--root DIR] --out FILE` — пути части K в
  FILE по одному на строку (файл аргументов pytest `@FILE`); пустая часть
  — код 1 без файла: pytest с пустым `@FILE` пошёл бы по всему каталогу;
- `merge --parts N --dir DIR --out FILE` — отчёты `junit.xml` последних
  попыток частей (каталоги артефактов `junit-part-<часть>-<попытка>`)
  склеиваются в один отчёт, который разбирает пульт
  (`forge.parse_junit_times`); неполный набор частей — код 1 без файла,
  иначе пульт прочёл бы его как полный;
- `check-publication --parts N --dir DIR --own FILE` — публикация
  итогового задания (`scripts/plan_appendix_ci.py --publication-file`)
  совпадает с публикацией каждой части по исходу и списку диффов.

Форма имени каталога отчёта части `junit-part-<часть>-<попытка>` —
предпосылка коммита Оператора, включающего деление в `ci.yml`
(`OPERATOR-CR1-ci-split.md`); каталог не в этой форме — отказ, а не
пропуск (ADR-0002).
"""
import argparse
import hashlib
import math
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

TESTS_DIR = "tests"
TEST_FILE_GLOB = "test_*.py"
PART_DIR_RE = re.compile(r"junit-part-(\d+)-(\d+)")
PART_REPORT = "junit.xml"
PART_PUBLICATION = "publication.txt"
MERGED_SUITE_NAME = "pytest"
COUNT_ATTRS = ("tests", "failures", "errors", "skipped")
# Своя копия формы строки публикации `scripts/plan_appendix_ci.py`
# (`publication_line`) и разбора пульта (`ci.parse_publication`): сценарий
# пакет пульта не импортирует.
_PUBLICATION_RE = re.compile(
    r"::notice title=plan-appendix-docs::ref=([^;]*); "
    r"outcome=([^;]*); diffs=(.*)")


def part_of(path: str, parts: int) -> int:
    """Номер части пути от 1 до `parts`: остаток sha256 пути (от корня
    репозитория, через `/`) в UTF-8 по числу частей плюс один. Не
    встроенный `hash()`: он солится на каждый процесс, и части разных
    заданий CI разошлись бы."""
    if parts < 1:
        raise ValueError(f"число частей {parts} — ждётся не меньше 1")
    digest = hashlib.sha256(path.encode("utf-8")).hexdigest()
    return int(digest, 16) % parts + 1


def select(root: Path, part: int, parts: int) -> list[str]:
    """Отсортированные пути `tests/**/test_*.py` под `root` (от `root`,
    через `/`), чей `part_of` равен `part`."""
    if parts < 1:
        raise ValueError(f"число частей {parts} — ждётся не меньше 1")
    if not 1 <= part <= parts:
        raise ValueError(f"часть {part} вне 1..{parts}")
    root = Path(root)
    found = (p.relative_to(root).as_posix()
             for p in (root / TESTS_DIR).rglob(TEST_FILE_GLOB) if p.is_file())
    return sorted(rel for rel in found if part_of(rel, parts) == part)


def _number_attr(suite, name: str, what: str) -> tuple:
    """(целое значение счётчика `testsuite`, причина отказа); атрибута нет
    — ноль, как у pytest без провалов."""
    raw = suite.get(name)
    if raw is None:
        return 0, ""
    try:
        return int(raw), ""
    except ValueError:
        return None, f"{what}: атрибут {name} {raw!r} — не целое число"


def merge_reports(reports: list[bytes]) -> tuple[bytes | None, str]:
    """(один отчёт junit из отчётов частей, причина отказа).

    Корень `testsuites` с одним `testsuite name="pytest"`; элементы
    `testcase` частей переносятся целиком в порядке частей; `tests`,
    `failures`, `errors`, `skipped` — суммы, `time` — наибольшее из
    `testsuite@time` частей (части идут параллельно). Отказы — те же, что у
    разбора пульта (`forge.parse_junit_times`), плюс повтор ключа между
    частями: склеенный отчёт обязан разбираться пультом."""
    if not reports:
        return None, "отчётов частей нет"
    totals = dict.fromkeys(COUNT_ATTRS, 0)
    longest = None
    cases = []
    seen: dict[str, int] = {}
    for number, text in enumerate(reports, 1):
        what = f"отчёт части {number}"
        if b"<!DOCTYPE" in text.upper() or b"<!ENTITY" in text.upper():
            return None, f"{what}: отчёт с объявлением DTD не разбирается"
        try:
            root = ElementTree.fromstring(text)
        except ElementTree.ParseError as exc:
            return None, f"{what}: отчёт junit не разобран: {exc}"
        suites = list(root.iter("testsuite"))
        if len(suites) != 1:
            return None, (f"{what}: в отчёте {len(suites)} элементов "
                          f"testsuite — ждётся ровно один")
        suite = suites[0]
        raw = suite.get("time")
        try:
            seconds = float(raw)
        except (TypeError, ValueError):
            seconds = math.nan
        if not math.isfinite(seconds):
            return None, f"{what}: атрибут time {raw!r} — не число секунд"
        longest = seconds if longest is None else max(longest, seconds)
        for name in COUNT_ATTRS:
            value, why = _number_attr(suite, name, what)
            if value is None:
                return None, why
            totals[name] += value
        for case in suite.iter("testcase"):
            key = f"{case.get('classname', '')}::{case.get('name', '')}"
            if key in seen:
                where = ("в той же части" if seen[key] == number
                         else f"и в отчёте части {seen[key]}")
                return None, f"{what}: ключ {key} встречается {where}"
            seen[key] = number
            cases.append(case)
    merged = ElementTree.Element("testsuites")
    suite = ElementTree.SubElement(merged, "testsuite", {
        "name": MERGED_SUITE_NAME,
        **{name: str(totals[name]) for name in COUNT_ATTRS},
        "time": str(longest)})
    suite.extend(cases)
    return ElementTree.tostring(merged, encoding="utf-8",
                                xml_declaration=True), ""


def latest_part_dirs(parent: Path,
                     parts: int) -> tuple[dict[int, Path] | None, str]:
    """({часть: каталог артефакта последней попытки части}, причина отказа)
    под `parent`. Номер попытки сравнивается числом: попытка 10 новее 9."""
    if parts < 1:
        return None, f"число частей {parts} — ждётся не меньше 1"
    parent = Path(parent)
    try:
        entries = sorted(parent.iterdir())
    except OSError as exc:
        return None, f"каталог артефактов частей {parent} не прочитан: {exc}"
    latest: dict[int, tuple[int, Path]] = {}
    for entry in entries:
        match = PART_DIR_RE.fullmatch(entry.name)
        if match is None or not entry.is_dir():
            return None, (f"{entry.name}: не каталог артефакта части формы "
                          f"junit-part-<часть>-<попытка>")
        part, attempt = int(match.group(1)), int(match.group(2))
        if not 1 <= part <= parts:
            return None, (f"{entry.name}: часть {part} вне 1..{parts}")
        if part not in latest or attempt > latest[part][0]:
            latest[part] = (attempt, entry)
    missing = [part for part in range(1, parts + 1) if part not in latest]
    if missing:
        return None, (f"нет каталога артефакта: "
                      f"{', '.join(f'часть {p}' for p in missing)} из {parts}")
    chosen = {part: latest[part][1] for part in range(1, parts + 1)}
    for part, path in chosen.items():
        if not (path / PART_REPORT).is_file():
            return None, (f"часть {part}: в каталоге {path.name} нет "
                          f"{PART_REPORT}")
    return chosen, ""


def _publication(line: str) -> tuple[str, list[str]] | None:
    """(исход, упорядоченный список дайджестов) строки публикации; None —
    строка не в форме. `ref` не сравнивается: у частей и итогового задания
    он один по построению, а расхождение исхода видно и без него."""
    match = _PUBLICATION_RE.fullmatch(line)
    if match is None:
        return None
    diffs = [d for d in match.group(3).split(",") if d]
    return match.group(2), diffs


def publication_errors(own: str | None,
                       parts: dict[int, str | None]) -> list[str]:
    """Расхождения публикации итогового задания `own` (None — публикации
    нет) с публикациями частей; пустой список — совпадают."""
    errors = []
    mine = None if own is None else _publication(own)
    if own is not None and mine is None:
        errors.append(f"публикация итогового задания не в форме: {own!r}")
    for part in sorted(parts):
        line = parts[part]
        if line is None and own is None:
            continue
        if line is None:
            errors.append(f"часть {part}: публикации нет, у итогового "
                          f"задания есть")
            continue
        if own is None:
            errors.append(f"часть {part}: публикация есть, у итогового "
                          f"задания нет")
            continue
        theirs = _publication(line)
        if theirs is None:
            errors.append(f"часть {part}: публикация не в форме: {line!r}")
            continue
        if mine is None:
            continue
        if theirs[0] != mine[0]:
            errors.append(f"часть {part}: исход {theirs[0]} против "
                          f"{mine[0]} у итогового задания")
        if theirs[1] != mine[1]:
            errors.append(f"часть {part}: список диффов "
                          f"{','.join(theirs[1]) or '-'} против "
                          f"{','.join(mine[1]) or '-'} у итогового задания")
    return errors


class _UsageError(Exception):
    """Неверные аргументы командной строки: код 2 возвратом `main`."""


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _UsageError(message)


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="ci_suite_parts.py",
                     description="Части полного набора tests/ для CI.")
    commands = parser.add_subparsers(dest="command", required=True)
    pick = commands.add_parser("select")
    pick.add_argument("--part", type=int, required=True)
    pick.add_argument("--parts", type=int, required=True)
    pick.add_argument("--root", default=".")
    pick.add_argument("--out", required=True)
    merge = commands.add_parser("merge")
    merge.add_argument("--parts", type=int, required=True)
    merge.add_argument("--dir", required=True)
    merge.add_argument("--out", required=True)
    check = commands.add_parser("check-publication")
    check.add_argument("--parts", type=int, required=True)
    check.add_argument("--dir", required=True)
    check.add_argument("--own", required=True)
    return parser


def _write(path: str, data: bytes) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def _read_line(path: Path) -> str | None:
    """Строка публикации файла без завершающего перевода строки; файла нет
    — None (публикации нет)."""
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8").rstrip("\r\n")


def _select(args) -> int:
    chosen = select(Path(args.root), args.part, args.parts)
    if not chosen:
        print(f"часть {args.part}/{args.parts} пуста — файл {args.out} не "
              f"пишется", file=sys.stderr)
        return 1
    _write(args.out, ("\n".join(chosen) + "\n").encode("utf-8"))
    print(f"часть {args.part}/{args.parts}: файлов {len(chosen)} → {args.out}")
    return 0


def _merge(args) -> int:
    chosen, why = latest_part_dirs(Path(args.dir), args.parts)
    if chosen is None:
        print(f"отчёты частей не склеены: {why}", file=sys.stderr)
        return 1
    reports = [(chosen[part] / PART_REPORT).read_bytes()
               for part in sorted(chosen)]
    merged, why = merge_reports(reports)
    if merged is None:
        print(f"отчёты частей не склеены: {why}", file=sys.stderr)
        return 1
    _write(args.out, merged)
    print(f"отчёты частей "
          f"{', '.join(chosen[p].name for p in sorted(chosen))} склеены → "
          f"{args.out}")
    return 0


def _check_publication(args) -> int:
    chosen, why = latest_part_dirs(Path(args.dir), args.parts)
    if chosen is None:
        print(f"публикации частей не сверены: {why}", file=sys.stderr)
        return 1
    try:
        own = _read_line(Path(args.own))
        parts = {part: _read_line(path / PART_PUBLICATION)
                 for part, path in chosen.items()}
    except (OSError, UnicodeDecodeError) as exc:
        print(f"публикации частей не сверены: файл публикации не прочитан "
              f"— {exc}", file=sys.stderr)
        return 1
    errors = publication_errors(own, parts)
    for error in errors:
        print(f"::error::публикация приложений PLAN: {error}",
              file=sys.stderr)
    if not errors:
        print(f"публикация итогового задания совпадает с публикациями "
              f"{args.parts} частей")
    return 1 if errors else 0


COMMANDS = {"select": _select, "merge": _merge,
            "check-publication": _check_publication}


def main(argv: list[str]) -> int:
    try:
        args = _parser().parse_args(argv)
    except _UsageError as exc:
        print(f"неверные аргументы: {exc}", file=sys.stderr)
        return 2
    if args.parts < 1:
        print(f"неверные аргументы: число частей {args.parts} — ждётся не "
              f"меньше 1", file=sys.stderr)
        return 2
    part = getattr(args, "part", None)
    if part is not None and not 1 <= part <= args.parts:
        print(f"неверные аргументы: часть {part} вне 1..{args.parts}",
              file=sys.stderr)
        return 2
    return COMMANDS[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
