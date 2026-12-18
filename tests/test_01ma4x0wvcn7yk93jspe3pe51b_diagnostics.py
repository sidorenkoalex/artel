"""Безопасная диагностика Codex и её штатные потребители.

Группа: долгоживущий
Красен до реализации: error_diagnostic отсутствует, а разбор error и turn.failed возвращает пустой log_text.
"""

import io
import json
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

import pytest

from orchestrator import agent_log, failure_classification
from orchestrator.providers import codex


@pytest.mark.parametrize("kind", ["error", "turn.failed"])
@pytest.mark.parametrize("message,category", [
    ("You've hit your usage limit", "квота исчерпана"),
    ("USAGE LIMIT REACHED", "квота исчерпана"),
    ("429", "частота ограничена"),
    ("TOO MANY REQUESTS", "частота ограничена"),
    ("HTTP 429: Too Many Requests", "частота ограничена"),
    ("401", "вход отклонён"),
    ("Unauthorized", "вход отклонён"),
    ("Connection reset by peer", "соединение прервано"),
    ("CONNECTION LOST", "соединение прервано"),
    ("Stream disconnected", "соединение прервано"),
    ("CONNECTION CLOSED", "соединение прервано"),
    ("Something happened", "причина неизвестна"),
    ("limit", "причина неизвестна"),
    ("14290 job401a", "причина неизвестна"),
    ("429; usage limit reached", "квота исчерпана"),
    ("USAGE LIMIT REACHED; 429", "квота исчерпана"),
    ("Unauthorized; 429", "частота ограничена"),
    ("429; Unauthorized", "частота ограничена"),
    ("Connection reset; 401", "вход отклонён"),
    ("401; Connection reset", "вход отклонён"),
    ("Connection closed; 401; 429; usage limit reached", "квота исчерпана"),
    ("usage limit reached; 429; 401; Connection closed", "квота исчерпана"),
    ("a429", "причина неизвестна"), ("429a", "причина неизвестна"),
    ("A429", "причина неизвестна"), ("429A", "причина неизвестна"),
    ("0429", "причина неизвестна"), ("4290", "причина неизвестна"),
    ("_429", "причина неизвестна"), ("429_", "причина неизвестна"),
    ("ж429", "частота ограничена"), ("429ж", "частота ограничена"),
    ("١429", "частота ограничена"), ("429١", "частота ограничена"),
    (":429", "частота ограничена"), ("429:", "частота ограничена"),
    ("a401", "причина неизвестна"), ("401a", "причина неизвестна"),
    ("A401", "причина неизвестна"), ("401A", "причина неизвестна"),
    ("0401", "причина неизвестна"), ("4010", "причина неизвестна"),
    ("_401", "причина неизвестна"), ("401_", "причина неизвестна"),
    ("ж401", "вход отклонён"), ("401ж", "вход отклонён"),
    ("١401", "вход отклонён"), ("401١", "вход отклонён"),
    (":401", "вход отклонён"), ("401:", "вход отклонён"),
])
def test_ac1_diagnostic_categories_priority_and_ascii_boundaries(kind, message, category):
    """Обе формы события проходят каждый признак, конкуренцию и границу числа.

    Ловит мутацию: 429 принимают за квоту, выбирают первый фрагмент,
    теряют признак или используют Unicode-границу вместо ASCII-запрета.
    """
    assert hasattr(codex, "error_diagnostic"), "функции error_diagnostic ещё нет"
    event = {"type": kind}
    if kind == "error":
        event["message"] = message
    else:
        event["error"] = {"message": message}
    assert codex.error_diagnostic(event) == f"Codex [{kind}]: {category}\n"


