"""Строка мандата Оператора: один разбор на все три места и проверка
элементов при записи ответа (SPEC 01M3GKJBXEBHB6ZA48J7VG8Z8W, требования
1-2).

До этой задачи «маркер → список элементов» разбирался трижды независимо —
в `orchestrator/answer.py`, в гейте зон и в гейте неослабления тестов, — и
элемент, не совпавший ни с одним путём, гейтом МОЛЧА не засчитывался
(прецедент 26.09: «Расширение зон разрешено: orchestrator/artel.py —
только разбор аргументов…» — элемент после пути пояснение, не путь).
Здесь живёт единственный разбор (`elements`) и единственное правило
годности элемента (`refusals`); накопление элементов по строкам и по
файлам ANSWER остаётся за потребителями — разбирается ОДНА строка.

Оба маркера мандата стоят тоже здесь, а не по прежним адресам
(`zones._ZONES_MANDATE_MARKER`, `test_integrity.
TEST_WEAKENING_MANDATE_MARKER` — теперь реэкспорт): проверка требования 2
обязана перебрать оба вида мандата, а при маркерах по старым адресам
импорт был бы циклом (`mandate` -> `test_integrity` -> `zones` ->
`mandate`).
"""
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from scripts import guard

from .. import gitcmd

# Маркер мандата Оператора на расширение зон (SPEC 01M1P9QCHPHSCEA6TK13PV85SP,
# ANSWER-1.md, п.2, канал ADR-0012) — строка в ЛЮБОМ ANSWER-n.md задачи,
# разбирается только по этому префиксу; свободный текст ANSWER не
# анализируется.
_ZONES_MANDATE_MARKER = "Расширение зон разрешено:"

# Маркер мандата Оператора на ослабление тестов (SPEC
# 01M3FQ2V77QNK95Z599DM124QN, требование 4) — по образцу маркера зон выше:
# разбирается только по этому префиксу и перечню через запятую, свободный
# текст ANSWER (в том числе ссылка на основание) не анализируется.
TEST_WEAKENING_MANDATE_MARKER = "Ослабление тестов разрешено:"

# Маркер мандата Оператора на зависимости мержа (SPEC
# 01M44EP0D47F498TEE08MNGBYT, требование 3): элементы — id задач (полные или
# префиксы) либо одно слово «нет»; строка задаёт новое значение
# `merge_after` целиком. Элементы — не пути: их проверяет по БД
# `orchestrator/merge_after.py`, а не правила путей ниже.
MERGE_AFTER_MANDATE_MARKER = "Зависимости мержа:"

# Маркер мандата Оператора на ослабление ОДНОГО теста компонента по его
# идентификатору (SPEC 01M5D02N3B428V8BWC3PAM9QCT, требование 1; ADR-0026
# п. 3): имя теста Vitest несёт пробелы, « > » и запятые, поэтому строка
# несёт ровно один идентификатор и по запятым не делится (`id_elements`).
TEST_ID_MANDATE_MARKER = "Ослабление теста по идентификатору разрешено:"

# Все виды мандата. Порядок — порядок появления в пульте, на результат не
# влияет.
MANDATE_MARKERS = (_ZONES_MANDATE_MARKER, TEST_WEAKENING_MANDATE_MARKER,
                   MERGE_AFTER_MANDATE_MARKER, TEST_ID_MANDATE_MARKER)

# Причина отказа идентификатору, который построчный разбор и ячейка
# матрицы передать не могут (обратная кавычка ограничивает ячейку, «|» —
# столбец таблицы).
FILE_MANDATE_REASON = "такой тест покрывается мандатом на путь файла"

# Путь репозитория в элементе мандата: буквы, цифры, `_`, `-`, `.` и `/`.
# Абсолютный путь отсекается требованием к первому символу, сегмент `..` —
# отдельной проверкой в `_looks_like_path` (регулярному выражению его
# удобнее не знать).
_PATH_RE = re.compile(r"[A-Za-z0-9_.][A-Za-z0-9_./-]*\Z")

# Часть квалифицированного имени за `::` (`<Класс>`, `<метод>`) — то же
# подмножество, что даёт `guard.qualified_test_methods` на именах питона.
_NAME_PART_RE = re.compile(r"[A-Za-z0-9_]+\Z")


def _split_zone_paths(raw) -> list[str]:
    """Список путей через запятую — тот же формат, что несёт `zones:` части
    1 (01M1NKVPD2A79PQ6K0JVV1B2Q1) и строки `Пути:`/`Расширение зон
    разрешено:` ANSWER-1.md этой задачи. `raw` — `None`/пустая строка (поле
    не заполнено) даёт пустой список, не ошибку."""
    if not raw:
        return []
    return [p.strip() for p in raw.split(",") if p.strip()]


def elements(line: str, marker: str) -> list[str] | None:
    """Элементы ОДНОЙ строки мандата `marker`: `strip` строки, отсечение
    префикса-маркера, деление по запятым, отбрасывание пустых элементов
    (требование 1).

    `None` — строка мандатом `marker` не является (после `strip` не
    начинается с маркера): маркер, процитированный в середине абзаца, за
    мандат не принимается — то же правило `startswith`, что несли все три
    прежних разбора.

    Пустой список — маркер есть, а непустого элемента за ним нет ни
    одного. Отличать этот случай от `None` нужно требованию 2г: голый
    маркер — ошибка Оператора, а не «строка не о мандате», и прежние
    разборы, дававшие `[]` на оба случая, поймать её не могли.
    """
    stripped = line.strip()
    if not stripped.startswith(marker):
        return None
    return _split_zone_paths(stripped[len(marker):])


