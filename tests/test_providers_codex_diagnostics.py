"""Закрытый словарь диагностики Codex и его нейтральная доставка потребителю.

Группа: долгоживущий
Красен до реализации: нет error_diagnostic, а парсер подавляет error и turn.failed.
Матрицы сообщений и объектов перенесены из таблиц AC-1 и AC-2 без сокращений.
"""
import io
import json

import pytest

from orchestrator import agent_log, providers
from orchestrator.failure_classification import classify_attempt_failure
from orchestrator.providers import codex


@pytest.mark.parametrize("kind", ["error", "turn.failed"])
@pytest.mark.parametrize("message,category", [
    ("You've hit your usage limit", 'квота исчерпана'),  # D001, D002
    ('USAGE LIMIT REACHED', 'квота исчерпана'),  # D003, D004
    ('429', 'частота ограничена'),  # D005, D006
    ('TOO MANY REQUESTS', 'частота ограничена'),  # D007, D008
    ('HTTP 429: Too Many Requests', 'частота ограничена'),  # D009, D010
    ('401', 'вход отклонён'),  # D011, D012
    ('Unauthorized', 'вход отклонён'),  # D013, D014
    ('Connection reset by peer', 'соединение прервано'),  # D015, D016
    ('CONNECTION LOST', 'соединение прервано'),  # D017, D018
    ('Stream disconnected', 'соединение прервано'),  # D019, D020
    ('CONNECTION CLOSED', 'соединение прервано'),  # D021, D022
    ('Something happened', 'причина неизвестна'),  # D023, D024
    ('limit', 'причина неизвестна'),  # D025, D026
    ('14290 job401a', 'причина неизвестна'),  # D027, D028
    ('429; usage limit reached', 'квота исчерпана'),  # D029, D030
    ('USAGE LIMIT REACHED; 429', 'квота исчерпана'),  # D031, D032
    ('Unauthorized; 429', 'частота ограничена'),  # D033, D034
    ('429; Unauthorized', 'частота ограничена'),  # D035, D036
    ('Connection reset; 401', 'вход отклонён'),  # D037, D038
    ('401; Connection reset', 'вход отклонён'),  # D039, D040
    ('Connection closed; 401; 429; usage limit reached', 'квота исчерпана'),  # D041, D042
    ('usage limit reached; 429; 401; Connection closed', 'квота исчерпана'),  # D043, D044
    ('a429', 'причина неизвестна'),  # D045, D046
    ('429a', 'причина неизвестна'),  # D047, D048
    ('A429', 'причина неизвестна'),  # D049, D050
    ('429A', 'причина неизвестна'),  # D051, D052
    ('0429', 'причина неизвестна'),  # D053, D054
    ('4290', 'причина неизвестна'),  # D055, D056
    ('_429', 'причина неизвестна'),  # D057, D058
    ('429_', 'причина неизвестна'),  # D059, D060
    ('ж429', 'частота ограничена'),  # D061, D062
    ('429ж', 'частота ограничена'),  # D063, D064
    ('١429', 'частота ограничена'),  # D065, D066
    ('429١', 'частота ограничена'),  # D067, D068
    (':429', 'частота ограничена'),  # D069, D070
    ('429:', 'частота ограничена'),  # D071, D072
    ('a401', 'причина неизвестна'),  # D073, D074
    ('401a', 'причина неизвестна'),  # D075, D076
    ('A401', 'причина неизвестна'),  # D077, D078
    ('401A', 'причина неизвестна'),  # D079, D080
    ('0401', 'причина неизвестна'),  # D081, D082
    ('4010', 'причина неизвестна'),  # D083, D084
    ('_401', 'причина неизвестна'),  # D085, D086
    ('401_', 'причина неизвестна'),  # D087, D088
    ('ж401', 'вход отклонён'),  # D089, D090
    ('401ж', 'вход отклонён'),  # D091, D092
    ('١401', 'вход отклонён'),  # D093, D094
    ('401١', 'вход отклонён'),  # D095, D096
    (':401', 'вход отклонён'),  # D097, D098
    ('401:', 'вход отклонён'),  # D099, D100
    ('Too Many Requests', 'частота ограничена'),  # N001, N002
    ('UNAUTHORIZED', 'вход отклонён'),  # N003, N004
    ('connection reset', 'соединение прервано'),  # N005, N006
    ('connection lost', 'соединение прервано'),  # N007, N008
    ('stream disconnected', 'соединение прервано'),  # N009, N010
    ('connection closed', 'соединение прервано'),  # N011, N012
    ('unrecognized failure', 'причина неизвестна'),  # N013, N014
    ('usage limit reached; 429', 'квота исчерпана'),  # N015, N016
    ('401; 429', 'частота ограничена'),  # N017, N018
    ('429; 401', 'частота ограничена'),  # N019, N020
    ('connection lost; unauthorized', 'вход отклонён'),  # N021, N022
    ('unauthorized; connection lost', 'вход отклонён'),  # N023, N024
    ('connection lost; 401; 429; usage limit reached', 'квота исчерпана'),  # N025, N026
    ('usage limit reached; 429; 401; connection lost', 'квота исчерпана'),  # N027, N028
    ('(429)', 'частота ограничена'),  # N029, N030
    (':401;', 'вход отклонён'),  # N031, N032
    ('x429', 'причина неизвестна'),  # N033, N034
    ('429x', 'причина неизвестна'),  # N035, N036
    ('X429', 'причина неизвестна'),  # N037, N038
    ('429X', 'причина неизвестна'),  # N039, N040
    ('1429', 'причина неизвестна'),  # N041, N042
    ('x401', 'причина неизвестна'),  # N043, N044
    ('401x', 'причина неизвестна'),  # N045, N046
    ('X401', 'причина неизвестна'),  # N047, N048
    ('401X', 'причина неизвестна'),  # N049, N050
    ('1401', 'причина неизвестна'),  # N051, N052
    ('я429я', 'частота ограничена'),  # N053, N054
    ('я401я', 'вход отклонён'),  # N055, N056
    ('x429; 401', 'вход отклонён'),  # N057, N058
    ('401x; 429', 'частота ограничена'),  # N059, N060
    ("preyou've hit your usage limitpost", 'квота исчерпана'),  # N061, N062
    ('preUSAGE LIMIT REACHEDpost', 'квота исчерпана'),  # N063, N064
    ('preTOO MANY REQUESTSpost', 'частота ограничена'),  # N065, N066
    ('preUNAUTHORIZEDpost', 'вход отклонён'),  # N067, N068
    ('preconnection lostpost', 'соединение прервано'),  # N069, N070
    ('x429; 429; 401', 'частота ограничена'),  # N071, N072
    ('429; x429; 401', 'частота ограничена'),  # N073, N074
    ('x401; 401', 'вход отклонён'),  # N075, N076
    ('401; x401', 'вход отклонён'),  # N077, N078
    ('K429', 'частота ограничена'),  # N083, N084
    ('429K', 'частота ограничена'),  # N085, N086
    ('K401', 'вход отклонён'),  # N087, N088
    ('401K', 'вход отклонён'),  # N089, N090
])
def test_ac1_closed_categories_and_original_ascii_boundaries(kind, message, category):
    """Оба конверта получают одну категорию по полной матрице признаков.

    Ловит мутацию: первый конфликтующий признак побеждает приоритет;
    Unicode-граница или lower() перед поиском чисел отвергает K429;
    ограничение фразы границами слова теряет preconnection lostpost;
    поиск только первого числа теряет допустимое вхождение после x429.
    """
    assert hasattr(codex, "error_diagnostic"), "функции error_diagnostic ещё нет"
    event = {"type": kind}
    if kind == "error":
        event["message"] = message
    else:
        event["error"] = {"message": message}
    assert codex.error_diagnostic(event) == f"Codex [{kind}]: {category}\n"


