"""У задачи пульта вне канарейки рубеж `in_dev -> verifying` не повторяет долгоживущие файлы и функции с импортом `random` (AC-7).

Группа: долгоживущий
Красен до реализации: рубеж повторяет файл и функцию с импортом random ещё config.LONG_LIVED_SEED_REPEATS раз — образец, красный со второго исполнения, краснеет в повторе, задача уходит в escalated с причиной «тест зависит от случайного зерна», проверка состояния verifying падает.

Стенд — песочница переходов на настоящем git (`FunctionsSandbox` из
`tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py`, по образцу
`tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py`): задача артели,
не канареечная. Держит связку «дерево лока — прогон pytest пультом на
рубеже — повторы — исход перехода `fsm.cmd_advance`»; дочерний pytest
заводит сам пульт (поэтому размер файла — большой). Гейты перехода вне
предмета подменены проходом в самой песочнице (`advance_in_dev`); гейт
формы тестов — настоящий, образец случайных входов без зерна не берёт.

Образец импортирует `random`, но не зовёт его. Счёт исполнений ведёт сам
образец: каждое исполнение дописывает счётчик во временном каталоге вне
репозитория (переменная окружения стенда); образец зелен первым
исполнением и красен каждым следующим. Имена и тексты — литералы.

Провалидировано временным стабом реализации (правило в test_lint, подключение
в узле, условие повтора на рубеже; снят, не закоммичен): все тесты файла
зелёные; мутации «узел без базы» и «декораторы не обходятся» краснят тесты.
"""
import hashlib

import pytest

from orchestrator import config, store
from scripts import guard
from tests.fixtures import _sandbox
from tests.test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries import FunctionsSandbox

pytestmark = pytest.mark.size("large")

COUNT_DIR_ENV = "ARTEL_SANDBOX_RNG_RULE_COUNT_DIR"
SEED_PHRASE = "тест зависит от случайного зерна"
SHARED = "tests/test_common_rng.py"

HEAD = '''"""Образец стенда: импорт random без случайных входов.

Группа: долгоживущий
"""
import os
import random
from pathlib import Path

import pytest

pytestmark = pytest.mark.size("small")
'''

COUNTED = '''

def {name}():
    """Функция образца: зелена первым исполнением, красна каждым следующим.

    Ловит мутацию: фикстура песочницы — повтор краснит функцию.
    """
    counter = Path(os.environ["{env}"]) / "{name}"
    seen = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(seen + 1))
    assert seen == 0, "повторное исполнение {name}"
'''

OTHER = '''

def test_ac1_other():
    """Функция другой задачи.

    Ловит мутацию: фикстура песочницы — зелёная функция.
    """
    assert 1 + 1 == 2
'''


@pytest.fixture
def box():
    """Стенд FunctionsSandbox после setUp."""
    yield from _sandbox(FunctionsSandbox)


def counted(name: str) -> str:
    return COUNTED.format(name=name, env=COUNT_DIR_ENV)


def own_file_scene(box) -> str:
    """Файл задачи с импортом `random` на ветке; лок — перечень файлов из
    него. Возвращает имя функции, которую считает образец."""
    name = "test_ac1_counted_file"
    text = HEAD + counted(name)
    box.wt_commit({box.own: text})
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    box.lock({box.own: digest}, guard.render_long_lived_functions_manifest({}))
    return name


def shared_function_scene(box) -> str:
    """Общий файл с импортом `random` в базе (функция другой задачи);
    ветка дописывает функцию задачи; лок — перечень функций из неё.
    Возвращает имя функции задачи."""
    name = "test_ac1_counted_shared"
    base_text = HEAD + OTHER
    (box.root / SHARED).write_text(base_text, encoding="utf-8")
    box.git("add", SHARED)
    box.git("commit", "-q", "-m", "база: общий файл с импортом random")
    box.git("push", "-q", "origin", f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
    box.wt_git("merge", "-q", "--ff-only", config.MAIN_BRANCH)
    text = base_text + counted(name)
    box.wt_commit({SHARED: text})
    found, reason = guard.long_lived_function_digests(SHARED, text.encode("utf-8"))
    assert found is not None, f"образец: {reason}"
    ident = f"{SHARED}::{name}"
    box.lock({}, guard.render_long_lived_functions_manifest({ident: found[ident]}))
    return name


@pytest.mark.parametrize("case", ["файл задачи", "функция общего файла"])
def test_ac7_artel_task_runs_seeded_tests_once(box, monkeypatch, tmp_path, case):
    """Задача пульта вне канарейки: файл либо функция задачи с импортом `random`, красные со второго исполнения, — переход в `verifying`, одно исполнение, ни причины «тест зависит от случайного зерна», ни `escalated`.

    Сценарий: случай «файл задачи» — долгоживущий файл задачи на ветке,
    лок — перечень файлов; случай «функция общего файла» — общий файл с
    импортом в базе, ветка дописывает функцию задачи, лок — перечень
    функций. `fsm.cmd_advance` из `in_dev`; счётчик образца — во временном
    каталоге вне репозитория.

    Ловит мутацию: повторы у задачи пульта остались — образец исполнен
    больше одного раза, краснеет в повторе, задача в `escalated` с
    причиной «тест зависит от случайного зерна»; повторы сняты только для
    файлов, а узлы функций общих файлов повторяются (краснеет случай
    «функция общего файла»).
    """
    assert not box.row()["is_canary"], box.note("стенд: задача канареечная")
    name = own_file_scene(box) if case == "файл задачи" else shared_function_scene(box)
    monkeypatch.setenv(COUNT_DIR_ENV, str(tmp_path))

    out = box.advance_in_dev()

    counter = tmp_path / name
    runs = int(counter.read_text()) if counter.exists() else 0
    steps = store.task_steps(store.db(), box.TASK)
    assert box.state() == "verifying", box.note(f"{case}\n{out}")
    assert runs == 1, box.note(f"{case}: исполнений {runs}\n{out}")
    assert not [row for row in steps
                if SEED_PHRASE in f"{row['action']} {row['detail'] or ''}"], \
        box.note(f"{case}: причина повтора в журнале\n{out}")
    assert not [row for row in steps
                if "escalated" in f"{row['action']} {row['detail'] or ''}"], \
        box.note(f"{case}: было escalated\n{out}")