def id_elements(line: str) -> list[str] | None:
    """Элемент ОДНОЙ строки маркера `TEST_ID_MANDATE_MARKER` (SPEC
    01M5D02N3B428V8BWC3PAM9QCT, требование 1): весь остаток строки после
    маркера со срезом пробелов по краям, без деления по запятым — список
    из одного элемента. `None` и пустой список — как у `elements`: строка
    не маркер / голый маркер."""
    stripped = line.strip()
    if not stripped.startswith(TEST_ID_MANDATE_MARKER):
        return None
    rest = stripped[len(TEST_ID_MANDATE_MARKER):].strip()
    return [rest] if rest else []


def line_elements(line: str, marker: str) -> list[str] | None:
    """Элементы строки `line` по маркеру `marker` его собственным разбором:
    `id_elements` у маркера по идентификатору, `elements` у прочих.
    Перечни маркеров перебираются этой функцией — иначе новый маркер
    делился бы по запятым."""
    if marker == TEST_ID_MANDATE_MARKER:
        return id_elements(line)
    return elements(line, marker)


def _looks_like_path(text: str) -> bool:
    """Элемент похож на путь репозитория (требование 2а): без абсолютного
    корня и без сегмента `..`. Запись зоны-каталога с `/` на конце
    (`tests/`, как пишутся `config.COMMON_ZONES`) — законная форма."""
    if not _PATH_RE.match(text):
        return False
    return ".." not in text.split("/")


def in_weakening_scope(path: str) -> bool:
    """Путь принадлежит области гейта неослабления тестов — `tests/**/*.py`
    на любой глубине. Формула живёт здесь, а `test_integrity._in_scope`
    её зовёт: проверка при записи обязана отказывать ровно тому, что гейт
    ЗАВЕДОМО не засчитает (REVIEW итерация 1, R1-F2). Элемент «tests/» или
    «tests/fixtures/data.json» под областью не лежит, с находкой гейта
    (сверка точным вхождением) не совпадёт никогда — и без этого правила
    молча не срабатывал бы ровно так же, как элемент-пояснение 26.09."""
    return bool(path) and path.startswith("tests/") and path.endswith(".py")


def _qualified_name_ok(name: str) -> bool:
    """Часть элемента мандата ослабления за `::` — непустая цепочка имён
    питона через тот же разделитель (`<Класс>`, `<Класс>::<метод>`), в той
    же форме, в которой находку называет `guard.qualified_test_methods`."""
    parts = name.split(guard.TEST_NAME_SEP)
    return all(_NAME_PART_RE.match(part) for part in parts)


def _tree_has(element: str, files: list[str]) -> bool:
    """Элемент существует в дереве как файл ИЛИ как каталог. Каталога как
    отдельной записи в дереве git нет вовсе — он существует ровно тем, что
    под ним лежат файлы, поэтому вторая половина проверки ищет префикс.
    `/` на конце снимается до сравнения (требование 2б, «с учётом `/` на
    конце»)."""
    norm = element.rstrip("/")
    if norm in files:
        return True
    prefix = norm + "/"
    return any(f.startswith(prefix) for f in files)


def _tree_files(code_branch: str | None,
                repo: Path | None = None) -> list[str] | None:
    """Пути дерева КОДОВОЙ ветки задачи; `None` — git не ответил (ветки
    ещё нет, сбой команды). Проверка существования на `None` не
    применяется — см. `refusals`.

    `repo` — клон проекта, в котором живёт `code_branch` (ADR-0021 п.1)."""
    if not code_branch:
        return None
    return gitcmd.ls_tree_files(code_branch, ".", repo=repo)


def _task_decision(conn, task_id: str | None):
    """Решение профиля тестов проекта задачи (`project_profile.for_task`) —
    то же, на котором гейт неослабления берёт свою область; `None` — задача
    не передана (так зовут узел юнит-тесты), действует область артели
    (SPEC 01M55VDVVDVWW2MTJ01F88N5FM, требования 1-2)."""
    if conn is None or not task_id:
        return None
    # Ленивый импорт: `project_profile` тянет `repo_context`/`targets`,
    # которые этому узлу разбора без задачи не нужны.
    from .. import project_profile
    return project_profile.for_task(conn, task_id)


def _weakening_scope_refusal(path: str, decision) -> str | None:
    """Причина отказа пути элемента мандата ослабления по области гейта;
    `None` — путь в области.

    Решение профиля — отказ или пропуск — гейт неослабления на нём мандат
    не засчитает ни при каком пути (отказ перехода либо гейт не
    выполняется), поэтому отказ элементу несёт причину решения, а не текст
    об области, ложно указывающий на ошибку пути."""
    if decision is None:
        if in_weakening_scope(path):
            return None
        return ("путь вне области tests/**/*.py — гейт неослабления "
                "тестов другие пути не рассматривает")
    if decision.refusal:
        return (f"гейт неослабления тестов мандат не засчитает — решение "
                f"профиля тестов проекта: отказ: {decision.refusal}")
    if decision.profile is None:
        return (f"гейт неослабления тестов у проекта не выполняется, "
                f"засчитывать мандат нечему — решение профиля тестов "
                f"проекта: пропуск: {decision.skip}")
    if decision.profile.in_weakening_scope(path):
        return None
    # В границе гейта исходов мандат на путь снимает и находки строгого
    # режима и исключений в коде (SPEC 01M5J0JYW3GZSSHHK3TYCYTQ3J,
    # требование 6): годен путь под масками `tests`/`test_support` и путь
    # файла компонента по `paths` (без `paths` — любой путь репозитория).
    profile = _outcome_profile(decision)
    if profile is not None:
        from .. import project_profile
        if any(project_profile.mask_matches(mask, path)
               for mask in (*profile.tests, *profile.test_support)):
            return None
        if not profile.paths or any(re.search(regex, path)
                                    for regex in profile.paths):
            return None
    # Запись из нескольких компонентов: элемент годен и для находки
    # другого компонента записи в границе гейта исходов (SPEC
    # 01M5JGSAANR1NZYQD4FCSVE48Y, требование 2) — по его области.
    for other in _record_outcome_profiles(decision):
        if _path_in_outcome_area(path, other):
            return None
    scope = ", ".join(decision.profile.weakening_scope)
    return (f"путь вне области {scope} — гейт неослабления тестов другие "
            f"пути не рассматривает")