@pytest.mark.parametrize("event,expected", [
    ({'type': 'error'}, 'Codex [error]: причина неизвестна\n'),  # D101
    ({'type': 'error', 'message': None}, 'Codex [error]: причина неизвестна\n'),  # D102
    ({'type': 'error', 'message': ''}, 'Codex [error]: причина неизвестна\n'),  # D103
    ({'type': 'error', 'message': ' \t\n'}, 'Codex [error]: причина неизвестна\n'),  # D104
    ({'type': 'error', 'message': 429}, 'Codex [error]: причина неизвестна\n'),  # D105
    ({'type': 'error', 'message': True}, 'Codex [error]: причина неизвестна\n'),  # D106
    ({'type': 'error', 'message': ['429']}, 'Codex [error]: причина неизвестна\n'),  # D107
    ({'type': 'error', 'message': {'message': '429'}}, 'Codex [error]: причина неизвестна\n'),  # D108
    ({'type': 'turn.failed'}, 'Codex [turn.failed]: причина неизвестна\n'),  # D109
    ({'type': 'turn.failed', 'error': None}, 'Codex [turn.failed]: причина неизвестна\n'),  # D110
    ({'type': 'turn.failed', 'error': '429'}, 'Codex [turn.failed]: причина неизвестна\n'),  # D111
    ({'type': 'turn.failed', 'error': 429}, 'Codex [turn.failed]: причина неизвестна\n'),  # D112
    ({'type': 'turn.failed', 'error': False}, 'Codex [turn.failed]: причина неизвестна\n'),  # D113
    ({'type': 'turn.failed', 'error': [{'message': '429'}]}, 'Codex [turn.failed]: причина неизвестна\n'),  # D114
    ({'type': 'turn.failed', 'error': {}}, 'Codex [turn.failed]: причина неизвестна\n'),  # D115
    ({'type': 'turn.failed', 'error': {'message': None}}, 'Codex [turn.failed]: причина неизвестна\n'),  # D116
    ({'type': 'turn.failed', 'error': {'message': ''}}, 'Codex [turn.failed]: причина неизвестна\n'),  # D117
    ({'type': 'turn.failed', 'error': {'message': ' \t\n'}}, 'Codex [turn.failed]: причина неизвестна\n'),  # D118
    ({'type': 'turn.failed', 'error': {'message': 429}}, 'Codex [turn.failed]: причина неизвестна\n'),  # D119
    ({'type': 'turn.failed', 'error': {'message': True}}, 'Codex [turn.failed]: причина неизвестна\n'),  # D120
    ({'type': 'turn.failed', 'error': {'message': ['429']}}, 'Codex [turn.failed]: причина неизвестна\n'),  # D121
    ({'type': 'turn.failed', 'error': {'message': {'message': '429'}}}, 'Codex [turn.failed]: причина неизвестна\n'),  # D122
    ({'type': 'error', 'error': {'message': '429'}}, 'Codex [error]: причина неизвестна\n'),  # D123
    ({'type': 'turn.failed', 'message': '429'}, 'Codex [turn.failed]: причина неизвестна\n'),  # D124
    ({'type': 'error', 'message': '401', 'error': {'message': '429'}}, 'Codex [error]: вход отклонён\n'),  # D125
    ({'type': 'turn.failed', 'message': '429', 'error': {'message': '401'}}, 'Codex [turn.failed]: вход отклонён\n'),  # D126
    ({'type': 'error', 'message': '', 'error': {'message': '429'}}, 'Codex [error]: причина неизвестна\n'),  # D127
    ({'type': 'turn.failed', 'message': '429', 'error': {'message': ''}}, 'Codex [turn.failed]: причина неизвестна\n'),  # D128
    ({'type': 'item.completed', 'item': {'type': 'error', 'message': '429'}}, ''),  # D129
    ({'type': 'unknown', 'message': '429'}, ''),  # D130
    ({'type': 'turn.completed', 'message': '429'}, ''),  # D131
    ({'message': '429'}, ''),  # D132
    ({'type': None, 'message': '429'}, ''),  # D133
    ({'type': ['error'], 'message': '429'}, ''),  # D134
    ({'type': {'type': 'error'}, 'message': '429'}, ''),  # D135
    ({'type': 'error', 'message': '429', 'error': {'message': '401'}}, 'Codex [error]: частота ограничена\n'),  # N079
    ({'type': 'turn.failed', 'message': '401', 'error': {'message': '429'}}, 'Codex [turn.failed]: частота ограничена\n'),  # N080
    ({'type': 'error', 'message': '429', 'error': {'message': ''}}, 'Codex [error]: частота ограничена\n'),  # N081
    ({'type': 'turn.failed', 'message': '', 'error': {'message': '429'}}, 'Codex [turn.failed]: частота ограничена\n'),  # N082
])
def test_ac2_only_the_designated_string_field_is_read(event, expected):
    """Непригодные поля и противоречащий сосед не становятся источником текста.

    Ловит мутацию: выбор непустого соседнего message вместо поля своего
    конверта превращает неизвестную причину в частоту; str(429) ошибочно
    классифицирует число; парсер теряет неизвестную категорию ошибки.
    """
    assert hasattr(codex, "error_diagnostic"), "функции error_diagnostic ещё нет"
    actual = codex.error_diagnostic(event)
    assert actual == expected
    assert codex.CodexProvider().parse_output_line(json.dumps(event)).log_text == actual


