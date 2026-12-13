"""Диагностика результата 127 без обращения к установленному CLI.

Группа: долгоживущий
Красен до реализации: ветка 127 возвращает общий безусловный рецепт без диагностики исполнения.

Новые формулировки проверяются по смысловым признакам и порядку действий,
а не полным равенством строки; команды прежнего рецепта названы в AC явно.
"""
import re
import subprocess
from unittest import mock

import pytest

from orchestrator import doctor, providers
from orchestrator.doctor import preflight


@pytest.fixture
def auth_process():
    """Подменяет команду, окружение и процесс; настоящих программ нет."""
    provider = providers.get("codex")
    with mock.patch.object(provider, "login_status_command",
                           return_value=["/stub/codex", "login", "status"]), \
            mock.patch.object(provider, "environment", return_value={
                "HOME": "/stub/role-home", "CODEX_HOME": "/stub/role-home/.codex",
            }), mock.patch.object(subprocess, "run") as run:
        yield run


def assert_launch_advice(detail, role, missing_node):
    """Проверяет смысл и порядок инструкции, не фиксируя новое предложение."""
    text = " ".join(detail.lower().split())
    assert role in text and "127" in text, detail
    assert re.search(r"(?:сбо\w*|ошиб\w*|проблем\w*|не удалось|невозмож\w*|не запуст)"
                     r".{0,100}(?:запуск|испол|выполн)|"
                     r"(?:запуск|испол|выполн).{0,100}"
                     r"(?:сбо|ошиб|проблем|не уд|невозмож)|не запуст", text), detail
    security = text.find("security default-keychain")
    login = text.find("`codex login`")
    assert 0 < security < login, detail
    advice = text[:security]
    assert re.search(r"провер\w*.{0,100}(?:исполняем|бинар|cli)", advice), detail
    assert "интерпретатор" in advice and "обёртк" in advice.replace("оберт", "обёрт"), detail
    assert re.search(r"окружени\w* рол", advice), detail
    assert re.search(r"натив\w*.{0,40}codex", advice) and "пульт" in advice, detail
    assert re.search(r"при необходимости|если.{0,60}(?:нуж|необходим)|при нужде", advice), detail
    conditions = list(re.finditer(r"если|при условии|только когда", advice))
    conditional_recipe = [advice[m.start():] for m in conditions]
    assert any(
        re.search(r"после.{0,80}(?:исправ|устран|восстанов)", clause)
        and re.search(r"(?:вход|авторизац).{0,100}(?:не подтверж|не выполн)|"
                      r"(?:не подтверж|не выполн).{0,60}(?:вход|авторизац)", clause)
        for clause in conditional_recipe
    ), detail
    # Условие стоит ДО обоих действий, HOME относится и к связке, и к входу.
    assert "home" in text[security:login] and "рол" in text[security:login], detail
    assert "home/codex_home" in text[login:] and "тем же" in text[login:], detail
    assert not re.search(r"(?:пользователь|вы|дом роли|роль " + role + r")"
                         r"\s+(?:выш\w*|не вош\w*)", text), detail
    if missing_node:
        assert "node.js" in text, detail
        assert re.search(r"(?:node\.js.{0,80}(?:не найден|отсутств|недоступ|не установлен)|"
                         r"(?:не найден|отсутств|недоступ|не установлен).{0,80}node\.js)", text), detail
    else:
        # Упоминание Node.js в предположении допустимо, категоричный диагноз — нет.
        for clause in re.split(r"[;\n]|(?<!node)\.\s+", detail.lower()):
            if re.search(r"\bnode(?:\.js)?\b", clause) and re.search(
                    r"отсутств|не найден|недоступ|не установлен", clause):
                assert re.search(r"если|возмож|не доказ|не подтверж|неизвест|"
                                 r"не установлена|не означает|не указыва|не свидетель", clause), detail


@pytest.mark.parametrize("stdout,stderr", [
    ("", "env: node: No such file or directory\n"),
    ("Logged in using ChatGPT\n", "env: node: No such file or directory\n"),
    ("", "wrapper notice\nenv: node: No such file or directory\n"),
    ("Logged in using ChatGPT\n", "wrapper notice\nenv: node: No such file or directory\n"),
])
def test_ac1_missing_node_explains_launch_before_conditional_login(auth_process, stdout, stderr):
    """Отсутствующий node объясняет 127 даже после шума и ложного подтверждения входа.

    Ловит мутацию: общий рецепт скрывает Node.js; чтение только первой строки
    теряет причину; ложный ChatGPT даёт ok; безусловный вход предшествует ремонту.
    """
    assert hasattr(preflight, "check_codex_chatgpt_auth"), "нет публичной проверки"
    auth_process.return_value = subprocess.CompletedProcess([], 127, stdout, stderr)
    result = preflight.check_codex_chatgpt_auth("developer")
    assert result[:2] == ("codex-chatgpt-auth", "fail"), result
    assert_launch_advice(result.detail, "developer", missing_node=True)


@pytest.mark.parametrize("stdout,stderr", [
    ("", ""),
    ("", "node: warning\n"),
    ("Logged in using ChatGPT\n", ""),
    ("", "Logged in using ChatGPT\n"),
    ("", "env: python: No such file or directory\n"),
    ("", "node: warning\nenv: python: No such file or directory\n"),
])
def test_ac2_unknown_launch_failure_does_not_invent_missing_node(auth_process, stdout, stderr):
    """127 без сообщения об отсутствующем node не доказывает причину или выход из аккаунта.

    Ловит мутацию: код 127, слово node либо независимый поиск node и No such file
    ошибочно объявляют Node.js отсутствующим; роль зашита как developer;
    для неизвестной причины теряется условность обоих действий рецепта.
    """
    assert hasattr(preflight, "check_codex_chatgpt_auth"), "нет публичной проверки"
    auth_process.return_value = subprocess.CompletedProcess([], 127, stdout, stderr)
    result = preflight.check_codex_chatgpt_auth("analyst")
    assert result[:2] == ("codex-chatgpt-auth", "fail"), result
    assert_launch_advice(result.detail, "analyst", missing_node=False)
    assert auth_process.call_count == 1
    assert auth_process.call_args.args[0][-2:] == ["login", "status"]
    for raw in (stdout, stderr):
        if raw.strip():
            assert raw.strip() not in result.detail
