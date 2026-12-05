"""Разовая сверка мест требования 7 SPEC: подсказки и справка предлагают
`--accept-audit-fail`, `--no-answer` и `zone-release` только вместе с
основанием.

Группа: разовый

Красен до реализации: на базе отказ гейта SPEC в `orchestrator/fsm.py` собирает `artel.py approve {task_id} {spec_audit.ACCEPT_FAIL_FLAG}` без `"<основание>"` — сверка первого места падает утверждением.

Код ветки задачи читается из корня рабочей копии (`CODE_ROOT` помощника
пульта), строки Python — разбором `ast`: соседние литералы и f-строки
склеены парсером, подстановка `{выражение}` видна текстом выражения, так
ключ, собранный из константы (`{spec_audit.ACCEPT_FAIL_FLAG}`), узнаётся
по имени константы. Перечень вхождений с вердиктом печатается и входит в
текст провала.

Критерии, которые держат существующие тесты `tests/`, правленые
разработчиком по требованию 9:
"""
# AC-5: ci — держит существующий тест tests/test_zone_lock.py::ZoneLockTest::test_cmd_zone_release_journals_conscious_risk, правленый разработчиком по требованию 9 (автор тестов его не трогает); критерий исполнен зелёным CI ветки
# AC-6: ci — держит существующий тест tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::NoAnswerFlagReturnsTest::test_ac4_no_answer_flag_returns_with_journaled_detail_and_developer_step, правленый разработчиком по требованию 9; критерий исполнен зелёным CI ветки
# AC-7: ci — держат существующие тесты tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_needs_flag_in_both_forms и ::test_ac20_fail_verdict_short_form_needs_flag, правленые разработчиком по требованию 9; критерий исполнен зелёным CI ветки
import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _pult  # noqa: E402

CODE_ROOT = Path(_pult.CODE_ROOT)

REASON = '"<основание>"'
ZONE_REASON = ' --reason "<основание>"'
FLAG_CONSTS = ("NO_ANSWER_FLAG", "ACCEPT_FAIL_FLAG", "ACCEPT_AUDIT_FAIL_FLAG")

# `artel.py approve <id> [sha] <ключ>` — ключ к вводу в подсказке кода;
# ключ литералом либо подстановкой константы.
APPROVE_OFFER = re.compile(
    r"artel\.py approve (?:\{[^}]*\}|<id>)(?: (?:\{[^}]*\}|<sha>|\[sha\]))? "
    r"(?P<flag>--no-answer|--accept-audit-fail|\{[^}]*(?:"
    + "|".join(FLAG_CONSTS) + r")[^}]*\})")
ZONE_OFFER = re.compile(r"zone-release (?:\{[^}]*\}|<id>)")
FLAG_TEXT = re.compile(r"--no-answer|--accept-audit-fail")


def _render(node) -> str:
    """Строка Python текстом: подстановка f-строки — `{выражение}`."""
    if isinstance(node, ast.Constant):
        return node.value
    parts = []
    for value in node.values:
        if isinstance(value, ast.Constant):
            parts.append(value.value)
        else:
            parts.append("{" + ast.unparse(value.value) + "}")
    return "".join(parts)


def _code_strings(rel: str) -> list[str]:
    """Строки модуля, кроме докстрингов (они не подсказки к вводу)."""
    tree = ast.parse((CODE_ROOT / rel).read_text(encoding="utf-8"))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef,
                             ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(
                    first.value, (ast.Constant, ast.JoinedStr)):
                docstrings.add(id(first.value))
    nested = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            nested.update(id(v) for v in node.values)
    return [_render(node) for node in ast.walk(tree)
            if id(node) not in docstrings and id(node) not in nested
            and (isinstance(node, ast.JoinedStr)
                 or (isinstance(node, ast.Constant)
                     and isinstance(node.value, str)))]


def _help_text() -> str:
    """Справка `artel.py` — модульный докстринг (его печатает `main`)."""
    tree = ast.parse((CODE_ROOT / "orchestrator/artel.py").read_text(
        encoding="utf-8"))
    return ast.get_docstring(tree, clean=False)


def _code_offers(rel: str) -> list[tuple[str, str, bool]]:
    """(место, кусок текста, вердикт) — ключи и `zone-release`, предложенные
    к вводу в строках модуля."""
    found = []
    for text in _code_strings(rel):
        for m in APPROVE_OFFER.finditer(text):
            tail = text[m.end():]
            found.append((rel, text[m.start():m.end() + 20],
                          tail.startswith(" " + REASON)))
        for m in ZONE_OFFER.finditer(text):
            tail = text[m.end():]
            found.append((rel, text[m.start():m.end() + 30],
                          tail.startswith(ZONE_REASON)))
    return found


