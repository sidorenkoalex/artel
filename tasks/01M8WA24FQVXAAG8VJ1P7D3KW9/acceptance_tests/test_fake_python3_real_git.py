"""Стухшая карта при подложном `python3` первым в PATH на настоящем git: AC-5.

Группа: разовый
Красен до реализации: база пересобирает карту дочерним запуском генератора — в песочнице это заглушка `scripts/codebase_map.py`, пишущая метку вместо разделов модулей, поэтому раздела `## orchestrator/m0.py` в тексте брифа нет и утверждение о нём падает.

Песочница — `BriefStaleMapSandbox` долгоживущего файла
`tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py` (её
`setUp` по SPEC не меняется): настоящий git, карта закоммичена с
`built_at_sha` коммита, после которого добавлены модули `orchestrator/m*.py`
(от одного до трёх по зерну; `m0` есть при любом зерне). Критерий AC-5
описывает новое поведение правленой по мандату функции этого файла; правит
её разработчик (ADR-0033, А7а), здесь — разовый тест того же поведения.

Наблюдение аудита SPEC (раздел «Материалы»): в шаге роли `git` в PATH может
быть обёрткой пульта, исполняющей `python3`, — тогда подложный `python3`
роняет и git. Прогон командой `plank-run` со временным стабом реализации
прошёл зелёным; стаб удалён.
"""
import os
import stat
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _brief_map import STALE_NOTE, sandbox  # noqa: E402
from orchestrator import brief, store  # noqa: E402


@pytest.fixture
def stale_pult():
    """Экземпляр `BriefStaleMapSandbox` после `setUp()`."""
    from tests.test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter import (
        BriefStaleMapSandbox)
    yield from sandbox(BriefStaleMapSandbox)


def test_ac5_stale_map_built_in_memory_with_fake_python3_first(stale_pult, tmp_path,
                                                               monkeypatch):
    """Подложный `python3` первым в PATH: бриф получает карту с разделом модуля песочницы, дерево чисто.

    Сценарий: первым в PATH — `python3`, завершающийся кодом 1. Карта
    стухла по git. `brief.fresh_map_text` возвращает текст с разделом
    `## orchestrator/m0.py` без пометки «КАРТА НЕАКТУАЛЬНА»;
    `git status --porcelain` песочницы после сборки пуст. Зерно песочницы
    печатается её `setUp` и входит в текст провала.

    Ловит мутацию: сборка снова идёт дочерним процессом генератора (в
    песочнице — заглушка с меткой: раздела модуля нет) или пишет карту в
    рабочее дерево без отката (`git status --porcelain` не пуст).
    """
    fake = tmp_path / "python3"
    fake.write_text("#!/bin/sh\necho 'подложный python3' >&2\nexit 1\n",
                    encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    with monkeypatch.context() as patched:
        patched.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
        text = brief.fresh_map_text(store.db(), stale_pult.task)

    status = stale_pult.git("status", "--porcelain")
    context = stale_pult.note(f"карта брифа:\n{text}")
    assert "## orchestrator/m0.py" in text, context
    assert STALE_NOTE not in text, context
    assert status.strip() == "", stale_pult.note(f"git status --porcelain:\n{status}")