def marked_event(kind, signal, address):
    """Синтетические опасные данные: только текст, без исполнения и сети."""
    payload = (
        f"{signal} secret_MARKER_X rm marker_file request_MARKER_Y "
        f"{address}\n\r\t\x1b[31m\x00"
    )
    event = {"type": kind, "extra": payload,
             "command": payload, "request_id": payload}
    if kind == "error":
        event["message"] = payload
        event["error"] = {"message": payload}
    else:
        event["error"] = {"message": payload, "extra": payload}
        event["message"] = payload
    return event


@pytest.mark.parametrize("address", ["https://localhost/private", "https://127.0.0.1/private"])
@pytest.mark.parametrize("kind", ["error", "turn.failed"])
@pytest.mark.parametrize("signal,category", [
    ("usage limit reached", "квота исчерпана"),
    ("429", "частота ограничена"),
    ("401", "вход отклонён"),
    ("connection lost", "соединение прервано"),
    ("unrecognized failure", "причина неизвестна"),
])
def test_ac3_arbitrary_payload_never_reaches_diagnostics(address, kind, signal, category):
    """Все пять классов скрывают маркеры и управляющие символы обоих конвертов.

    Ловит мутацию: добавление исходного сообщения либо extra к безопасной
    категории раскрывает маркеры, URL и дополнительные переводы строк.
    """
    assert hasattr(codex, "error_diagnostic"), "функции error_diagnostic ещё нет"
    event = marked_event(kind, signal, address)
    expected = f"Codex [{kind}]: {category}\n"
    actual = codex.error_diagnostic(event)
    assert actual == expected
    assert codex.CodexProvider().parse_output_line(json.dumps(event)).log_text == actual


