"""Исполнимые факты поставки и отдельные ручные критерии.

Группа: разовый
Красен до реализации: нет PLAN с таблицами, адаптациями и проверенным приложением.
"""
import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, DIFF_BASE, branch_diff, apply_check
from _delivery import (CASES, CONSUMERS, INVARIANTS, appendix, assert_cases_preserved,
                       dump, overlaid, plan, source)


# AC-16: manual — содержательная сверка шести потребителей и реального подключения правила требует оценки итоговой реализации; заполненность таблицы и границы диффа этого не доказывают.
# AC-17: manual — оценка сохранения смысла и чувствительности десяти прежних сценариев и подлинности свидетельств адресного прогона не выводится из равенства AST и заполненности PLAN.
# AC-18: manual — фактическое исполнение CI и его дерево возникают после публикации и verifying, недоступны детерминированной локальной проверке до кода; на приёмке сверяются задание, SHA, публикация, PLAN и дайджесты.


def test_ac11_consumer_scope():
    """Таблица покрывает шесть мест, изменены только два обработчика FSM.

    Ловит мутацию: пропущен адрес подготовки тестов или изменён третий
    обработчик FSM, хотя допустимые два исправлены правильно.
    """
    text = plan()
    rows = [line for line in text.splitlines() if line.strip().startswith("|")]
    for address in CONSUMERS:
        matches = [row for row in rows if address in row]
        assert matches, "нет строки потребителя " + address
        cells = [cell.strip().strip("`") for cell in matches[0].strip().strip("|").split("|")]
        assert len(cells) >= 2 and all(cell and cell not in ("—", "-", "TODO") for cell in cells)
        assert all(value in matches[0] for value in ("False", "None")), address
    diff = branch_diff()
    changed = set(re.findall(r"^diff --git a/(.+) b/", diff, re.M))
    for path in {address.split(":")[0] for address in CONSUMERS} - {"orchestrator/fsm.py"}:
        assert path not in changed, "неизменяемый потребитель " + path
    before = ast.parse(source("orchestrator/fsm.py", DIFF_BASE))
    after = ast.parse((Path(CODE_ROOT) / "orchestrator/fsm.py").read_text())
    allowed = {"_approve_acceptance", "_acceptance_full_suite_ok"}
    assert [dump(n) for n in before.body if getattr(n, "name", None) not in allowed] == [
        dump(n) for n in after.body if getattr(n, "name", None) not in allowed]


def test_ac12_fixture_changes():
    """Десять прежних сценариев сохраняют имена, вызовы и ожидания.

    Ловит мутацию: удалён subTest, изменён ожидаемый список вызовов или
    потеряна одна строка доказательства адресного запуска в PLAN.
    """
    text = plan()
    for ident in CASES:
        assert ident in text, "не описан случай " + ident
    assert len(set(re.findall(r"(?<![0-9a-f])[0-9a-f]{7,40}(?![0-9a-f])", text))) >= 2, "нет версий до/после"
    assert "pytest" in text and re.search(r"passed|пройден|успеш", text, re.I)
    old_invariants, new_invariants = overlaid(text)
    for path in sorted({ident.split("::")[0] for ident in CASES}):
        before = old_invariants if path == INVARIANTS else source(path, DIFF_BASE)
        after = new_invariants if path == INVARIANTS else (Path(CODE_ROOT) / path).read_text()
        assert_cases_preserved(before, after, path)
        assert before != after, "адаптации ещё нет: " + path
        assert re.search(r"(?:pytest|python3).*" + re.escape(path), text), "нет команды прямого запуска " + path


def test_ac13_appendix():
    """Единственное приложение обратимо и сохраняет инвариантные случаи.

    Ловит мутацию: патч повреждён при прежнем SHA256, меняет сторожа либо
    инварианты напрямую изменены кодовой веткой.
    """
    text = plan()
    patch = appendix(text)
    assert not re.search(r"^diff --git a/tests/test_invariants\.py ", branch_diff(), re.M)
    forward = apply_check(patch)
    assert not forward or not apply_check(patch, reverse=True), forward
    before, after = overlaid(text)
    assert_cases_preserved(before, after, INVARIANTS)
    for evidence in ("--check", "--reverse", "SHA", "дерев"):
        assert evidence.lower() in text.lower(), "нет свидетельства " + evidence
    assert re.search(r"восстанов|исходн.*байт|байт.*совпа", text, re.I)