def _element_refusal(element: str, marker: str,
                     files: list[str] | None, decision=None) -> str | None:
    """Причина, по которой элемент мандата не годен; `None` — годен.

    Порядок — порядок подпунктов требования 2: сначала общее правило 2а
    (пробел, непохожесть на путь), затем правило своего маркера — 2б для
    мандата зон, 2в для мандата ослабления.

    `decision` — решение профиля задачи (`_task_decision`), область мандата
    ослабления; `None` — область артели.
    """
    if any(ch.isspace() for ch in element):
        return ("элемент содержит пробел — пояснение пишется отдельным "
                "абзацем, а не внутри элемента")

    if marker == TEST_WEAKENING_MANDATE_MARKER:
        path, sep, name = element.partition(guard.TEST_NAME_SEP)
        if not _looks_like_path(path):
            return "не похож на путь репозитория"
        scope_refusal = _weakening_scope_refusal(path, decision)
        if scope_refusal is not None:
            return scope_refusal
        if sep and not _qualified_name_ok(name):
            return f"нарушена форма «путь{guard.TEST_NAME_SEP}имя»"
        # Существование пути тут не проверяется СОЗНАТЕЛЬНО (требование 2б
        # названо только для мандата зон): штатный предмет этого мандата —
        # как раз удалённый файл тестов, которого в дереве ветки уже нет.
        return None

    if not _looks_like_path(element):
        return "не похож на путь репозитория"
    if files is not None and not _tree_has(element, files):
        return "в дереве кодовой ветки задачи нет ни файла, ни каталога"
    return None


def _path_in_outcome_area(path: str, profile) -> bool:
    """Путь годен мандату ослабления у компонента в границе гейта исходов:
    область ослабления, маски `tests`/`test_support`, файл компонента по
    `paths` (без `paths` — любой путь репозитория)."""
    from .. import project_profile
    if profile.in_weakening_scope(path):
        return True
    if any(project_profile.mask_matches(mask, path)
           for mask in (*profile.tests, *profile.test_support)):
        return True
    return not profile.paths or any(re.search(regex, path)
                                    for regex in profile.paths)


def _record_outcome_profiles(decision) -> tuple:
    """Профили компонентов записи из нескольких компонентов в границе гейта
    исходов (SPEC 01M5JGSAANR1NZYQD4FCSVE48Y, требование 2); у прочих
    записей, без решения и при отказе — пусто."""
    from .. import project_profile, targets
    from .acceptance import in_outcome_bounds
    if decision is None or decision.refusal or decision.profile is None or \
            not project_profile.is_multi(decision.target):
        return ()
    try:
        profiles = project_profile.component_profiles(decision.target)
    except targets.TargetsError:
        return ()
    return tuple(p for p in profiles if in_outcome_bounds(p))


def _outcome_profile(decision):
    """Профиль решения, если он в границе гейта исходов (`in_outcome_bounds`);
    `None` — вне границы, без решения или при отказе/пропуске."""
    # Ленивый импорт: `advance_gates.acceptance` тянет прогон приёмки,
    # который узлу разбора строки не нужен.
    from .acceptance import in_outcome_bounds
    if decision is None or decision.refusal or decision.profile is None:
        return None
    return decision.profile if in_outcome_bounds(decision.profile) else None


def _test_id_refusal(element: str, decision) -> str | None:
    """Причина, по которой идентификатор нового маркера не годен; `None` —
    годен (SPEC 01M5D02N3B428V8BWC3PAM9QCT, требование 2). Граница — та же,
    что у гейта исходов: находку другого профиля этот мандат не снимет
    никогда."""
    from .. import project_profile
    if "`" in element or "|" in element:
        return FILE_MANDATE_REASON
    try:
        component, path, _name, _n = project_profile.parse_test_id(element)
    except ValueError as exc:
        return str(exc)
    if decision is not None and decision.refusal:
        return (f"гейт неослабления по исходам мандат не засчитает — решение "
                f"профиля тестов проекта: отказ: {decision.refusal}")
    if decision is not None and project_profile.is_multi(decision.target):
        return _record_test_id_refusal(component, path, decision)
    profile = _outcome_profile(decision)
    if profile is None:
        return ("мандат по идентификатору действует только у компонента "
                "записи components: с полем report — гейт неослабления по "
                "исходам у профиля задачи не выполняется")
    if component != profile.component:
        return (f"компонента «{component}» нет в записи components: проекта "
                f"(компонент профиля — «{profile.component}»)")
    if not profile.in_weakening_scope(path):
        scope = ", ".join(profile.weakening_scope)
        return (f"путь {path} вне области {scope} компонента "
                f"{profile.component}")
    return None


def _record_test_id_refusal(component: str, path: str, decision) -> str | None:
    """`_test_id_refusal` записи из нескольких компонентов (SPEC
    01M5JGSAANR1NZYQD4FCSVE48Y, требование 2): идентификатор годен для
    любого компонента записи в границе гейта исходов — по его области;
    компонент записи вне границы и компонент не из записи — прежние
    тексты отказа."""
    from .. import project_profile, targets
    from .acceptance import in_outcome_bounds
    try:
        owners = {p.component: p for p in
                  project_profile.component_profiles(decision.target)}
    except targets.TargetsError as exc:
        return (f"гейт неослабления по исходам мандат не засчитает — запись "
                f"проекта не прочитана: {exc}")
    profile = owners.get(component)
    if profile is None:
        return (f"компонента «{component}» нет в записи components: проекта "
                f"(компонент профиля — «{decision.profile.component}»)")
    if not in_outcome_bounds(profile):
        return ("мандат по идентификатору действует только у компонента "
                "записи components: с полем report — гейт неослабления по "
                "исходам у профиля задачи не выполняется")
    if not profile.in_weakening_scope(path):
        scope = ", ".join(profile.weakening_scope)
        return (f"путь {path} вне области {scope} компонента "
                f"{profile.component}")
    return None