@pytest.mark.parametrize("address", ["https://localhost/private", "https://127.0.0.1/private"])
def test_ac4_stream_preserves_exact_order_in_console_file_and_sink(address, tmp_path, capsys):
    """Чередующийся поток обеих форм проходит штатную запись без утечек.

    Ловит мутацию: пропуск, перестановка или дублирование диагностики
    меняет точный вывод; запись сырого JSON раскрывает исходные маркеры.
    """
    assert hasattr(codex, "error_diagnostic"), "функции error_diagnostic ещё нет"
    # Чередование исключает незаметную сортировку по типу или категории.
    events = [
        marked_event("error", "429", address),
        marked_event("turn.failed", "401", address),
        marked_event("error", "usage limit reached", address),
        marked_event("turn.failed", "connection lost", address),
        marked_event("error", "unrecognized failure", address),
        marked_event("turn.failed", "429", address),
        marked_event("error", "401", address),
        marked_event("turn.failed", "usage limit reached", address),
        marked_event("error", "connection lost", address),
        marked_event("turn.failed", "unrecognized failure", address),
    ]
    expected = (
        "Codex [error]: частота ограничена\n"
        "Codex [turn.failed]: вход отклонён\n"
        "Codex [error]: квота исчерпана\n"
        "Codex [turn.failed]: соединение прервано\n"
        "Codex [error]: причина неизвестна\n"
        "Codex [turn.failed]: частота ограничена\n"
        "Codex [error]: вход отклонён\n"
        "Codex [turn.failed]: квота исчерпана\n"
        "Codex [error]: соединение прервано\n"
        "Codex [turn.failed]: причина неизвестна\n"
    )
    provider = codex.CodexProvider()
    raw = [json.dumps(event) + "\n" for event in events]
    parsed = [provider.parse_output_line(line) for line in raw]
    assert [item.log_text for item in parsed] == [
        codex.error_diagnostic(event) for event in events
    ]
    received = []
    path = tmp_path / "diagnostics.log"
    agent_log.stream_to_log(io.StringIO("".join(raw)), path,
                            sink=received.append, provider=provider)
    assert received == parsed
    assert "".join(item.log_text for item in received) == expected
    captured = capsys.readouterr()
    assert captured.out == expected
    assert captured.err == ""
    assert path.read_bytes() == expected.encode("utf-8")


