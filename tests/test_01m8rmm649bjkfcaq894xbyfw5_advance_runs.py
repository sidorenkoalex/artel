"""Прогоны пульта по целям перечня функций: `in_dev -> verifying`, прогон после подтяжки main и повторы с зерном (ADR-0033 пп.7, 9; AC-2, AC-4, AC-5 — случай повторов).

Группа: долгоживущий
Красен до реализации: прогон на `in_dev -> verifying`, прогон после подтяжки main и повторы с зерном берут только ключи перечня файлов — функции задачи в общем файле не гоняются вовсе: красная функция задачи не отклоняет переход и не эскалирует задачу.

Стенд — песочница переходов на настоящем git задачи Т5
(`FunctionsSandbox` из
`tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py`). Держит
связку «дерево лока — выбор целей — прогон pytest пультом — исход
перехода `fsm.cmd_advance`»: дочерний pytest заводит сам пульт на
рубеже (поэтому размер файла — большой). Гейты перехода вне предмета
подменены проходом в самой песочнице (`advance_in_dev`); в случае
подтяжки main переход идёт без этой песочницы рубежей — ветка
опубликована в `origin`, зоны и заявки мутации заданы данными.

Общий файл `S` задачи на ветке собирается тестом: функции задачи и
функции других задач, имена — от зерна `random` (зерно печатается и
входит в текст провала). Краснота функции задаётся переменными
окружения, которые читает сама функция: байты файла после лока не
меняются (правку отклонила бы сверка перечня функций). Повторный
красный исход — счётчик исполнений функции во временном каталоге.

Зелён и до реализации случай AC-2 «красна функция другой задачи»
(функции общего файла сегодня не гоняются вовсе). Провалидировано
временным стабом реализации (снят, не закоммичен): все тесты файла
зелёные; мутация «узел детали повтора — из отчёта прогона» краснит AC-5.
"""
import random

import pytest

from orchestrator import config
from scripts import guard
from tests.fixtures import _sandbox
from tests.test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries import (
    FunctionsSandbox, word)
from tests.test_git_fixation import PLAN_READY

pytestmark = pytest.mark.size("large")

RED_ENV = "ARTEL_SANDBOX_SHARED_RED"
FLIP_ENV = "ARTEL_SANDBOX_SHARED_FLIP"
FLIP_DIR_ENV = "ARTEL_SANDBOX_SHARED_FLIP_DIR"
PLANK_REFUSAL = "переход отклонён: приёмочные тесты"

S_HEAD = '''"""Общий файл модуля песочницы: функции задачи и функции других задач."""
import os
{imports}from pathlib import Path


def red(name):
    """Красна ли функция `name` в этом исполнении — по окружению стенда."""
    if os.environ.get("{red_env}") == name:
        return True
    flips = os.environ.get("{flip_dir_env}")
    if not flips or os.environ.get("{flip_env}") != name:
        return False
    counter = Path(flips) / name.replace(":", "_")
    seen = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(seen + 1))
    return seen > 0
'''

FUNCTION = '''

def {name}():
    """Функция {owner}.

    Ловит мутацию: фикстура песочницы — функция красна по окружению.
    """
{seed}    assert not red("{key}"), "красная функция {key}"
'''

CLASS_HEAD = '''

class {cls}:
    """Класс общего файла."""
'''

METHOD = '''
    def {name}(self):
        """Метод {owner}.

        Ловит мутацию: фикстура песочницы — метод красен по окружению.
        """
{seed}        assert not red("{key}"), "красный метод {key}"
'''

SEED_LINES = ('    seed = random.randrange(1 << 30)\n'
              '    print(f"зерно: {seed}")\n')


@pytest.fixture
def box():
    """Стенд FunctionsSandbox после setUp."""
    yield from _sandbox(FunctionsSandbox)


def shared_head(seeded: bool) -> str:
    return S_HEAD.format(imports="import random\n" if seeded else "",
                         red_env=RED_ENV, flip_env=FLIP_ENV, flip_dir_env=FLIP_DIR_ENV)


def function(name: str, owner: str, seeded: bool = False) -> str:
    return FUNCTION.format(name=name, owner=owner, key=name,
                           seed=SEED_LINES if seeded else "")


def method(cls: str, name: str, owner: str, seeded: bool = False) -> str:
    seed = "".join(f"    {line}\n" for line in SEED_LINES.splitlines()) if seeded else ""
    return METHOD.format(name=name, owner=owner, key=f"{cls}::{name}", seed=seed)


def shared_path(box) -> str:
    """Общий файл модуля: новый файл `tests/test_<слово>.py` без префикса
    задачи (так его не примет за свой шаблон имени)."""
    return f"tests/test_{word(box.rng)}.py"


