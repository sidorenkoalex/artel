"""AC-21: функция `ArtelMergeTest::test_ac2_closing_retro_carries_outcome_cost_and_counters`
на закреплённом входе с пометками manual в планке стенда зелёная, и за её
прогон настоящая `orchestrator.manual_check.approve_refuses` исполнена.

Группа: разовый

Красен до реализации: модуля `orchestrator.manual_check` ещё нет — первая
строка теста `assert importlib.util.find_spec(…) is not None` падает
провалом проверки (и настоящей `approve_refuses` исполнить нечему).

Прогон — pytest в рабочей копии кода с плагином `_probe_plugin`: зерно
`DocsSandbox.setUp` закреплено литералом `_run.CLOSING_SEED` на время
прогона (файл стенда не правится), число пометок manual плагин записывает
из вызова `plank_text` в `test_ac2_…`, исполнения настоящей
`approve_refuses` — профилировщиком по коду функции модуля
`orchestrator.manual_check` (подмена атрибута модуля их не изображает).
"""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _lists import AC2_CLOSING  # noqa: E402
from _run import CLOSING_SEED, run_pytest  # noqa: E402


def test_ac21_closing_test_passes_by_marks_with_real_check_at_fixed_seed():
    """Функция теста закрытия на зерне с `manual >= 1` зелёная, и настоящая
    проверка отметок за прогон исполнена хотя бы раз.

    Ловит мутацию: правка ослабила утверждения или отметки не ставятся
    (функция красна при `manual >= 1`); тест проходит за счёт подмены
    `approve_refuses` в песочнице, а не отметок (настоящая функция не
    исполнена ни разу).
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"

    run = run_pytest([AC2_CLOSING], seed=CLOSING_SEED, limit=110)

    assert run.plank, f"планка стенда не построена: {run.tail()}"
    assert run.plank[-1][1] >= 1, f"при зерне {CLOSING_SEED} manual = 0: {run.plank}"
    assert run.outcomes.get(AC2_CLOSING) == "passed", run.tail()
    assert run.calls, ("настоящая manual_check.approve_refuses не исполнена за "
                       "прогон — проверку накрыла подмена")
