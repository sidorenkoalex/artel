"""Строка итога отправки записи `note`/`doc-commit` — публичная
`notes.sent_line(request, section_key, sha)`.

Чистая функция: без песочницы, git и базы пульта. Входы (раздел, путь
документа, коммит) порождаются при каждом запуске модулем `random`; зерно
печатается и входит в текст провала.

Группа: долгоживущий
Красен до реализации: публичной `notes.sent_line` ещё нет (строку строит закрытый `_sent_line`) — обращение к атрибуту модуля падает AttributeError.
"""
import random

import pytest

from orchestrator import config, notes

pytestmark = pytest.mark.size("small")

MAIN = config.MAIN_BRANCH
ROUNDS = 20
HEX = "0123456789abcdef"
ALPHABET = "абвгдежзиклмнопрстуфхцчшщэюяabcdefghijklmnopqrstuvwxyz0123456789"


def _rng() -> tuple[random.Random, int]:
    seed = random.SystemRandom().randrange(1 << 32)
    print(f"зерно: {seed}")
    return random.Random(seed), seed


def _sha(rng: random.Random) -> str:
    return "".join(rng.choice(HEX) for _ in range(40))


def _word(rng: random.Random) -> str:
    return "".join(rng.choice(ALPHABET) for _ in range(rng.randrange(3, 12)))


@pytest.mark.parametrize("section", ["копилка", "бэклог", "очередь"])
def test_ac1_note_line_names_section_and_commit(section):
    """Заметка раздела и коммит X — строка «заметка (<раздел>) отправлена в
    origin/<главная ветка>: X».

    Сценарий: запрос вставки в раздел `section` со случайным текстом и
    случайный 40-значный коммит — двадцать раз. Строка равна шаблону
    критерия буквально: раздел в скобках и коммит целиком.

    Ловит мутацию: строка заметки не называет раздел (константа «копилка»
    или пропуск скобок) либо коммит (обрезан, пустой, чужой аргумент) —
    строка расходится с шаблоном хотя бы на одном входе.
    """
    rng, seed = _rng()
    for _ in range(ROUNDS):
        sha = _sha(rng)
        request = {"kind": "insert", "section": section,
                   "text": f"{_word(rng)} | {_word(rng)}"}
        got = notes.sent_line(request, section, sha)
        assert got == f"заметка ({section}) отправлена в origin/{MAIN}: {sha}", \
            f"зерно: {seed}; {request}; {got!r}"


def test_ac1_doc_commit_line_names_path_and_commit():
    """Запись вида doc-commit и коммит X — строка «<путь> закоммичен в
    origin/<главная ветка>: X».

    Сценарий: запрос `doc-commit` случайного пути `docs/<имя>.md` либо пути
    конфигурации из `notes.DOC_COMMIT_CONFIG_PATHS` и случайный коммит —
    двадцать раз. Строка называет путь записи, не раздел.

    Ловит мутацию: у doc-commit строится строка заметки («заметка (…)
    отправлена…») либо путь берётся из аргумента раздела, а не из записи —
    строка расходится с шаблоном.
    """
    rng, seed = _rng()
    for _ in range(ROUNDS):
        sha = _sha(rng)
        rel = rng.choice([f"docs/{_word(rng)}.md",
                          rng.choice(notes.DOC_COMMIT_CONFIG_PATHS)])
        request = {"kind": notes.DOC_COMMIT_KIND, "path": rel,
                   "content": _word(rng), "message": _word(rng)}
        got = notes.sent_line(request, rng.choice([rel, _word(rng)]), sha)
        assert got == f"{rel} закоммичен в origin/{MAIN}: {sha}", \
            f"зерно: {seed}; {request}; {got!r}"


def test_ac1_apply_line_names_backlog_and_commit():
    """Запись `--apply` и коммит X — строка «docs/backlog.md заменён
    заготовкой в origin/<главная ветка>: X».

    Сценарий: запрос `--apply` со случайной заготовкой и основанием и
    случайный коммит — двадцать раз.

    Ловит мутацию: у `--apply` строится строка заметки либо строка без
    коммита — расходится с шаблоном критерия.
    """
    rng, seed = _rng()
    for _ in range(ROUNDS):
        sha = _sha(rng)
        request = {"kind": notes.APPLY_KIND, "content": _word(rng),
                   "message": _word(rng)}
        got = notes.sent_line(request, _word(rng), sha)
        assert got == (f"docs/backlog.md заменён заготовкой в "
                       f"origin/{MAIN}: {sha}"), \
            f"зерно: {seed}; {request}; {got!r}"
