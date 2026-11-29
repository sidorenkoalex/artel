# Записка spec_auditor — 01M8MS8D27A5M0VFN8Y2BHMCBR

## Выяснено
- sha SPEC.md = 9e37288d22aefbc06e6fb44f070ec866fe811e3a (git hash-object) — совпадает с миссией.
- Цель полного прогона compose: `_compose_targets` acceptance.py:1514-1522 (subset None → long_lived_dir + --ignore выкладки); вызов из `_compose_report_run` :1913, вердикт :2000-2005; full-run признак — subset None из `_report_subset` :3726.
- `report_suite_result_key` и `report_run` УЖЕ публичны (alias acceptance.py:5113-5114) — SPEC требование 4 говорит о них как о новом имени (неточность, безвредна).
- «Неизвестно» распознаётся `full_suite` по `output.startswith(UNKNOWN_PREFIX)` :4551; ReportRun.text() для UNKNOWN начинается с unknown_line :961 — смена state на UNKNOWN в compose-ветке даёт нужный исход без правки full_suite.
- Существующие тесты не краснеют: compose_run test_ac9 (:1287) — отчёт с тестом в app/tests (classname резолвится в cwd); role_requests test_ac3/ac4 full — test_probe лежит в {app}/tests; test_ac15 (:1677,:1723) сравнивают до/после одного кода.
- Ни один существующий тест не проверяет у compose `-p no:cacheprovider`, запрет плагинов повторов и `--ignore` выкладки.
- ADR-0023: замер 176 с на :1308, не :1292-1294.

## Где остановился
SPEC-AUDIT.md написан, вердикт concerns.

## Чего не хватило
Как в отчёте JUnit compose получаются пути (outcome._junit_location + _root_path) — искал дольше всего.
