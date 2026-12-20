## Выяснено
HEAD 87e066a3e51d2578481d57bd30c68733bdad4183. Реализация: store.record_rounds_alert (2086) открывает BEGIN IMMEDIATE, повторно проверяет отметку, использует прежний open_alert_exists, вставляет сигнал без commit и вызывает штатный journal последней фиксацией. BaseException откатывает транзакцию; rounds.raise_once печатает после успеха. Общие функции и тесты не менялись.

## Не сработало
Нет отказов реализации или прогонов.

## Где остановился
PLAN ready. Закреплённая планка через artel.py plank-run <id> tests/test_rounds.py: 5 passed, код 0. Регрессия tests/test_01m59dp2gv3san54m562cqy42r_rounds.py + tests/test_auto.py: 16 passed, 30 subtests passed, код 0; pytest с timeout=120 и no:cacheprovider. Карта регенерирована, git diff --check чист. Полный набор не запускался. Изменены rounds.py, store.py, docs/codebase-map.md, код не коммитился. Guard PLAN/NOTE: ок (2 файлов), код 0.

## Чего не хватило
Граница commit найдена в store.journal, BEGIN IMMEDIATE — в store.begin_immediate. Закреплённые AC полностью покрывают требуемые новые свойства; дополнительные тесты не нужны.
