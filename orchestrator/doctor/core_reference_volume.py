"""Пакет orchestrator/doctor -- объём исходников справочника ядра против
пределов чтения (SPEC 01M8WG2WDARPD4T1A32PAVNYN4, требование 4).

Строка `core-reference-volume:<проект>` — число файлов и объём `.py`
коммита базы клона против `config.CORE_REFERENCE_MAX_FILES` и
`config.CORE_REFERENCE_MAX_SOURCE_BYTES`: ранний сигнал до сбоя сборки
`OVER_LIMITS`. Статусы только `ok`, `warn`, `skip`; уровни `alert` и
`over` заводят алерт `core_reference.volume`.
"""
from orchestrator import doctor

CHECK = "core-reference-volume"
SOURCE = "core_reference.volume"
_LEVEL_TEXT = {
    "ok": "в норме",
    "warn": "предупреждение: при росте справочник перестанет строиться",
    "alert": "тревога: до предела чтения меньше 15 %",
    "over": "сверх предела: справочник не строится и в бриф не идёт",
}
_ALERT_LEVELS = ("alert", "over")


def _alert_message(target: str) -> str:
    # Без чисел и sha: дедуп `raise_alert` держит один открытый алерт на
    # проект, пока Оператор его не подтвердит.
    return (f"справочник ядра проекта {target}: объём исходников у предела "
            f"чтения — строка `{CHECK}:{target}` в `doctor`")


def _share(value: int, limit: int) -> str:
    return f"{value / limit * 100:.1f}"


def check_core_reference_volume(conn, name: str, entry: dict) -> list:
    """Строка `core-reference-volume:<проект>` либо ни одной (справочник
    выключен или запись проектов не прочитана — о ней сообщает другая
    проверка). Сбой git — строка `skip`, исключение наружу не выходит."""
    try:
        if doctor.targets.core_reference(name) is None:
            return []
    except doctor.targets.TargetsError:
        return []
    line = f"{CHECK}:{name}"
    # Через атрибуты модуля в момент вызова: подмена открытых имён
    # `reference_cache` в тестах должна действовать.
    cache = doctor.reference_cache
    base = entry["base"]
    clone = doctor.repo_context.clone_path(name)
    sha, why = cache.branch_commit(clone, base)
    if sha is None:
        return [doctor.Check(line, "skip", f"коммит базы {base} не узнан: {why}")]
    try:
        files, total = cache.source_volume(clone, sha)
    except cache.VolumeUnavailable as exc:
        return [doctor.Check(line, "skip", exc.reason)]
    files_limit = doctor.config.CORE_REFERENCE_MAX_FILES
    bytes_limit = doctor.config.CORE_REFERENCE_MAX_SOURCE_BYTES
    level = cache.source_fill_level(files, total)
    detail = (f"исходники .py коммита базы {sha[:12]}: {total} байт из "
              f"{bytes_limit} ({_share(total, bytes_limit)} %), файлов {files} "
              f"из {files_limit} ({_share(files, files_limit)} %) — "
              f"{_LEVEL_TEXT[level]}")
    if level in _ALERT_LEVELS:
        doctor.alerts.raise_alert(conn, name, "trigger", SOURCE,
                                  _alert_message(name))
    return [doctor.Check(line, "ok" if level == "ok" else "warn", detail)]