def lock_functions(box, path: str, text: str, idents) -> None:
    """Лок: пустой перечень файлов и перечень функций `idents` файла `path`
    с суммами по правилу Т5."""
    found, reason = guard.long_lived_function_digests(path, text.encode("utf-8"))
    assert found is not None, box.note(f"фикстура: {reason}")
    box.lock({}, guard.render_long_lived_functions_manifest(
        {ident: found[ident] for ident in idents}))


def two_owner_scene(box) -> tuple[str, str, str]:
    """`S` на ветке: функция задачи и функция другой задачи (порядок — от
    зерна); лок — перечень функций из функции задачи. Возвращает (путь S,
    имя функции задачи, имя функции другой задачи)."""
    path = shared_path(box)
    own, other = f"test_ac1_{word(box.rng)}", f"test_ac1_{word(box.rng)}"
    blocks = [function(own, "задачи"), function(other, "другой задачи")]
    box.rng.shuffle(blocks)
    text = shared_head(False) + "".join(blocks)
    box.wt_commit({path: text})
    lock_functions(box, path, text, [f"{path}::{own}"])
    return path, own, other


def two_owner_base_scene(box) -> tuple[str, str, str]:
    """`S` в базе: заголовок модуля и функция другой задачи — коммит в
    `main` (`put_in_base`); ветка добавляет только функцию задачи (место —
    от зерна), код уровня модуля и чужую функцию не трогает, так что гейт
    «код вне тестовых функций» переход не отклоняет. Лок — перечень
    функций из функции задачи. Возвращает (путь S, имя функции задачи,
    имя функции другой задачи)."""
    path = shared_path(box)
    own, other = f"test_ac1_{word(box.rng)}", f"test_ac1_{word(box.rng)}"
    own_block, other_block = function(own, "задачи"), function(other, "другой задачи")
    put_in_base(box, path, shared_head(False) + other_block)
    blocks = [own_block, other_block]
    box.rng.shuffle(blocks)
    text = shared_head(False) + "".join(blocks)
    box.wt_commit({path: text})
    lock_functions(box, path, text, [f"{path}::{own}"])
    return path, own, other


# ---------------------------------------------------------------- AC-2

@pytest.mark.parametrize("red_owner, expected_state", [
    ("задачи", "in_dev"),
    ("другой задачи", "verifying"),
])
def test_ac2_in_dev_run_takes_shared_function_nodes(box, monkeypatch, red_owner, expected_state):
    """В общем файле функция задачи и функция другой задачи: прогон `in_dev -> verifying` гоняет узел функции задачи, а не файл.

    Сценарий: красная функция задачи — `fsm.cmd_advance` оставляет
    задачу в `in_dev` с отказом «приёмочные тесты», вывод называет её
    узел `S::<функция>`; красная функция другой задачи при зелёной
    функции задачи — переход в `verifying`, отказа прогона приёмки нет.

    Ловит мутацию: `S` гоняется целиком (красная чужая функция
    отклоняет переход); функции общего файла не гоняются вовсе (красная
    функция задачи проходит в `verifying`).
    """
    path, own, other = two_owner_base_scene(box)
    red = own if red_owner == "задачи" else other
    monkeypatch.setenv(RED_ENV, red)

    out = box.advance_in_dev()

    assert box.state() == expected_state, box.note(f"красна {red_owner}\n{out}")
    refusals = box.journal_rows(PLANK_REFUSAL)
    if expected_state == "in_dev":
        assert refusals, box.note(out)
        assert f"{path}::{own}" in out, box.note(out)
    else:
        assert refusals == [], box.note(out)


# ---------------------------------------------------------------- AC-4

