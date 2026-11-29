# Записка аналитика

## Выяснено
- ТЗ достаточно; SPEC.md написан, status: ready, guard ок. Вопросов нет.
- Назначенные SPEC публичные имена (orchestrator/acceptance.py):
  `compose_full_suite_refusal(paths, long_lived_dir) -> str` (AC-3),
  константа `COMPOSE_FULL_SUITE_RULE` (AC-5), `report_suite_result_key`
  — публичное имя для нынешней `_report_suite_result_key` (:4315).
- `report_run` и `UNKNOWN_PREFIX` (:897) уже публичные; `COMPOSE_OVERRIDE_RULE` — :1370.
- Цель полного прогона compose: `_compose_targets` :1510, `_compose_pytest_argv` :1541.
- Песочница: `Stand` в tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py:257, `stand` :549;
  `Stand.junit` кладёт тест в `{app}/tests/...` (classname относительно `app`).
- Существующий полный прогон compose `test_ac9_places_pass_task_id_to_project_name`
  (:1287) утверждает только имена проекта — от проверки состава краснеть не должен.

## Не сработало
- Первый прогон guard: сигнал «число модулей» — guard считает все упомянутые
  `orchestrator/*.py`, включая список «Только чтение»; добавлена секция
  оценки объёма с монолитом и «Прогноз диффа: 40 КиБ». Литерал `./` guard
  принял за путь — переписан словами.

## Где остановился
- SPEC сдан.

## Чего не хватило
- Правило подсчёта зон для сигнала деления (scripts/guard.py::_zone_paths) — по всему тексту, не по полю zones.
