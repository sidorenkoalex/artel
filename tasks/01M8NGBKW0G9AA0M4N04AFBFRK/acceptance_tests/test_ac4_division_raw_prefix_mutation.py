"""AC-4: метод деления ловит мутацию «префикс пишется как есть» при настоящем генераторе id.

Группа: разовый
Зелёный с рождения: на базе мутация тоже красит метод на сверке `merge_after` части 2, кроме прогонов, где родитель, заведённый после вычисления префикса, совпал с ним по началу (тогда отказ «префикс неоднозначен» и тест красный — исход базы зависит от миллисекунды заведения, это и есть нестабильность задачи); критерий держит, что смена порядка заведения эту чувствительность при настоящем генераторе id сохраняет.

Генератор id настоящий; подмены — в памяти дочернего pytest (модуль
`_probe.py`): `shortest_prefix` — форма ссылки «префикс», длина —
кратчайшая однозначная (`unique_prefix`, нижняя граница случайной
длины); `raw_merge_after` — мутация `merge_after.check`, возвращающая
элементы вместо найденных id.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _child import (DIVISION_FILE, DIVISION_METHOD, code_root,  # noqa: E402
                    run_pytest)

pytestmark = pytest.mark.size("large")

NODE = f"{DIVISION_FILE}::{DIVISION_METHOD}"
DEPS_NOTE = "merge_after части 2"


def test_ac4_raw_prefix_mutation_colors_method(tmp_path):
    """Мутация «префикс в `merge_after` как есть» при кратчайшем префиксе: метод деления красный на сверке `merge_after` части 2.

    Итоги подмены: префикс выбран и короче полного id зависимости — иначе
    мутация по поведению не отличается от разрешения в полный id.

    Ловит мутацию: префикс вычисляется до заведения родителя (порядок
    базы) — кратчайший префикс зависимости совпадает с началом id
    родителя, `approve` отказывает «префикс неоднозначен», метод краснеет
    на заведении частей, а не на сверке `merge_after`; либо родитель
    заводится до префикса, но префикс берётся во всю длину id — выбранный
    префикс не короче полного id.
    """
    code, output, record = run_pytest(
        code_root(), [NODE], ["shortest_prefix", "raw_merge_after"], tmp_path)
    picks = record.get("picks", [])
    assert len(picks) == 1, (record, output)
    pick = picks[0]
    assert pick["chosen"] == pick["prefix"], (pick, output)
    assert len(pick["prefix"]) < len(pick["dependency"]), (pick, output)
    assert code != 0, output
    assert DEPS_NOTE in output, output
    assert "префикс неоднозначен" not in output, output
