"""Разовая сверка сохранённых границ задачи.

Группа: разовый
Зелёный с рождения: AC-5 перечислен в зелёном разделе SPEC; исходный разбор и отсутствие изменений соседей уже удовлетворяют регрессии.

Свидетельства разработчика о сохранении канареечного файла (AC-3),
run_agent_once (AC-4) и итоговое описание регрессии (AC-5) остаются
предметом проверки документов ревьювером, как прямо предусмотрено AC.
"""

import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import branch_diff, changed_paths

from orchestrator import agent_log
from orchestrator.providers import codex
from orchestrator.providers.base import EMPTY_EVENT


def test_ac5_preserved_boundaries_and_unchanged_neighbors():
    """Синтетическая регрессия и дифф удерживают прежние границы задачи.

    Ловит мутацию: вложенный error или неизвестный тип начинают выводиться,
    stderr теряется, успешный итог меняет учёт, пустой поток печатает причину;
    дифф обнаруживает правку соседнего провайдера или существующей проверки.
    """
    provider = codex.CodexProvider()
    for event in [
        {"type": "item.completed", "item": {"type": "error", "message": "429"}},
        {"type": "future.event", "message": "429"},
    ]:
        assert provider.parse_output_line(json.dumps(event)) == EMPTY_EVENT
    plain = provider.parse_output_line("plain stderr\n")
    assert plain.log_text == "plain stderr\n"
    assert plain.text is None
    assert plain.tool_calls == ()
    assert plain.tool_results == ()
    assert plain.tokens_by_type is None
    assert plain.run_result is None
    completed = provider.parse_output_line(json.dumps({
        "type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2},
    }))
    assert completed.log_text == ""
    assert completed.run_result is not None
    assert completed.run_result.is_error is False
    assert completed.run_result.usd is None
    assert completed.tokens_by_type["input"] == 10
    assert completed.tokens_by_type["output"] == 2
    assert completed.run_result.tokens_by_type == completed.tokens_by_type
    output = io.StringIO()
    with tempfile.TemporaryDirectory() as directory:
        log_path = Path(directory) / "empty.log"
        with redirect_stdout(output):
            agent_log.stream_to_log(iter(()), log_path, provider=provider)
        assert output.getvalue() == ""
        assert log_path.read_bytes() == b""

    # Это факты данного диффа, а не общий тест зон или полного состава файлов.
    neighbors = {
        "orchestrator/runner.py", "orchestrator/failure_classification.py",
        "orchestrator/agent_log.py", "orchestrator/spend.py",
    }
    changed = set(changed_paths())
    assert not changed.intersection(neighbors)
    assert not [path for path in changed
                if path.startswith("orchestrator/providers/")
                and path != "orchestrator/providers/codex.py"]
    for section in branch_diff().split("diff --git ")[1:]:
        header = section.splitlines()[0]
        if " b/tests/" in header:
            assert not [line for line in section.splitlines()
                        if line.startswith("-") and not line.startswith("---")], header