def refusals(text: str, code_branch: str | None,
            repo: Path | None = None, *, conn=None,
            task_id: str | None = None) -> list[str]:
    """Причины отказа по ВСЕМ строкам мандатов текста файла ответа
    Оператора (требование 2); пустой список — файл проверку прошёл.

    Перебираются все строки и оба маркера, а не первая строка одного
    маркера, как это делал прежний разбор `answer` («Материалы» SPEC):
    прецедент 26.09 повторился бы в файле, где исправный мандат стоит
    первым, а ошибочный — вторым. Каждая причина названа тройкой «строка,
    элемент, причина», чтобы Оператор правил ту строку, которую написал.

    `code_branch` — кодовая ветка задачи, дерево которой отвечает на
    вопрос существования пути (требование 2б). Git на неё не ответил
    (ветки ещё нет, сбой команды) — проверка существования НЕ
    применяется, остальные правила применяются всегда: проверка при записи
    — удобство Оператора перед рубежом, а сам рубеж (гейт зон) остаётся
    fail-closed и на этом же сбое откажет переходу. Обратное решение
    запрещало бы отвечать на эскалацию при молчащем git.

    `repo` — клон проекта, в котором живёт `code_branch` (ADR-0021 п.1).

    `conn`/`task_id` — БД и задача ответа: строку «Зависимости мержа: …»
    (SPEC 01M44EP0D47F498TEE08MNGBYT, требование 3) проверяют правила
    гейта SPEC по БД (`merge_after.value_refusals`); без них — только
    форма элементов. Они же задают область мандата ослабления — профиль
    проекта задачи (`_task_decision`); без них — область артели.
    """
    # Ленивый импорт: `merge_after` сам импортирует этот модуль ради
    # маркера.
    from .. import merge_after
    files = _tree_files(code_branch, repo)
    # Решение профиля — только при строке мандата ослабления: ответу без
    # неё `targets.yaml` не нужен, и его сбой такому ответу не отказывает.
    decision = None
    if any(elements(line, TEST_WEAKENING_MANDATE_MARKER)
           or id_elements(line) for line in text.splitlines()):
        decision = _task_decision(conn, task_id)
    found: list[str] = []
    for line in text.splitlines():
        for marker in MANDATE_MARKERS:
            parsed = line_elements(line, marker)
            if parsed is None:
                continue
            shown = line.strip()
            if not parsed:
                found.append(f"строка «{shown}»: после маркера нет ни одного "
                             f"непустого элемента")
                break
            if marker == MERGE_AFTER_MANDATE_MARKER:
                found.extend(f"строка «{shown}»: {reason}" for reason in
                             merge_after.value_refusals(conn, task_id, parsed))
                break
            if marker == TEST_ID_MANDATE_MARKER:
                reason = _test_id_refusal(parsed[0], decision)
                if reason is not None:
                    found.append(f"строка «{shown}»: идентификатор "
                                 f"«{parsed[0]}» — {reason}")
                break
            for element in parsed:
                reason = _element_refusal(element, marker, files, decision)
                if reason is not None:
                    found.append(f"строка «{shown}»: элемент «{element}» — "
                                 f"{reason}")
            break
    repeated = merge_after.lines_refusal(text)
    if repeated is not None:
        found.append(repeated)
    return found


# Матрица неослабления (SPEC 01M4NZ5QRB7MNEYCWGXEWVWFP0, ADR-0022 п.4):
# механика проверяет только ФОРМУ матрицы при мандате — раздел, пять
# канонических столбцов, строки данных, названность каждого элемента и
# «ок при условии» у строки «остаётся, не покрыто»; верность названных
# свойств остаётся за Оператором и независимой проверкой.
MATRIX_DOC_REF = "docs/operator-gates.md, раздел «Матрица неослабления»"

# Маркеры, строка которых — мандат, требующий матрицы. «Зависимости мержа:»
# сюда не входит: это не ослабление и не расширение (требование 1).
MATRIX_MANDATE_MARKERS = (_ZONES_MANDATE_MARKER, TEST_WEAKENING_MANDATE_MARKER,
                          TEST_ID_MANDATE_MARKER)

_MATRIX_HEADING_RE = re.compile(r"##\s+Матрица неослабления(?!\w)")

# Канон заголовков — `docs/operator-gates.md`, раздел «Матрица
# неослабления»; заголовок столбца сравнивается по началу.
MATRIX_HEADERS = ("Что меняется", "Какое свойство сейчас держит",
                  "Остаётся ли свойство после изменения", "Чем покрыто после",
                  "Решение")

_SEPARATOR_CELL_RE = re.compile(r":?-+:?\Z")

# Границы токена в ячейке «Что меняется» (требование 2).
_TOKEN_SPLIT_RE = re.compile(r"[\s`,;()«»]+")

# Ссылка на тест в ячейке «Чем покрыто»: `tests/<…>.py`, за ней может стоять
# `:строка` или `::имя`.
_TEST_REF_RE = re.compile(r"(?<![\w/])tests/[\w./-]*\.py(?!\w)")

