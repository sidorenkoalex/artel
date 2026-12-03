"""AC-4: параметры `_TransitionSandbox` и четыре наследника на них.

Группа: разовый

Красен до реализации: помощника `tests/test_git_fixation.py::_pult_stand_template` и атрибутов `BASE_FILES`/`BASE_MESSAGE`/`INITIAL_STATE`/`before_base` у `_TransitionSandbox` ещё нет — первые проверки `assert hasattr(...)` падают провалом проверки.

Литералы ожидаемого — из кода классов на `origin/main` (1e813f7f):
сообщения коммитов базы и начальные состояния — строками, тексты файлов
базы и планки — суммами sha256 их текстов.
Провалидировано временным стабом реализации (снят): тест зелёный.
"""
import hashlib
import random
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _stand  # noqa: E402
from _stand import sandbox, store, test_git_fixation  # noqa: E402

SEED_LINE = "зерно: 20261203"
PLANK_REL = "acceptance_tests/test_ac1_plank.py"
PLANK_SHA = "e263f386d986179f823e29df58d39d800d874ab32761c00f104f41ad701b5aea"

# Класс: (сообщение коммита базы, {путь файла базы: sha256 текста},
# начальное состояние задачи, печатает ли зерно).
EXPECTED = {
    "_TransitionSandbox": (
        "база: существующие tests/",
        {"tests/test_existing.py":
         "d564d73eb903a0bae79e2d2ebac03c594f6bb203a30d49a7d0ffd85043f2a6a5"},
        "tests_writing", False),
    "FunctionsSandbox": (
        "база: общий файл tests/",
        {"tests/test_shared.py":
         "8f308272e179528301636c565f95553a94e9d0ebce5b334f0964e46055aec1dd"},
        "tests_writing", True),
    "ModuleCodeSandbox": (
        "база: общий файл tests/",
        {"tests/test_shared.py":
         "a1477a9634a60684ea8068490a8eedd12efb94f00d59bc82aff2b5420061e82e"},
        "in_dev", True),
    "AmendSharedSandbox": (
        "база: общий файл tests/",
        {"tests/test_shared.py":
         "8d86d77deb8b0657a73a1e865ccc667a7bd72a04c856622fad09f2c6dfa9ef42"},
        "tests_writing", True),
    "AmendFunctionsSandbox": (
        "база: tests/",
        {"tests/test_base.py":
         "0344e2187a6979ffb58abe7e8d3e421624941682854997e3d87aa99d1c30228d"},
        "tests_writing", True),
}


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main_subjects(root: Path) -> list:
    res = sandbox._REAL_RUN(["git", "--no-optional-locks", "log",
                             "--format=%s", "refs/heads/main", "--"],
                            cwd=root, capture_output=True, text=True)
    assert res.returncode == 0, f"git log main: {res.stderr}"
    return res.stdout.splitlines()


