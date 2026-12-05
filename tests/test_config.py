"""Тесты постоянных значений `orchestrator/config.py`: подсказки
остановки `auto`, которые Оператор копирует в командную строку.

Группа: долгоживущий

Красен до реализации: подсказка `AUTO_STOP_ZONE_WAIT` предлагает `artel.py zone-release <id>` без `--reason "<основание>"` — утверждение о подстроке падает провалом проверки.
"""
from orchestrator import config


def test_ac8_zone_wait_stop_hint_offers_zone_release_with_reason():
    """Подсказка остановки `auto` на ожидании зоны, подставленная для
    задачи, предлагает `zone-release` этой задачи вместе с основанием.

    Ловит мутацию: подсказка ожидания зоны предлагает команду без
    основания (`artel.py zone-release {id}; …`) — подстроки с `--reason`
    в тексте нет.
    """
    # Два id: второй ловит id, зашитый в подсказку вместо `{id}`.
    for task_id in ("T001", "T777"):
        hint = config.AUTO_STOP_ZONE_WAIT[1].format(id=task_id)
        assert (f'artel.py zone-release {task_id} --reason "<основание>"'
                in hint), hint


def test_ac5_lease_heartbeat_period_is_300():
    """Период метки живости блокировки задачи — 300 секунд.

    Группа: долгоживущий

    Ловит мутацию: значение `LEASE_HEARTBEAT_PERIOD_SEC` не 300 (мутация
    приёмки — 301) — равенство не выполняется.
    """
    assert config.LEASE_HEARTBEAT_PERIOD_SEC == 300