# Кандидат в ссылку на тест у задачи с профилем проекта: любой путь `*.py`
# (за ним может стоять `:строка` или `::имя`); ссылкой он становится, только
# если лежит в области ослабления профиля (SPEC 01M55VDVVDVWW2MTJ01F88N5FM,
# требование 4).
_PY_PATH_RE = re.compile(r"(?<![\w./-])[\w][\w./-]*\.py(?!\w)")

# Путь файла токеном ячейки у профиля в границе гейта исходов (SPEC
# 01M5FRYVP4NF81VT00FYPHPWJH, требование 8): совпадение целиком, с
# необязательной ссылкой на строку; каталог, маска и `::имя` — не путь.
_FILE_PATH_TOKEN_RE = re.compile(r"(?P<path>[\w][\w./-]*\.\w+)(?::\d+)?")

_EMPHASIS_RE = re.compile(r"(?<!\S)[*_`]+|[*_`]+(?!\S)")

# Содержимое между парой ОДИНАРНЫХ обратных кавычек ячейки (SPEC
# 01M5D02N3B428V8BWC3PAM9QCT, требование 4): идентификатор теста с
# пробелами и « > » отдельным токеном не выделяется, его границы — кавычки.
_BACKTICK_SPAN_RE = re.compile(r"(?<!`)`([^`]+)`(?!`)")

_CONDITIONAL = "ок при условии"
_REPLACEMENTS_SEPARATORS = ":—-,;."


def _normalized(cell: str) -> str:
    """Нормализация ячейки (SPEC, термины): `strip`, снятие выделения по
    краям слов, нижний регистр, «ё» = «е»."""
    return _EMPHASIS_RE.sub("", cell.strip()).strip().lower().replace("ё", "е")


def matrix_section(text: str) -> str | None:
    """Раздел матрицы: от заголовка `## Матрица неослабления` до следующего
    заголовка уровня 1 или 2 либо до конца текста; `None` — раздела нет."""
    lines = text.splitlines()
    for start, line in enumerate(lines):
        if _MATRIX_HEADING_RE.match(line.strip()):
            break
    else:
        return None
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if lines[i].startswith(("# ", "## ")):
            end = i
            break
    return "\n".join(lines[start:end]) + "\n"


def _row_cells(line: str) -> list[str]:
    inner = line.strip()
    if inner.startswith("|"):
        inner = inner[1:]
    if inner.endswith("|"):
        inner = inner[:-1]
    return [cell.strip() for cell in inner.split("|")]


def _matrix_table(section: str) -> tuple[list[str], list[list[str]]] | None:
    """(заголовки, строки данных) первой markdown-таблицы раздела; `None` —
    таблицы со строкой-разделителем нет."""
    lines = section.splitlines()
    for i, line in enumerate(lines):
        if not line.strip().startswith("|"):
            continue
        if i + 1 >= len(lines) or not lines[i + 1].strip().startswith("|"):
            return None
        separator = [c for c in _row_cells(lines[i + 1]) if c]
        if not separator or not all(_SEPARATOR_CELL_RE.match(c)
                                    for c in separator):
            return None
        rows = []
        for row_line in lines[i + 2:]:
            if not row_line.strip().startswith("|"):
                break
            cells = _row_cells(row_line)
            if any(cells):
                rows.append(cells)
        return _row_cells(line), rows
    return None


def _headers_ok(headers: list[str]) -> bool:
    return len(headers) == len(MATRIX_HEADERS) and all(
        _normalized(cell).startswith(_normalized(canon))
        for cell, canon in zip(headers, MATRIX_HEADERS))


def _names(cell: str, element: str) -> bool:
    """`element` стоит в ячейке отдельным токеном (требование 2); `/` на
    конце не учитывается — у элемента зон-каталога и у токена."""
    want = element.rstrip("/")
    return any(token.rstrip("/") == want
               for token in _TOKEN_SPLIT_RE.split(cell) if token)


def _backtick_spans(cell: str) -> list[str]:
    return [m.group(1) for m in _BACKTICK_SPAN_RE.finditer(cell)]


def _names_test_id(cell: str, element: str) -> bool:
    """Идентификатор нового маркера назван в ячейке целиком между парой
    одинарных обратных кавычек; сверка побайтно, без нормализации."""
    return element in _backtick_spans(cell)


def _component_covered(cell: str, profile) -> bool:
    """Покрытие сверх прежнего правила у профиля в границе гейта исходов
    (SPEC 01M5D02N3B428V8BWC3PAM9QCT, требование 4): идентификатор теста
    своего компонента в кавычках с путём в области либо путь любого файла
    области — в кавычках или отдельным токеном."""
    from .. import project_profile
    for span in _backtick_spans(cell):
        try:
            component, path, _name, _n = project_profile.parse_test_id(span)
        except ValueError:
            continue
        if component == profile.component and profile.in_weakening_scope(path):
            return True
    candidates = _backtick_spans(cell) + _TOKEN_SPLIT_RE.split(cell)
    for token in candidates:
        match = _FILE_PATH_TOKEN_RE.fullmatch(token.strip("*_"))
        if match and profile.in_weakening_scope(match.group("path")):
            return True
    return False


def _remains(cell: str) -> bool:
    return not _normalized(cell).startswith(("нет", "не остается", "исчезает"))


def _covered(cell: str, profile=None, outcome_bounds: bool = False) -> bool:
    """Ячейка «Чем покрыто после» несёт ссылку на тест. `profile` — профиль
    тестов проекта задачи: ссылка — путь `*.py` в его области ослабления;
    `None` — прежнее правило `tests/…`. `outcome_bounds` — профиль в
    границе гейта исходов: ссылкой служит и `_component_covered`."""
    value = _normalized(cell)
    if "не покрыто" in value or value.startswith(("нет", "—", "–", "-")):
        return False
    if profile is None:
        return _TEST_REF_RE.search(value) is not None
    # Путь сверяется с масками без нижнего регистра нормализации: маска
    # профиля сравнивается с путём буквально, как у гейта.
    raw = _EMPHASIS_RE.sub("", cell.strip())
    if any(profile.in_weakening_scope(m.group(0))
           for m in _PY_PATH_RE.finditer(raw)):
        return True
    return outcome_bounds and _component_covered(cell.strip(), profile)


