"""AC-2: варианты метода повреждённой отметки ловят свои мутации `_failed_age`.

Группа: разовый
Зелёный с рождения: вариант базы `str(int(time.time()) + 10 ** 8)` уже лежит в будущем и красится мутацией «без `age < 0`», вариант «не число» — мутацией времени изменения; критерий держит, что постоянное `str(10 ** 11)` кода задачи эту чувствительность сохраняет.

Мутации — подмена `acceptance._failed_age` в памяти дочернего pytest
(модуль `_probe.py`, режимы `no_age_check` и `nan_mtime`); файлы
`orchestrator/` не меняются. Гоняется метод
`test_damaged_failure_mark_is_removed_and_build_runs` рабочей копии.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _child import (PYCACHE_FILE, PYCACHE_METHOD, code_root,  # noqa: E402
                    outcomes, run_pytest)

pytestmark = pytest.mark.size("large")


@pytest.mark.parametrize("modes, expected", [
    ([], {"число": "passed", "не число": "passed"}),
    (["no_age_check"], {"число": "failed", "не число": "passed"}),
    (["nan_mtime"], {"не число": "failed"}),
])
def test_ac2_failed_age_mutations_color_their_variant(tmp_path, modes,
                                                      expected):
    """Метод повреждённой отметки под мутацией `_failed_age` в дочернем pytest: исход каждого варианта — как в критерии.

    Без мутаций оба варианта зелёные; «условие `age < 0` снято» — вариант
    с будущим временем красный, «не число» зелёный; «нечисловое
    содержимое читается временем изменения файла» — «не число» красный.

    Ловит мутацию: второй вариант заменён значением из прошлого
    (`str(10 ** 9 + 7)`) — под мутацией «без `age < 0`» возраст отметки
    велик, решение `build`, вариант зелёный вместо красного; вариант «не
    число» убран из параметризации — исхода «не число» нет в итогах.
    """
    code, output, record = run_pytest(
        code_root(), [f"{PYCACHE_FILE}::{PYCACHE_METHOD}"], modes, tmp_path)
    got = outcomes(record)
    for variant, outcome in expected.items():
        assert variant in got, (variant, got, output)
        assert got[variant][0] == outcome, (variant, got[variant], output)
