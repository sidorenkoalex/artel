"""AC-3: префикс зависимости однозначен в момент `approve` при id-близнецах.

Группа: разовый
Красен до реализации: на базе префикс считается до заведения родителя; при подмене генератора родитель получает id, совпадающий с зависимостью во всех знаках, кроме последнего, и `approve` отказывает «префикс неоднозначен» — тот же сценарий на коде задачи обязан быть зелёным, а он красный, пока родитель заводится после вычисления префикса.

Подмены — в памяти дочернего pytest (модуль `_probe.py`): `twin_ids` —
каждый id из `idgen.new_task_id` после заведения задачи «Живая
зависимость» — её id с другим последним знаком; `shortest_prefix` —
`unique_prefix` берёт кратчайшую однозначную длину, форма ссылки —
префикс.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _child import (DIVISION_FILE, DIVISION_METHOD, base_root,  # noqa: E402
                    code_root, run_pytest)

pytestmark = pytest.mark.size("large")

MODES = ["twin_ids", "shortest_prefix"]
NODE = f"{DIVISION_FILE}::{DIVISION_METHOD}"


def test_ac3_twin_ids_green_on_task_red_on_base(tmp_path):
    """Подмена генератора id и кратчайший префикс: метод деления зелёный у кода задачи и красный «префикс неоднозначен» у базы.

    Итоги подмены сверяются: зависимость узнана, после неё выданы
    id-близнецы, выбран префикс — иначе зелень ничего не доказывает.

    Ловит мутацию: родитель деления по-прежнему заводится после
    вычисления префикса (порядок базы) — родитель-близнец совпадает с
    зависимостью по префиксу, `approve` отказывает «префикс
    неоднозначен», метод красный.
    """
    code, output, record = run_pytest(code_root(), [NODE], MODES, tmp_path)
    assert record.get("dependency"), (record, output)
    assert record.get("twins"), (record, output)
    assert [p["chosen"] for p in record.get("picks", [])] == [
        p["prefix"] for p in record.get("picks", [])] != [], (record, output)
    assert code == 0, output

    code, output, record = run_pytest(base_root(tmp_path), [NODE], MODES,
                                      tmp_path)
    assert record.get("twins"), (record, output)
    assert code != 0, output
    assert "префикс неоднозначен" in output, output