def _conditional_with_replacements(cell: str) -> bool:
    value = _normalized(cell)
    if not value.startswith(_CONDITIONAL):
        return False
    rest = value[len(_CONDITIONAL):]
    return any(not ch.isspace() and ch not in _REPLACEMENTS_SEPARATORS
               for ch in rest)


def _cell_context(decision) -> dict:
    """Правило ячейки «Чем покрыто после» по решению профиля задачи:
    `profile`, `outcome_bounds` и `others` — аргументы `_covered`. У артели,
    без задачи и без профиля — `profile=None`, прежнее правило `tests/…`."""
    from .. import repo_context
    profile = None
    if decision is not None and not repo_context.is_artel(decision.target):
        profile = decision.profile
    return {"profile": profile,
            "outcome_bounds": profile is not None
            and _outcome_profile(decision) is not None,
            "others": _record_outcome_profiles(decision)}


def coverage_context(conn, task_id: str | None) -> dict:
    """Аргументы `profile`/`outcome_bounds`/`others` для `coverage_refusals`
    и `coverage_warning` у задачи ответа — то же вычисление, что у
    `matrix_refusals` (SPEC 01M91E2C2JAW3XZK81F2XK1NAY, требование 5):
    ссылку сверяют ровно по тому правилу, по которому форма её признала."""
    return _cell_context(_task_decision(conn, task_id))


def matrix_refusals(text: str, elements: list[str], *, conn=None,
                    task_id: str | None = None,
                    test_ids: list[str] = ()) -> list[str]:
    """Причины отказа по форме матрицы неослабления в тексте `text` при
    мандате на `elements` (SPEC 01M4NZ5QRB7MNEYCWGXEWVWFP0, требования 1-3,
    7); пустой список — форма годна. Одна функция на оба канала — `answer`
    и `zones-extend`: правило не может разойтись между ними.

    `conn`/`task_id` — задача ответа: у задачи с профилем проекта ссылка на
    тест в «Чем покрыто после» — путь в области ослабления профиля (SPEC
    01M55VDVVDVWW2MTJ01F88N5FM, требование 4); у артели, без задачи и без
    профиля (решение — отказ или пропуск) — прежнее правило `tests/…`
    (у артели — буквально прежнее, а не его пересказ масками профиля).

    `test_ids` — идентификаторы мандата `TEST_ID_MANDATE_MARKER` (SPEC
    01M5D02N3B428V8BWC3PAM9QCT, требование 4): «Что меняется» называет
    каждый целиком между одинарными обратными кавычками, побайтно."""
    from .. import project_profile
    decision = _task_decision(conn, task_id)
    if decision is not None and decision.refusal and \
            project_profile.is_multi(decision.target):
        # Компонент задачи не выбран — отказ команды, не откат на правило
        # `tests/…` (SPEC 01M5JGSAANR1NZYQD4FCSVE48Y, требование 2).
        return [f"матрица неослабления не сверена — решение профиля тестов "
                f"проекта: отказ: {decision.refusal}"]
    context = _cell_context(decision)
    profile = context["profile"]
    outcome_bounds = context["outcome_bounds"]
    others = context["others"]
    section = matrix_section(text)
    if section is None:
        return ["нет раздела «## Матрица неослабления»"]
    table = _matrix_table(section)
    if table is None:
        return ["в разделе «## Матрица неослабления» нет таблицы (строка "
                "заголовков и строка-разделитель)"]
    headers, rows = table
    if not _headers_ok(headers):
        return ["таблица матрицы обязана нести ровно пять столбцов: "
                + ", ".join(f"«{h}…»" for h in MATRIX_HEADERS)
                + f" (сейчас: {', '.join(headers)})"]
    if not rows:
        return ["в таблице матрицы нет ни одной строки данных"]
    found = []
    unnamed = [e for e in elements
               if not any(_names(row[0], e) for row in rows)]
    if unnamed:
        found.append("в столбце «Что меняется» не названы элементы мандата: "
                     + ", ".join(unnamed))
    unnamed_ids = [e for e in test_ids
                   if not any(_names_test_id(row[0], e) for row in rows)]
    if unnamed_ids:
        found.append("в столбце «Что меняется» не названы между одинарными "
                     "обратными кавычками идентификаторы мандата: "
                     + ", ".join(f"«{e}»" for e in unnamed_ids))
    for number, row in enumerate(rows, start=1):
        cells = row + [""] * (len(MATRIX_HEADERS) - len(row))
        if (_remains(cells[2])
                and not _covered(cells[3], profile, outcome_bounds)
                and not any(_covered(cells[3], other, True)
                            for other in others)
                and not _conditional_with_replacements(cells[4])):
            found.append(f"строка данных {number}: свойство остаётся и не "
                         f"покрыто, а «Решение» не начинается с «ок при "
                         f"условии» с перечнем замен")
    return found


# Сверка ссылок «Чем покрыто после» с кодовой веткой задачи и с мандатом
# ослабления того же файла (SPEC 01M91E2C2JAW3XZK81F2XK1NAY): форма признаёт
# ссылку по одному её виду, а по чтению прошлых ответов покрытием нередко
# назван несуществующий либо ослабляемый этим же мандатом тест.
COVERAGE_REFUSAL_HEADER = ("матрица неослабления: ссылки «Чем покрыто после» "
                           "не сходятся с кодовой веткой задачи либо с "
                           "мандатом, ANSWER не создан")

