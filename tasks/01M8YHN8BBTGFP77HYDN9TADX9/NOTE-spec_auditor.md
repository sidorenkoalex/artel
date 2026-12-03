## Выяснено
- Факты SPEC о `orchestrator/ci.py:1500-1542`, `:1513-1516`, вызове из `acceptance.py:5472` подтверждены.
- `accepted_full_suite` (ci.py:1435) пару push=skipped + pr=success уже принимает (GREEN с skipped, `_unexecuted_full_suite` видит близнеца) — правки одной `full_suite_publication` хватает для CR-4.
- Существующие тесты (`tests/test_ci_publication_parse.py:97`, стенд `tests/test_01m6trky1a41qszmcxy9tkyxg7_ci_result.py:345-379`) — все проверки completed/success, новое поведение их не ломает.
- Вердикт concerns: (1) «status completed» в SPEC.md:29 расходится с `ci.check_finished` (ci.py:549); (2) часть «завершённые» без AC — мутация `conclusion != "skipped"` проходит все AC; (3) поверхность `full_suite_publication(sha)` прячет список проверок за подменой `ci.gh`; (4) сигнал «приложения PLAN» ложный.

## Не сработало
- `sed -i`, `cat`, `ls` в Bash шага недоступны — правка через Edit, чтение через Read/grep с абсолютными путями.

## Где остановился
- SPEC-AUDIT.md готов (status ready, verdict concerns), guard ок.

## Чего не хватило
- Ничего существенного; дольше всего искал, где правило «проверка завершена» (ci.check_finished, ci.py:549).