@pytest.mark.parametrize("name", [
    "_TransitionSandbox",
    "FunctionsSandbox",
    "ModuleCodeSandbox",
    "AmendSharedSandbox",
    "AmendFunctionsSandbox",
])
def test_ac4_transition_stand_carries_expected_base(name):
    """Стенд класса переходов несёт ожидаемую базу, origin, планку и зерно.

    Сценарий: `_TransitionSandbox.setUp` подменён счётчиком вызовов,
    `RealPultGitTest.setUp` — отметкой вызывающего кода, `before_base`
    класса — шпионом, который отмечает, есть ли уже на `main` корня коммит
    с `BASE_MESSAGE` класса, и зовёт исходный хук. Стенд строится один раз;
    проверяются сообщение и файлы головы `main`, тексты файлов базы,
    состояние задачи в базе, планка в ссылке документов, `own`, строка
    зерна, `functions`/`own_text` у `AmendFunctionsSandbox`, голова `main`
    origin равна голове `main` корня, корень чист, `base_sha` — голова
    `main`; `_TransitionSandbox.setUp` вызван ровно раз, `RealPultGitTest.
    setUp` — только из него; хук вызван ровно раз и до коммита базы.

    Ловит мутацию: наследник оставлен с прежним телом в обход родителя —
    счётчик `_TransitionSandbox.setUp` 0, `RealPultGitTest.setUp` зван из
    наследника.
    Ловит мутацию: значение атрибута по умолчанию меняет стенд
    `_TransitionSandbox` — иное сообщение/файл/состояние у него.
    Ловит мутацию: наследник строит базу с другим файлом, сообщением или
    состоянием — расхождение с литералами класса.
    Ловит мутацию: база не отправлена в origin — голова `main` origin иная.
    Ловит мутацию: `base_sha` не голова `main` — неравенство.
    Ловит мутацию: `before_base` вызван после коммита базы или не вызван —
    шпион отметил коммит базы либо не отметил вызова.
    Ловит мутацию: зерно снова случайное — нет строки «зерно: 20261203»,
    `functions` не от литерала зерна.
    """
    _stand.assert_presence()
    transition = _stand.sandbox_class("_TransitionSandbox")
    for attr in ("BASE_FILES", "BASE_MESSAGE", "INITIAL_STATE", "before_base"):
        assert hasattr(transition, attr), f"у _TransitionSandbox нет {attr}"
    message, files, state, prints_seed = EXPECTED[name]
    cls = _stand.sandbox_class(name)
    real_pult = test_git_fixation.RealPultGitTest

    transition_setup = transition.__dict__["setUp"]
    real_pult_setup = real_pult.__dict__["setUp"]
    transition_calls = []
    real_pult_callers = []
    hook_calls = []
    original_hook = cls.before_base

    def counted_setup(self):
        transition_calls.append(self)
        return transition_setup(self)

    def noted_real_pult_setup(self):
        real_pult_callers.append(sys._getframe(1).f_code)
        return real_pult_setup(self)

    def spy_hook(self):
        hook_calls.append(cls.BASE_MESSAGE in main_subjects(Path(self.root)))
        return original_hook(self)

    with mock.patch.object(transition, "setUp", counted_setup), \
            mock.patch.object(real_pult, "setUp", noted_real_pult_setup), \
            mock.patch.object(cls, "before_base", spy_hook), \
            _stand.built(cls) as (sb, out):
        root = Path(sb.root)
        row_state = store.get_task(store.db(), sb.TASK)["state"]
        own = sb.own
        task = sb.TASK
        base_sha = sb.base_sha
        functions = getattr(sb, "functions", None)
        own_text = getattr(sb, "own_text", None)
        head = _stand.git(root, "rev-parse", "refs/heads/main").strip()
        subject = _stand.git(root, "log", "-1", "--format=%s",
                             "refs/heads/main").strip()
        names = _stand.git(root, "show", "--name-only", "--format=",
                           "refs/heads/main").split()
        texts = {rel: sha256(_stand.git(root, "show", f"refs/heads/main:{rel}"))
                 for rel in names}
        plank = _stand.git(root, "show",
                           f"refs/artifacts/{task}:tasks/{task}/{PLANK_REL}")
        origin = Path(_stand.git(root, "remote", "get-url", "origin").strip())
        origin_head = _stand.git(origin, "rev-parse", "refs/heads/main").strip()
        status = _stand.git(root, "status", "--porcelain")

    assert len(transition_calls) == 1, (
        f"_TransitionSandbox.setUp вызван {len(transition_calls)} раз")
    assert real_pult_callers == [transition_setup.__code__], (
        f"RealPultGitTest.setUp вызван из {real_pult_callers}")
    assert hook_calls == [False], (
        f"before_base: вызовы {hook_calls} (True — после коммита базы)")
    assert cls.BASE_MESSAGE == message
    assert subject == message
    assert sorted(names) == sorted(files)
    assert texts == files
    assert row_state == state
    assert sha256(plank) == PLANK_SHA, "текст планки в ссылке документов иной"
    assert own == f"tests/test_{task.lower()}_alpha.py"
    assert origin_head == head, "голова main origin не равна голове main корня"
    assert status == "", f"рабочая копия пульта не чиста: {status!r}"
    assert base_sha == head, "base_sha не голова main после коммита базы"
    if prints_seed:
        assert SEED_LINE in out.splitlines(), f"вывод подготовки: {out!r}"
    if name == "AmendFunctionsSandbox":
        rng = random.Random(20261203)
        expected = {_stand.amend_functions.word(rng): n for n in range(1, 4)}
        assert functions == expected
        assert own_text == _stand.amend_functions.own_source(expected)