@pytest.mark.parametrize("event,expected", [
    ({"type": "error"}, "Codex [error]: причина неизвестна\n"),
    ({"type": "error", "message": None}, "Codex [error]: причина неизвестна\n"),
    ({"type": "error", "message": ""}, "Codex [error]: причина неизвестна\n"),
    ({"type": "error", "message": " \t\n"}, "Codex [error]: причина неизвестна\n"),
    ({"type": "error", "message": 429}, "Codex [error]: причина неизвестна\n"),
    ({"type": "error", "message": True}, "Codex [error]: причина неизвестна\n"),
    ({"type": "error", "message": ["429"]}, "Codex [error]: причина неизвестна\n"),
    ({"type": "error", "message": {"message": "429"}}, "Codex [error]: причина неизвестна\n"),
    ({"type": "turn.failed"}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": None}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": "429"}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": 429}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": False}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": [{"message": "429"}]}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": {}}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": {"message": None}}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": {"message": ""}}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": {"message": " \t\n"}}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": {"message": 429}}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": {"message": True}}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": {"message": ["429"]}}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "turn.failed", "error": {"message": {"message": "429"}}}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "error", "error": {"message": "429"}}, "Codex [error]: причина неизвестна\n"),
    ({"type": "turn.failed", "message": "429"}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "error", "message": "401", "error": {"message": "429"}}, "Codex [error]: вход отклонён\n"),
    ({"type": "turn.failed", "message": "429", "error": {"message": "401"}}, "Codex [turn.failed]: вход отклонён\n"),
    ({"type": "error", "message": "", "error": {"message": "429"}}, "Codex [error]: причина неизвестна\n"),
    ({"type": "turn.failed", "message": "429", "error": {"message": ""}}, "Codex [turn.failed]: причина неизвестна\n"),
    ({"type": "item.completed", "item": {"type": "error", "message": "429"}}, ""),
    ({"type": "unknown", "message": "429"}, ""),
    ({"type": "turn.completed", "message": "429"}, ""),
    ({"message": "429"}, ""),
    ({"type": None, "message": "429"}, ""),
    ({"type": ["error"], "message": "429"}, ""),
    ({"type": {"type": "error"}, "message": "429"}, ""),
])
def test_ac2_unexpected_fields_and_message_address(event, expected):
    """Пустые и чужие поля не подменяют надлежащее сообщение события.

    Ловит мутацию: сериализация всего JSON или fallback на чужое поле
    превращают неизвестную причину либо вход отклонён в частоту.
    """
    assert hasattr(codex, "error_diagnostic"), "функции error_diagnostic ещё нет"
    assert codex.error_diagnostic(event) == expected


@pytest.mark.parametrize("kind", ["error", "turn.failed"])
@pytest.mark.parametrize("signal,category", [
    ("", "причина неизвестна"),
    ("usage limit reached", "квота исчерпана"),
    ("429", "частота ограничена"),
    ("401", "вход отклонён"),
    ("connection lost", "соединение прервано"),
])
@pytest.mark.parametrize("url", ["https://localhost/private", "https://127.0.0.1/private"])
def test_ac2_secrets_never_enter_diagnostic(kind, signal, category, url):
    """Сообщение и дополнительные поля несут все виды опасного содержимого.

    Ловит мутацию: к безопасной категории приписывают исходное сообщение,
    секрет, команду, URL, идентификатор или управляющий символ.
    """
    assert hasattr(codex, "error_diagnostic"), "функции error_diagnostic ещё нет"
    # Маркеры и управляющие символы заданы в AC-2; они не являются признаками.
    poison = f"secret_MARKER_X\nrm marker_file\r{url}\x00request_MARKER_Y\x1b[31m"
    message = signal + "\n" + poison
    event = {"type": kind, "extra": poison, "metadata": {"secret": poison}}
    if kind == "error":
        event["message"] = message
        event["error"] = {"message": poison}
    else:
        event["error"] = {"message": message, "extra": poison}
        event["message"] = poison
    assert codex.error_diagnostic(event) == f"Codex [{kind}]: {category}\n"


