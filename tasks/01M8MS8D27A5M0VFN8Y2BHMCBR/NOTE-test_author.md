# Записка test_author — 01M8MS8D27A5M0VFN8Y2BHMCBR

## Выяснено
- Все AC — в долгоживущих файлах tests/ (SPEC: «тесты — в новых долгоживущих файлах»):
  `tests/test_01m8ms8d27a5m0vfn8y2bhmcbr_compose_full_suite.py` (средний: AC-1, AC-2, AC-4, AC-5, фикстура `stand`
  импортом из compose_run) и `tests/test_01m8ms8d27a5m0vfn8y2bhmcbr_compose_full_suite_rule.py` (малый: AC-3).
- Отчёт сценария — testcase с атрибутом `file` (путь от workdir); путь от корня = normpath(workdir/file) (`outcome._root_path`).
- Случай указания Оператора п.1 (lld вне workdir): возможен только у записи `components` с `plank_layout`
  внутри workdir (у `test_profile` targets отказывает — `_check_compose`).
- pytest-own (AC-4 е): абсолютный путь в `command` запрещён targets — учебная программа лежит в workdir дерева.
- BASE_KEY AC-5 снят на коде базы: cd9ff839…4dff (fixed_profile, FIXED_TREE=пустое дерево, base=True).

## Где остановился
Шаг завершён. На базе: 30 красных / 7 зелёных, причины — цель lld в argv, «неизвестно» нет, нет функции/константы.
Стаб (args=[] у полного прогона, проверка состава после verdict только при subset None и GREEN, lld вне workdir → UNKNOWN,
"full": COMPOSE_FULL_SUITE_RULE в data["compose"]) — 37/37 зелёные; существующий compose_run на стабе — 72/72. Стаб откачен.
preflight — все проверки пройдены. plank-run отказывает «планки нет» — ожидаемо: acceptance_tests/ пуст, всё в tests/.

## Чего не хватило
Как пути отчёта JUnit `compose` становятся путями от корня — `orchestrator/reporters/outcome.py::_junit_location`.
