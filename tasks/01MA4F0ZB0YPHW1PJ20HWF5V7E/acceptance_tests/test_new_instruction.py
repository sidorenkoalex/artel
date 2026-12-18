"""Полное содержание нового пункта 2а и его включение в итоговую миссию.

Группа: разовый
Красен до реализации: функция и миссия рекомендуют новый ID-файл и «Второй законный путь» вместо полного эталона SPEC.
"""
import sys
from pathlib import Path

import pytest

from orchestrator import role_prompt, stack

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _expected import artel_point, author_mission
from _mission import mission


@pytest.mark.parametrize("task_id", ["01MA4F0ZB0YPHW1PJ20HWF5V7E", "01M8W0W7ZGMHS3BRE00MXV9YXB"])
@pytest.mark.parametrize("has_dir", [False, True])
def test_ac1_full_instruction_distinguishes_permissions(task_id, has_dir):
    """Один текст различает права на путь и техническую совместимость.

    Существующий tests/test_role_prompt.py допускает дописывание, отсутствующий
    разрешённый файл — создание по тому же адресу. Каталог, маска и чужой
    исторический ID-файл не заменяют точного модуля; правка помощника требует
    уточнения. Собственный новый ID-файл технически может пройти шаблон, но
    права его создать нет; прежняя функция вне принятого дописывания откатывается.
    Проверяется весь независимый текст этих правил, а не интерпретатор SPEC.
    Два ID выявляют кеширование префикса первой задачи; has_dir не добавляет
    альтернативный путь Артели.

    Ловит мутацию: разрешён запасной ID-файл, потеряно создание отсутствующего
    модуля, снят запрет правки помощников или обещан безусловный откат — полный
    пункт отличается от эталона; подстановка чужого префикса также обнаруживается.
    """
    assert hasattr(role_prompt, "long_lived_author_note"), "поверхности ещё нет"
    low = task_id.lower()
    profile = ("tests", f"tests/test_{low}_<имя>.py", f"tests/test_{low}_*.py", has_dir)
    actual = role_prompt.long_lived_author_note(f"tasks/{task_id}", profile, True)
    assert actual == artel_point(task_id)


@pytest.mark.parametrize("task_id", ["01MA4F0ZB0YPHW1PJ20HWF5V7E", "01M8W0W7ZGMHS3BRE00MXV9YXB"])
def test_ac2_mission_contains_exactly_one_new_point(monkeypatch, task_id):
    """Задание tests_writing содержит новый пункт и прежние пункты 1–5.

    Строка задачи временная, профиль и источники брифа подменены; сборщик и
    публичная функция настоящие. Сравнение всей вводной части независимое,
    дополнительно сравнивается пункт с функцией на том же входе.

    Ловит мутацию: миссия вставляет старый пункт, artel=False либо две копии
    нового; точное начало и счёт пунктов обнаруживают каждое расхождение.
    """
    assert hasattr(role_prompt, "long_lived_author_note"), "поверхности ещё нет"
    text, branch, profile = mission(monkeypatch, task_id)
    expected = artel_point(task_id)
    assert text.startswith(author_mission(task_id, branch, expected,
                                         stack.PER_TEST_TIMEOUT_SEC) + "\n\n")
    assert sum(line.startswith("2а) ") for line in text.splitlines()) == 1
    assert "Второй законный путь" not in text
    assert role_prompt.long_lived_author_note(f"tasks/{task_id}", profile, True) == expected
    assert text.count(expected) == 1