@pytest.mark.parametrize("url", ["https://localhost/private", "https://127.0.0.1/private"])
def test_ac3_real_parser_stream_reaches_console_and_file(url):
    """Две строки JSON проходят настоящий разбор, консоль и временный лог.

    Ловит мутацию: подключают лишь error, теряют запись в файл,
    переставляют строки либо вместо диагностики выводят исходный JSON.
    """
    assert hasattr(codex, "error_diagnostic"), "функции error_diagnostic ещё нет"
    provider = codex.CodexProvider()
    # Фиксированная пара из AC-3 различает частоту и исчерпанную квоту.
    poison = f"\nsecret_MARKER_X rm marker_file {url} request_MARKER_Y\x00\x1b"
    events = [
        {"type": "error", "message": "429" + poison, "extra": poison},
        {"type": "turn.failed", "error": {"message": "You've hit your usage limit" + poison}, "extra": poison},
    ]
    expected = "Codex [error]: частота ограничена\nCodex [turn.failed]: квота исчерпана\n"
    lines = [json.dumps(event) + "\n" for event in events]
    for event, line in zip(events, lines):
        assert provider.parse_output_line(line).log_text == codex.error_diagnostic(event)
    output = io.StringIO()
    with tempfile.TemporaryDirectory() as directory:
        log_path = Path(directory) / "role.log"
        with redirect_stdout(output):
            agent_log.stream_to_log(iter(lines), log_path, provider=provider)
        assert output.getvalue() == expected
        assert log_path.read_text(encoding="utf-8") == expected


@pytest.mark.parametrize("kind", ["error", "turn.failed"])
@pytest.mark.parametrize("message,category", [
    ("Something happened", "причина неизвестна"),
    ("usage limit reached", "квота исчерпана"),
    ("429", "частота ограничена"),
    ("401", "вход отклонён"),
    ("connection reset", "соединение прервано"),
])
def test_ac4_diagnostic_has_no_semantic_or_accounting_effect(kind, message, category):
    """Диагностика с ложным usage предшествует успешному завершению 10/2.

    Ловит мутацию: диагностика создаёт итог ошибки, лишний учёт 7/3,
    инструмент, сообщение агента, уведомление тестов или класс провала.
    """
    provider = codex.CodexProvider()
    # Отличный от 10/2 расход выявляет сложение ложного usage с итоговым.
    event = {
        "type": kind, "usage": {"input_tokens": 7, "output_tokens": 3},
        "is_error": True,
        "item": {"type": "command_execution", "id": "fake-tool",
                 "command": "pytest", "status": "failed",
                 "aggregated_output": "1 passed in 0.01s\n Test Files  1 passed (1)\n      Tests  1 passed (1)\n"},
    }
    if kind == "error":
        event["message"] = message
    else:
        event["error"] = {"message": message}
    diagnostic = provider.parse_output_line(json.dumps(event))
    assert diagnostic.log_text == f"Codex [{kind}]: {category}\n"
    assert diagnostic.text is None
    assert diagnostic.tool_calls == ()
    assert diagnostic.tool_results == ()
    assert diagnostic.tokens_by_type is None
    assert diagnostic.run_result is None
    assert failure_classification.classify_attempt_failure(diagnostic.log_text, provider) is None
    assert failure_classification.classify_attempt_failure(diagnostic.log_text) is None
    completed = provider.parse_output_line(json.dumps({
        "type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2},
    }))
    assert completed.run_result is not None
    assert completed.run_result.is_error is False
    pytest_notices, vitest_notices = [], []
    with tempfile.TemporaryDirectory() as directory:
        baseline = agent_log.OutputPump(iter(()), Path(directory) / "baseline.log", provider=provider)
        actual = agent_log.OutputPump(
            iter(()), Path(directory) / "diagnostic.log", provider=provider,
            on_pytest_summary=pytest_notices.append, on_vitest_summary=vitest_notices.append,
        )
        actual.catch_event(diagnostic)
        assert actual.cost is None
        assert actual.partial_tokens == {}
        assert actual.saw_usage_event is False
        baseline.catch_event(completed)
        actual.catch_event(completed)
        assert actual.cost == baseline.cost
        assert actual.partial_tokens == baseline.partial_tokens
        assert actual.saw_usage_event == baseline.saw_usage_event
        assert actual.friction == baseline.friction
    assert pytest_notices == []
    assert vitest_notices == []
