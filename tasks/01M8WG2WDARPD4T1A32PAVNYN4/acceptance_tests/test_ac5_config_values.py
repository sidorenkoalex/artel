"""Значения пределов и долей справочника ядра в `config` после правки.

Группа: разовый
Красен до реализации: функции `reference_cache.source_fill_level` и констант `CORE_REFERENCE_SOURCE_WARN_RATIO`/`CORE_REFERENCE_SOURCE_ALERT_RATIO` ещё нет — первая проверка теста `assert hasattr(...)` падает провалом проверки.
"""
from orchestrator import config, reference_cache


def test_ac5_limits_kept_and_ratios_added():
    """Пределы справочника прежние, доли 0.75 и 0.85 объявлены.

    Ловит мутацию: предел ослаблен вместо сигнала (поднят
    `CORE_REFERENCE_MAX_SOURCE_BYTES`, `CORE_REFERENCE_MAX_FILES` или
    `CORE_REFERENCE_MAX_BYTES`), либо доли порогов заданы иными значениями.
    """
    assert hasattr(reference_cache, "source_fill_level"), "функции ещё нет"
    assert config.CORE_REFERENCE_MAX_FILES == 2000
    assert config.CORE_REFERENCE_MAX_SOURCE_BYTES == 32 * 1024 * 1024
    assert config.CORE_REFERENCE_MAX_BYTES == 16_384
    assert getattr(config, "CORE_REFERENCE_SOURCE_WARN_RATIO", None) == 0.75
    assert getattr(config, "CORE_REFERENCE_SOURCE_ALERT_RATIO", None) == 0.85