@pytest.mark.parametrize("kind", ["error", "turn.failed"])
@pytest.mark.parametrize("signal,category", [
    ("usage limit reached", "квота исчерпана"),
    ("429", "частота ограничена"),
    ("401", "вход отклонён"),
    ("connection lost", "соединение прервано"),
    ("unrecognized failure", "причина неизвестна"),
])
def test_ac5_diagnostic_is_semantically_neutral_through_output_pump(
    kind, signal, category, tmp_path,
):
    """Ложные usage и инструмент не меняют потребителя и успешное завершение.

    Ловит мутацию: чтение usage ошибки добавляет 7/3, её item вызывает
    уведомление или трение, ошибочный run_result создаёт преждевременный
    итог; сброс накопленного трения теряет контрольную неудачную команду.
    Подмена категории словами usage limit reached активирует классификацию.
    """
    provider = codex.CodexProvider()
    event = {"type": kind, "usage": {"input_tokens": 7, "output_tokens": 3},
             "is_error": True,
             "item": {"id": "fake-command", "type": "command_execution",
                      "command": "pytest -q && vitest run", "status": "failed",
                      "aggregated_output": (
                          "=== 1 failed in 0.1s ===\n"
                          " Test Files  1 failed (1)\n"
                          "      Tests  1 failed (1)\n"
                          "   Duration  100ms\n")}}
    if kind == "error":
        event["message"] = signal
    else:
        event["error"] = {"message": signal}
    diagnostic = provider.parse_output_line(json.dumps(event))
    assert diagnostic.log_text == f"Codex [{kind}]: {category}\n"
    assert diagnostic.text is None
    assert diagnostic.tool_calls == ()
    assert diagnostic.tool_results == ()
    assert diagnostic.tokens_by_type is None
    assert diagnostic.run_result is None
    for name in ("codex", "claude"):
        assert classify_attempt_failure(diagnostic.log_text, providers.get(name)) is None

    # Прямой catch_event: поток ОС не запускается, файлы не нужны насосу.
    notifications, control_notifications = [], []
    pump = agent_log.OutputPump(io.StringIO(""), tmp_path / "with.log", provider,
                               notifications.append, notifications.append)
    control = agent_log.OutputPump(io.StringIO(""), tmp_path / "without.log", provider,
                                  control_notifications.append, control_notifications.append)
    pump.catch_event(diagnostic)
    assert pump.cost is None
    assert pump.partial_tokens == {}
    assert pump.saw_usage_event is False
    assert pump.friction == control.friction == 0.0
    assert notifications == control_notifications == []
    completion = provider.parse_output_line(json.dumps({
        "type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2},
    }))
    assert completion.run_result.is_error is False
    pump.catch_event(completion)
    control.catch_event(completion)
    expected_tokens = {"input": 10, "output": 2, "cache_write": 0, "cache_read": 0}
    assert pump.cost == control.cost == {
        "usd": None, "tokens": 12, "tokens_by_type": expected_tokens,
    }
    assert pump.partial_tokens == control.partial_tokens == expected_tokens
    assert pump.saw_usage_event == control.saw_usage_event is True
    assert notifications == control_notifications == []
    assert pump.friction == control.friction == 0.0

    # Реальная неудачная команда даёт ненулевую контрольную метрику.
    for phase in ("item.started", "item.completed"):
        tool = provider.parse_output_line(json.dumps({
            "type": phase, "item": {"id": "control-command", "type": "command_execution",
                                    "command": "pytest -q", "status": "failed",
                                    "aggregated_output": "=== 1 failed in 0.1s ==="},
        }))
        pump.catch_event(tool)
        control.catch_event(tool)
    assert pump.friction == control.friction == 1.0
    pump.catch_event(diagnostic)
    assert pump.friction == control.friction == 1.0
    assert notifications == control_notifications
    assert control_notifications  # контроль способен обнаружить уведомление.
    pump.catch_event(completion)
    control.catch_event(completion)
    assert pump.cost == control.cost
    assert pump.partial_tokens == control.partial_tokens
    assert pump.saw_usage_event == control.saw_usage_event
    assert pump.friction == control.friction == 1.0
    assert notifications == control_notifications