# Правило артели `_covered` ищет `_TEST_REF_RE` в тексте нижнего регистра;
# ссылка же берётся в исходном регистре — тем же выражением без учёта
# регистра.
_TEST_REF_ANY_CASE_RE = re.compile(_TEST_REF_RE.pattern, re.IGNORECASE)

# Хвост ссылки `.py`: квалифицированное имя (вариант `parametrize` в
# квадратных скобках отбрасывается) либо номер строки.
_REF_TAIL_RE = re.compile(
    r"(?P<name>(?:::[A-Za-z_][A-Za-z0-9_]*)+)(?:\[[^\]]*\])?|:(?P<line>[0-9]+)")


@dataclass(frozen=True)
class _Ref:
    """Ссылка на тест в ячейке: путь от корня репозитория, имя (`None` — не
    названо), строка (`None` — не названа); `shown` — как написана."""
    shown: str
    path: str
    name: str | None = None
    line: int | None = None

    @property
    def key(self) -> tuple:
        return self.path, self.name, self.line


def _with_tail(text: str, match) -> _Ref:
    """Ссылка из совпадения пути `.py` в `text` и хвоста сразу за ним."""
    path = match.group(0)
    tail = _REF_TAIL_RE.match(text, match.end())
    if tail is None:
        return _Ref(path, path)
    shown = path + tail.group(0)
    if tail.group("name"):
        return _Ref(shown, path, name=tail.group("name")[len(
            guard.TEST_NAME_SEP):])
    return _Ref(shown, path, line=int(tail.group("line")))


def _component_refs(cell: str, profile) -> list[_Ref]:
    """Ссылки, по которым ячейку признаёт `_component_covered`, из того же
    текста (`cell.strip()`, выделение не снято)."""
    from .. import project_profile
    found = []
    for span in _backtick_spans(cell):
        try:
            component, path, name, _n = project_profile.parse_test_id(span)
        except ValueError:
            continue
        if component == profile.component and profile.in_weakening_scope(path):
            found.append(_Ref(span, path, name=name))
    for token in _backtick_spans(cell) + _TOKEN_SPLIT_RE.split(cell):
        token = token.strip("*_")
        match = _FILE_PATH_TOKEN_RE.fullmatch(token)
        if match is None or not profile.in_weakening_scope(match.group("path")):
            continue
        line = token[match.end("path"):].lstrip(":")
        found.append(_Ref(token, match.group("path"),
                          line=int(line) if line else None))
    return found


def _profile_refs(cell: str, profile, outcome_bounds: bool) -> list[_Ref]:
    """Ссылки ячейки по ветке `_covered` с профилем: пути `.py` в области
    (текст со снятым выделением), в границе гейта исходов — и ссылки
    `_component_covered`."""
    raw = _EMPHASIS_RE.sub("", cell.strip())
    found = [_with_tail(raw, m) for m in _PY_PATH_RE.finditer(raw)
             if profile.in_weakening_scope(m.group(0))]
    if outcome_bounds:
        found += _component_refs(cell.strip(), profile)
    return found


def _cell_refs(cell: str, profile, outcome_bounds: bool,
               others: tuple) -> list[_Ref] | None:
    """Ссылки ячейки, признанной покрытием, без повторов; `None` — ячейку
    `_covered` покрытием не признаёт (такая ячейка не сверяется)."""
    own = _covered(cell, profile, outcome_bounds)
    claimed = [other for other in others if _covered(cell, other, True)]
    if not own and not claimed:
        return None
    if profile is None:
        raw = _EMPHASIS_RE.sub("", cell.strip())
        refs = [_with_tail(raw, m) for m in _TEST_REF_ANY_CASE_RE.finditer(raw)]
    else:
        refs = _profile_refs(cell, profile, outcome_bounds)
    for other in others:
        refs += _profile_refs(cell, other, True)
    unique: dict[tuple, _Ref] = {}
    for ref in refs:
        unique.setdefault(ref.key, ref)
    return list(unique.values())


def _coverage_rows(text: str, profile, outcome_bounds: bool,
                   others: tuple) -> list[tuple[int, list[_Ref] | None]]:
    """(номер строки данных с 1, ссылки ячейки «Чем покрыто после» или
    `None`) по таблице матрицы; нет раздела или таблицы — пусто."""
    section = matrix_section(text)
    table = _matrix_table(section) if section is not None else None
    if table is None:
        return []
    column = MATRIX_HEADERS.index("Чем покрыто после")
    return [(number, _cell_refs(row[column] if len(row) > column else "",
                                profile, outcome_bounds, others))
            for number, row in enumerate(table[1], start=1)]


def _weakened_elements(text: str) -> list[tuple[str, str, str | None]]:
    """(элемент как написан, путь, имя или `None` — весь файл) каждого
    элемента ВСЕХ строк мандатов ослабления тестов и по идентификатору."""
    from .. import project_profile
    found = []
    for line in text.splitlines():
        for element in line_elements(line, TEST_WEAKENING_MANDATE_MARKER) or ():
            path, sep, name = element.partition(guard.TEST_NAME_SEP)
            found.append((element, path, name if sep else None))
        for element in id_elements(line) or ():
            try:
                _component, path, name, _n = project_profile.parse_test_id(
                    element)
            except ValueError:
                continue
            found.append((element, path, name))
    return found


def _within(name: str, outer: str) -> bool:
    """`name` — сам `outer` либо тест внутри него; граница — только `::`."""
    return name == outer or name.startswith(outer + guard.TEST_NAME_SEP)


def _functions_at(functions: dict, line: int) -> list[str]:
    return [name for name, node in functions.items()
            if node.lineno <= line <= (node.end_lineno or node.lineno)]


