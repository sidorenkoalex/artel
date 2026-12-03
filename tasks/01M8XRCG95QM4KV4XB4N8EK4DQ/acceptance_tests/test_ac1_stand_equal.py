"""AC-1: стенд копией шаблона равен стенду прежнего пути.

Группа: разовый

Красен до реализации: помощника `tests/test_git_fixation.py::_pult_stand_template` ещё нет — первая проверка случая `assert hasattr(test_git_fixation, "_pult_stand_template")` падает провалом проверки.

Сравнивается «Состояние стенда» SPEC (`_stand.pult_state`): перечень
`sandbox.stand_state`, хуки, заглушка окружения с меткой корня, коды
`diff-files`/`diff-index`, `worktree list --porcelain` с номерами вместо
sha, строка задачи без полей времени; у песочниц переходов — ещё origin,
рабочая копия задачи, позиция `base_sha` и печать зерна. Обе подготовки
идут с одним литеральным номером задачи (`_stand.TASK_LITERAL`).
Провалидировано временным стабом реализации (снят): тесты зелёные.
"""
import os
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _stand  # noqa: E402
from _stand import test_git_fixation  # noqa: E402

IDENTITY = {
    "GIT_AUTHOR_NAME": "Стенд Автор",
    "GIT_AUTHOR_EMAIL": "author@stand.invalid",
    "GIT_COMMITTER_NAME": "Стенд Коммитер",
    "GIT_COMMITTER_EMAIL": "committer@stand.invalid",
}


def copy_and_reference(cls) -> tuple:
    """Состояние стенда `cls` копией шаблона и внутри `no_stand_templates()`."""
    with _stand.built(cls) as (sb, out):
        copied = _stand.pult_state(sb, out)
    with _stand.built(cls, templates=False) as (sb, out):
        reference = _stand.pult_state(sb, out)
    return copied, reference


@pytest.mark.parametrize("name", [
    "RealPultGitTest",
    "_TransitionSandbox",
    "FunctionsSandbox",
    "ModuleCodeSandbox",
    "AmendSharedSandbox",
    "AmendFunctionsSandbox",
])
def test_ac1_template_copy_state_equals_built_state(name):
    """Стенд класса копией шаблона равен стенду того же класса прежним путём.

    Сценарий: шаблон построен (`_pult_stand_template()` не `None`); класс
    готовится копией шаблона, снимается состояние, песочница убирается;
    затем тот же класс готовится внутри `no_stand_templates()` с тем же
    номером задачи; снимки равны целиком, коды `diff-files` и
    `diff-index` копии — 0.

    Ловит мутацию: в шаблон попал файл, которого нет у прежнего пути, или
    не попал отслеживаемый `targets.yaml` — различие в `files`/`status`
    снимка корня (стаб без `targets.yaml` давал `?? targets.yaml`).
    Ловит мутацию: индекс копии не обновлён — `diff-files` копии отвечает 1.
    Ловит мутацию: заглушка окружения взята из шаблона — `bin/python`
    несёт путь чужого корня, метка `<root>` не подставляется.
    """
    _stand.assert_presence()
    assert test_git_fixation._pult_stand_template() is not None, (
        "шаблон стенда не построен — копии нечего сравнивать")
    copied, reference = copy_and_reference(_stand.sandbox_class(name))
    assert copied["diff-files"] == 0, "diff-files копии не 0"
    assert copied["diff-index"] == 0, "diff-index копии не 0"
    for key in sorted(set(copied) | set(reference)):
        assert copied.get(key) == reference.get(key), (
            f"{name}: состояние «{key}» копии отличается от прежнего пути")


def test_ac1_env_identity_reaches_template_and_key():
    """Автор коммита `init` копии — из окружения, ключ шаблона его учитывает.

    Сценарий: с фиксированными `GIT_AUTHOR_*`/`GIT_COMMITTER_*` в
    окружении `RealPultGitTest` готовится копией шаблона и прежним путём —
    состояния равны, у корневого коммита `main` автор и коммитер — значения
    окружения. Затем, без этих переменных, стенд копией шаблона несёт
    автора и коммитера `artel tests`.

    Ловит мутацию: ключ шаблона без окружения — стенд без переменных
    получает копию шаблона с автором из окружения прошлого случая (или
    стенд с переменными — шаблон без них), автор корневого коммита не тот.
    """
    _stand.assert_presence()
    cls = _stand.sandbox_class("RealPultGitTest")
    with mock.patch.dict("os.environ", IDENTITY):
        assert test_git_fixation._pult_stand_template() is not None, (
            "шаблон стенда не построен")
        copied, reference = copy_and_reference(cls)
    for key in sorted(set(copied) | set(reference)):
        assert copied.get(key) == reference.get(key), (
            f"состояние «{key}» копии отличается от прежнего пути")
    commit = _stand.init_commit(copied)
    assert commit[2:6] == (IDENTITY["GIT_AUTHOR_NAME"],
                           IDENTITY["GIT_AUTHOR_EMAIL"],
                           IDENTITY["GIT_COMMITTER_NAME"],
                           IDENTITY["GIT_COMMITTER_EMAIL"]), commit

    with mock.patch.dict("os.environ", {}):
        for name in _stand.GIT_IDENTITY:
            os.environ.pop(name, None)
        with _stand.built(cls) as (sb, out):
            plain = _stand.pult_state(sb, out)
    commit = _stand.init_commit(plain)
    assert commit[2:6] == ("artel tests", "artel@example.invalid",
                           "artel tests", "artel@example.invalid"), commit