def _text_offers(rel: str, text: str) -> list[tuple[str, str, bool]]:
    """Каждое упоминание ключа и `zone-release` в справке либо документе."""
    found = []
    for m in FLAG_TEXT.finditer(text):
        found.append((rel, text[m.start():m.end() + 20],
                      text[m.end():].startswith(" " + REASON)))
    for m in re.finditer(r"zone-release ", text):
        offer = ZONE_OFFER.match(text, m.start())
        ok = offer is not None and text[offer.end():].startswith(ZONE_REASON)
        found.append((rel, text[m.start():m.start() + 50], ok))
    return found


def _chunk_around(text: str, pos: int) -> str:
    """Абзац или пункт списка Markdown, где стоит позиция `pos`."""
    lines = text.split("\n")
    offset, index = 0, 0
    for index, line in enumerate(lines):
        if offset + len(line) >= pos:
            break
        offset += len(line) + 1
    start = index
    while start > 0 and lines[start].strip() and \
            not lines[start].lstrip().startswith("- "):
        start -= 1
    end = index + 1
    while end < len(lines) and lines[end].strip() and \
            not lines[end].lstrip().startswith("- "):
        end += 1
    return "\n".join(lines[start:end])


def test_ac9_every_offer_of_the_keys_carries_reason():
    """Каждое место требования 7 предлагает ключ с основанием.

    Сценарий: в строках `orchestrator/fsm.py`, `orchestrator/auto.py`,
    `orchestrator/config.py`, `orchestrator/doctor/hung_test_watchdog.py`
    ищутся предложения `artel.py approve <id> [sha] <ключ>` и
    `zone-release <id>`, в справке `artel.py` и `docs/operator-session.md`
    — каждое упоминание ключей и `zone-release `. Каждое обязано нести
    основание в виде требования 7; места требования 7 обязаны найтись
    (подсказка не пропала); в `hung_test_watchdog.py` — без префикса
    `artel.py`; абзацы документа называют журнал.

    Ловит мутацию: пропущена подсказка в `fsm.py` (отказ гейта SPEC при
    `fail` или отказ approve без ANSWER), в `auto.py` (потолок ожидания
    зоны или остановка на `spec_gate`), в `config.py`
    (`ESCALATED_ROLE_STEP_HINT`, `AUTO_STOP_ZONE_WAIT`), в
    `doctor/hung_test_watchdog.py`, в справке `artel.py` или в
    `docs/operator-session.md` — у вхождения нет основания, вердикт «нет».
    """
    offers = []
    for rel in ("orchestrator/fsm.py", "orchestrator/auto.py",
                "orchestrator/config.py",
                "orchestrator/doctor/hung_test_watchdog.py"):
        offers += _code_offers(rel)
    offers += _text_offers("orchestrator/artel.py (справка)", _help_text())
    doc_rel = "docs/operator-session.md"
    doc = (CODE_ROOT / doc_rel).read_text(encoding="utf-8")
    offers += _text_offers(doc_rel, doc)

    report = "\n".join(f"{'да ' if ok else 'НЕТ'} {rel}: {piece!r}"
                       for rel, piece, ok in offers)
    print(report)
    assert all(ok for _, _, ok in offers), report

    def count(rel: str, needle: str) -> int:
        return sum(1 for r, piece, _ in offers
                   if r == rel and needle in piece)

    # Места требования 7 на месте: не «пропали», а несут основание.
    assert count("orchestrator/fsm.py", "approve") >= 2, report
    assert count("orchestrator/auto.py", "approve") >= 1, report
    assert count("orchestrator/auto.py", "zone-release") >= 1, report
    assert count("orchestrator/config.py", "approve") >= 1, report
    assert count("orchestrator/config.py", "zone-release") >= 1, report
    assert count("orchestrator/doctor/hung_test_watchdog.py",
                 "zone-release") >= 1, report
    assert count("orchestrator/artel.py (справка)", "--no-answer") >= 1, report
    assert count("orchestrator/artel.py (справка)",
                 "--accept-audit-fail") >= 1, report
    assert count("orchestrator/artel.py (справка)", "zone-release") >= 1, report
    assert count(doc_rel, "--no-answer") >= 1, report
    assert count(doc_rel, "zone-release") >= 1, report

    watchdog = [t for t in _code_strings(
        "orchestrator/doctor/hung_test_watchdog.py") if "zone-release" in t]
    assert not any("artel.py zone-release" in t for t in watchdog), watchdog

    for needle in ('--no-answer "<основание>"', "zone-release <id> --reason"):
        pos = doc.find(needle)
        assert pos >= 0, needle
        chunk = _chunk_around(doc, pos)
        assert "журнал" in chunk, chunk
