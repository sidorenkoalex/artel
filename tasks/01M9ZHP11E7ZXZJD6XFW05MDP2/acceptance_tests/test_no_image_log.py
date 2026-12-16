"""Разовые отрицательные контроли точного журнала no_image.

Группа: разовый
Красен до реализации: исходный тест принимает искажённый журнал при верной причине с IMAGE.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _probe import EXPECTED_CALLS, isolated, run_case, require_success, require_rejected


@pytest.mark.parametrize("mutation", [
    "version_arg", "image_arg", "command_arg", "reverse", "extra",
    "missing_version", "missing_image",
])
def test_ac2_rejects_inexact_no_image_log(tmp_path, mutation):
    """Верная причина отсутствия образа не оправдывает неверный журнал.

    Ловит мутацию: проверка только наличия image inspect пропускает неверные
    аргументы, порядок, лишний или отсутствующий вызов до контроля.
    """
    with isolated(tmp_path) as (module, root):
        good = run_case(module, root, "no_image", module.IMAGE)
        require_success(good)
        assert module.IMAGE in good["events"][0]["reason"]
        assert [row["argv"] for row in good["events"][0]["calls"]] == EXPECTED_CALLS
        bad = run_case(module, root, "no_image", module.IMAGE, mutation=mutation)
        assert module.IMAGE in bad["events"][0]["reason"]
        require_rejected(bad, mutation)