def _existence_reason(ref: _Ref, text: str | None,
                      functions: dict) -> str | None:
    """Причина требования 3 для ссылки на файл `.py` из дерева с текстом
    `text`; `None` — замечания нет либо текст не прочитан."""
    if text is None:
        return None
    if ref.name is not None:
        if not any(_within(name, ref.name) for name in functions):
            return f"в файле нет теста «{ref.name}»"
        return None
    if ref.line is not None:
        total = len(text.splitlines())
        if ref.line == 0 or ref.line > total:
            return f"в файле {total} строк, строки {ref.line} нет"
        if not _functions_at(functions, ref.line):
            return f"строка {ref.line} не внутри теста"
        return None
    if not functions:
        return "в файле нет тестов"
    return None


def _weakened_reason(ref: _Ref, weakened: list, text: str | None,
                     functions: dict) -> str | None:
    """Причина требования 4: ссылка называет тест, который ослабляет
    элемент мандата с тем же путём; `None` — не называет."""
    for shown, path, name in weakened:
        if path != ref.path:
            continue
        inside = (f"входит в ослабляемые этим мандатом (элемент «{shown}»)")
        if name is None:
            return inside
        if ref.name is not None:
            if _within(ref.name, name) or _within(name, ref.name):
                return inside
            continue
        if ref.line is None:
            return (f"в файле есть ослабляемый тест «{shown}» — назовите "
                    f"покрывающий тест по имени")
        if not ref.path.endswith(".py") or text is None:
            return "строку нельзя отнести к тесту — назовите тест по имени"
        if any(_within(found, name)
               for found in _functions_at(functions, ref.line)):
            return inside
    return None


def coverage_refusals(text: str, files: list[str] | None,
                      read: Callable[[str], str | None], *, profile=None,
                      outcome_bounds: bool = False,
                      others: tuple = ()) -> list[str]:
    """Причины, по которым ссылки «Чем покрыто после» матрицы файла ответа
    `text` не сходятся с кодовой веткой задачи либо с мандатом ослабления
    этого же файла (SPEC 01M91E2C2JAW3XZK81F2XK1NAY, требования 2-4); пустой
    список — замечаний нет.

    `files` — пути дерева головы кодовой ветки, `None` — дерево не
    прочитано (существование не сверяется); `read(path)` — текст файла
    головы ветки, `None` — не прочитан (имя, строка и «нет тестов» по этой
    ссылке не сверяются). Сверка с мандатом действует в обоих случаях.
    `profile`/`outcome_bounds`/`others` — правило `_covered`
    (`coverage_context`); `profile=None` — правило артели."""
    weakened = _weakened_elements(text)
    found = []
    for number, refs in _coverage_rows(text, profile, outcome_bounds, others):
        if refs is None:
            continue
        prefix = f"строка данных {number}"
        if not refs:
            found.append(f"{prefix}: ссылку на тест не удалось выделить — "
                         f"назовите путь явно")
            continue
        for ref in refs:
            is_py = ref.path.endswith(".py")
            present = files is not None and ref.path in files
            source = read(ref.path) if is_py and present else None
            functions = guard.qualified_test_methods(source) \
                if source is not None else {}
            reasons = []
            if files is not None and not present:
                reasons.append("файла нет в кодовой ветке задачи")
            elif is_py and present:
                reasons.append(_existence_reason(ref, source, functions))
            reasons.append(_weakened_reason(ref, weakened, source, functions))
            found.extend(f"{prefix}: «{ref.shown}» — {reason}"
                         for reason in reasons if reason is not None)
    return found


def coverage_warning(text: str, branch: str | None, files: list[str] | None,
                     read: Callable[[str], str | None], *, profile=None,
                     outcome_bounds: bool = False,
                     others: tuple = ()) -> str | None:
    """Строка предупреждения: сверка существования хотя бы одной ссылки
    признанных ячеек не применена — ветки нет, дерево не прочитано либо не
    прочитан текст файла `.py` ссылки (SPEC 01M91E2C2JAW3XZK81F2XK1NAY,
    требование 3); `None` — сверены все ссылки или ссылок нет."""
    refs = [ref for _number, row_refs in _coverage_rows(
                text, profile, outcome_bounds, others)
            for ref in row_refs or ()]
    if not refs:
        return None
    lead = "предупреждение: сверка существования тестов матрицы не выполнена"
    if not branch:
        return f"{lead} — кодовой ветки нет"
    unread = files is None or any(
        ref.path.endswith(".py") and ref.path in files
        and read(ref.path) is None for ref in refs)
    if unread:
        return f"{lead} — кодовая ветка «{branch}» не прочитана"
    return None


# Утверждённые заменяемые тесты (SPEC 01M5GXZK2WTZ89AXQ7QY2RJD9R, требование
# 2; ADR-0026 «Решение» п. 7): `approve` гейта SPEC пишет запись с этим
# действием, деталь — строки пунктов раздела «Заменяемые тесты» в форме
# `guard.ReplacedTest.line`, по одной на пункт; пустая деталь — отзыв.
# Утверждённая замена — мандат: читается по журналу, не по SPEC.md, чтобы
# правка раздела после `approve` его не меняла.
REPLACED_TESTS_ACTION = "утверждены заменяемые тесты"


def approved_replacements(conn, task_id: str) -> dict:
    """{идентификатор теста: номер критерия} по последней записи
    `REPLACED_TESTS_ACTION` задачи; записи нет или последняя — отзыв —
    пусто. Строки детали разбираются тем же `guard.
    parse_replaced_test_line`, что строки раздела."""
    from .. import store
    rows = [r for r in store.task_steps(conn, task_id)
            if r["action"] == REPLACED_TESTS_ACTION]
    if not rows:
        return {}
    found = {}
    for line in (rows[-1]["detail"] or "").splitlines():
        item, _reason = guard.parse_replaced_test_line(line)
        if item is not None:
            found[item.test_id] = item.criterion
    return found
