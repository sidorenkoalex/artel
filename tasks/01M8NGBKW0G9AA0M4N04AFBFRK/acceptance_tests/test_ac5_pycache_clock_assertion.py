"""AC-5: вариант с будущим временем краснеет на утверждении «значение больше часов», когда часы его догнали.

Группа: разовый
Красен до реализации: на базе в методе нет утверждения, сравнивающего `content` с `time.time()`; при часах не меньше `10 ** 11 + config.PYCACHE_TEMPLATE_RETRY_SEC` возраст отметки базы не меньше срока, решение `build`, и вариант зелёный вместо красного на этом утверждении.

Подмена часов — в памяти дочернего pytest (модуль `_probe.py`, режим
`clock_at`): на время вызова варианта с числовым `content` `time.time()`
не меньше заданного значения и идёт дальше; файлы `orchestrator/` не
меняются.
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _child import (PYCACHE_FILE, PYCACHE_METHOD, code_root,  # noqa: E402
                    outcomes, run_pytest)

from orchestrator import config  # noqa: E402

pytestmark = pytest.mark.size("large")

NODE = f"{PYCACHE_FILE}::{PYCACHE_METHOD}"
# Части прочих утверждений метода: провал на них — не провал требования 2.
OTHER_ASSERTIONS = ("code == 0", "phrase_lines(", "TEMPLATE_MANIFEST",
                    "mark.exists")


def failing_statement(text: str) -> str:
    """Исходный текст упавшего утверждения из длинного отчёта pytest: от
    строки с `>` до первой строки `E`."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines)
                  if re.match(r">\s", line)), None)
    assert start is not None, text
    chunk = []
    for line in lines[start:]:
        if re.match(r"E\s", line):
            break
        chunk.append(line)
    return "\n".join(chunk)


def test_ac5_clock_past_value_fails_on_requirement_2_assertion(tmp_path):
    """Часы не меньше `10 ** 11 + срок повтора` в вызове варианта с будущим временем: вариант красный на сравнении `content` с `time.time()`; без подмены — зелёный.

    Ловит мутацию: утверждение требования 2 сравнивает с часами
    отдельную константу (или не добавлено вовсе) — при подмене часов
    вариант зелёный (решение `build`) либо краснеет не на сравнении
    `content` с `time.time()`; утверждение стоит не в теле метода, а в
    параметризации — при подмене часов вариант зелёный.
    """
    code, output, record = run_pytest(code_root(), [NODE], [], tmp_path)
    got = outcomes(record)
    assert got.get("число", ("нет",))[0] == "passed", (got, output)

    clock = 10 ** 11 + config.PYCACHE_TEMPLATE_RETRY_SEC
    code, output, record = run_pytest(code_root(), [NODE],
                                      [f"clock_at={clock}"], tmp_path)
    got = outcomes(record)
    assert "число" in got, (got, output)
    outcome, text = got["число"]
    assert outcome == "failed", (got, output)
    statement = failing_statement(text)
    assert "content" in statement and "time.time()" in statement, statement
    for other in OTHER_ASSERTIONS:
        assert other not in statement, statement
