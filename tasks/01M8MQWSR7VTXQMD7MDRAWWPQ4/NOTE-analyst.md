# Записка analyst — 01M8MQWSR7VTXQMD7MDRAWWPQ4

## Выяснено
- ТЗ достаточно — SPEC.md написан, status: ready, guard ок. 8 AC (из ТЗ дословно), зоны: orchestrator/acceptance.py, orchestrator/stack.py, tests/; budget_usd 40 (рамка ТЗ и класс «до 10 AC / до 4 файлов»).
- Публичное имя `place_env` уже есть: `orchestrator/acceptance.py:5111` (`place_env = _place_env`); узел `_pytest_env` — :74, `_place_env` — :149; места вызова — :2700, :2864, :2993, :3388, :3905, :3927, :3982; two_sided.py:304 зовёт `acceptance.place_env(profile)`.
- Реестр секретов: `orchestrator/targets.py:1951` `secret_env_names()` (провайдеры + FORGE_SECRET_ENV_NAMES).
- Имя функции правила в SPEC выбрано аналитиком: `orchestrator.stack.is_secret_env_name(name) -> bool` (ТЗ имени не давало); имя константы и функции очистки оставлены разработчику.

## Не сработало
- Первый прогон guard: сигнал «число модулей» — guard считает все пути `orchestrator/*.py` в тексте, включая модули только для чтения. Добавлена секция «Оценка объёма и деление» с прогнозом 60 КиБ и материалом для монолита (решение — Оператору на гейте).

## Где остановился
- SPEC сдан. Ждёт аудита/гейта SPEC; Оператору надо вписать строку «монолит принят …» либо выбрать нарезку.

## Чего не хватило
- Правило подсчёта сигнала зон (`scripts/guard.py::_zone_paths`, считает по всему тексту) нашёл только по отказу guard.