def advance_main(box) -> str:
    """`main` в `origin` уходит вперёд кодовым (не документным) коммитом;
    возвращает путь нового файла."""
    rel = f"lib_{word(box.rng)}.py"
    (box.root / rel).write_text(f"VALUE = {box.rng.randint(1, 999)}\n", encoding="utf-8")
    box.git("add", rel)
    box.git("commit", "-q", "-m", "main уходит вперёд")
    box.git("push", "-q", "origin", f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
    return rel


def advance_in_dev_with_pull(box, zones: str) -> str:
    """`in_dev -> verifying` настоящим `fsm.cmd_advance` с подтяжкой main:
    PLAN готов, зоны заданы, ветка опубликована в `origin`."""
    box.artifact_commit({"PLAN.md": PLAN_READY.format(task=box.TASK)}, "PLAN готов")
    box.wt_git("push", "-q", "origin", f"HEAD:refs/heads/{box.branch}")
    box.set_row(state="in_dev", zones=zones)
    return box.advance()


def test_ac4_pull_run_takes_shared_function_nodes(box, monkeypatch):
    """После подтяжки main прогон идёт по целям перечня функций: красная функция задачи в общем файле — задача в `escalated`, деталь называет её узел.

    Сценарий: в общем файле функция задачи (красная по окружению) и
    функция другой задачи; лок — перечень функций из функции задачи;
    `main` в `origin` ушёл вперёд кодовым коммитом. `fsm.cmd_advance`
    из `in_dev` подтягивает main, прогоняет планку и цели —
    задача в `escalated`, деталь перехода называет `S::<функция>`.

    Ловит мутацию: подтяжка гоняет прежний список файлов (функции
    общего файла не исполняются, прогон зелёный, эскалации нет); прогон
    после подтяжки не берёт узлы функций.
    """
    path, own, _other = two_owner_scene(box)
    pulled = advance_main(box)
    monkeypatch.setenv(RED_ENV, own)

    out = advance_in_dev_with_pull(box, path)

    assert (box.wt / pulled).is_file(), box.note(f"подтяжки main не было\n{out}")
    assert box.state() == "escalated", box.note(out)
    assert f"{path}::{own}" in out, box.note(out)


# ---------------------------------------------------------------- AC-5

def put_in_base(box, path: str, text: str) -> None:
    """`S` — файл базы: коммит в `main` (и в `origin`), ветка задачи
    перемотана на него. Функции модуля и класс в одном файле — форма,
    которую гейт формы тестов отклонил бы у файла, тронутого веткой; файл
    базы ветка не трогает."""
    (box.root / path).write_text(text, encoding="utf-8")
    box.git("add", path)
    box.git("commit", "-q", "-m", "база: общий файл модуля")
    box.git("push", "-q", "origin", f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
    box.wt_git("merge", "-q", "--ff-only", config.MAIN_BRANCH)


@pytest.mark.parametrize("flip_key", ["test_a", "TestC::test_m"])
def test_ac5_seed_repeats_name_red_shared_node(box, monkeypatch, tmp_path, flip_key):
    """Канареечная задача, общий файл с импортом `random` и двумя функциями задачи: красная в повторе ровно одна — эскалация с её узлом в форме идентификатора перечня.

    Сценарий: `S` (файл базы, ветка его не трогает — гейт формы тестов
    не судит смешение функций модуля и класса) несёт `import random`,
    функцию модуля `test_a` и метод `TestC::test_m` (обе — функции
    задачи по перечню функций лока, обе печатают зерно), плюс функцию
    другой задачи; задача канареечная — повтор с зерном остался только у
    задач, которых не судит гейт формы тестов; обе функции задачи зелёные
    в первом прогоне `in_dev -> verifying`, а `flip_key` краснеет со
    второго исполнения.
    Задача в `escalated`; деталь перехода содержит `"<S>::<flip_key> — "`,
    не содержит удвоенного узла `"<S>::<flip_key>::<flip_key>"` и не
    называет вторую функцию задачи.

    Ловит мутацию: функция общего файла выпадает из повторов (эскалации
    нет); повтор двух функций одного файла одним вызовом `run_repeat`
    называет чужой узел; деталь берёт имя из отчёта прогона — узел удвоен.
    """
    path = shared_path(box)
    blocks = [function("test_a", "задачи", seeded=True),
              CLASS_HEAD.format(cls="TestC") + method("TestC", "test_m", "задачи", seeded=True),
              function(f"test_ac1_{word(box.rng)}", "другой задачи")]
    random.Random(20261203).shuffle(blocks)
    text = shared_head(True) + "".join(blocks)
    put_in_base(box, path, text)
    idents = {"test_a": f"{path}::test_a", "TestC::test_m": f"{path}::TestC::test_m"}
    lock_functions(box, path, text, list(idents.values()))
    monkeypatch.setenv(FLIP_DIR_ENV, str(tmp_path))
    monkeypatch.setenv(FLIP_ENV, flip_key)
    box.set_row(is_canary=1)

    out = box.advance_in_dev()

    assert box.state() == "escalated", box.note(out)
    details = box.journal_rows("state -> escalated")
    assert details, box.note(out)
    detail = details[-1]
    red_ident = idents[flip_key]
    green_ident = next(v for k, v in idents.items() if k != flip_key)
    assert f"{red_ident} — " in detail, box.note(detail)
    assert f"{red_ident}::{flip_key}" not in detail, box.note(detail)
    assert green_ident not in detail, box.note(detail)
