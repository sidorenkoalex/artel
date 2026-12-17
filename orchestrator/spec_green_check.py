"""Сверка независимого ожидания зелёных AC со штатным разбором SPEC."""

import re

from scripts import guard

from .advance_gates import tests_writing


_EXPECTED_PREFIX = "Ожидаемые зелёные AC"
_EXPECTED_LINE = re.compile(
    re.escape(_EXPECTED_PREFIX) + r": (нет|[1-9][0-9]*(?:, *[1-9][0-9]*)*)")
_RANGE_TAIL = re.compile(r"[-–—]AC-\d+")


def _expectation(spec_text: str) -> tuple[set[int] | None, str | None]:
    lines = [line for line in guard.section_body(spec_text, "Контекст").splitlines()
             if line.startswith(_EXPECTED_PREFIX)]
    if not lines:
        return None, None
    match = _EXPECTED_LINE.fullmatch(lines[0]) if len(lines) == 1 else None
    if match:
        if match.group(1) == "нет":
            return set(), None
        try:
            numbers = [int(n) for n in match.group(1).split(",")]
            criteria = {int(n) for n in guard.AC_ITEM.findall(
                guard.section_body(spec_text, "Критерии приёмки"))}
        except ValueError:
            # Предел преобразования int не должен прерывать диагностику D2.
            pass
        else:
            if len(numbers) == len(set(numbers)) and set(numbers) <= criteria:
                return set(numbers), None
    return None, (
        "Неверное ожидание зелёных AC: " + " / ".join(lines) + ". "
        "Исправьте единственную строку «Ожидаемые зелёные AC: нет» либо "
        "укажите после двоеточия и пробела номера критериев через запятую, "
        "без повторов, ведущих нулей и пояснений.")


def _range_line(spec_text: str) -> str | None:
    body = guard.section_body(spec_text, tests_writing.GREEN_SECTION)
    for line in body.splitlines():
        # Те же позиции, что у green_list: пояснение завершает список.
        match = tests_writing._GREEN_LINE_HEAD.match(line)
        while match:
            if _RANGE_TAIL.match(line, match.end()):
                return line
            match = tests_writing._GREEN_LINE_NEXT.match(line, match.end())
    return None


def _numbers_text(numbers: set[int]) -> str:
    return ", ".join(str(n) for n in sorted(numbers)) or "нет"


def check(spec_text: str) -> dict:
    """Возвращает expected/actual и первый отказ D2, не проверяя исходы тестов.

    expected=None означает отсутствие либо ошибку добровольной декларации.
    Приоритетный green_range может скрыть ошибку ожидания; actual всегда
    вычисляет green_list.
    """
    actual = tests_writing.green_list(spec_text)
    expected, syntax_refusal = _expectation(spec_text)
    range_line = _range_line(spec_text)
    reason_code = refusal = None
    if range_line is not None:
        reason_code = "green_range"
        refusal = (
            f"Неоднозначный диапазон зелёных AC: {range_line}. "
            "Укажите явный список номеров через запятую либо перенесите "
            "упоминание диапазона в пояснение.")
    elif syntax_refusal is not None:
        reason_code, refusal = "green_syntax", syntax_refusal
    elif expected is not None and expected != actual:
        reason_code = "green_mismatch"
        refusal = (
            f"Ожидаемые зелёные AC: {_numbers_text(expected)}; "
            f"прочитанные зелёные AC: {_numbers_text(actual)}. "
            "Согласуйте зелёный раздел с независимо проверенным ожиданием "
            "по каждому AC.")
    return dict(expected=expected, actual=actual,
                reason_code=reason_code, refusal=refusal)
