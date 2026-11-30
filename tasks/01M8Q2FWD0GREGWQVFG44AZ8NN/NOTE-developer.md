# Записка developer

## Выяснено
- Механизм внесён коммитами 7e228e20f (guard) и c9dea29ea (sandbox): `git show` этих коммитов — точная карта снятия; `_fixture_table` вернулся к виду до 7e228e20f дословно.
- Правило `scope=` вынесено в `scripts/guard.py::_wide_scope_violations` (имя `_shared_state_violations` запрещено AC-5); освобождение базой — через `_statement_owners`, как было.
- Планка вызывает тесты файла правил прямо `fn(**kw)` и подменяет `guard.pytest_style_errors_from_files` атрибутом — тесты обязаны звать guard через модуль.
- Прогнано: планка 13/13; файлы правил, scope_rule, size_rules, mechanism_removed, fixture-тесты, size_rules, snapshot, backlog_rows_check, state_changes — зелёные.

## Не сработало
- Составные shell-команды (`;`, `|` с awk/sed) отклоняются — только одиночные команды и `python3 - <<EOF`.

## Где остановился
Код готов, карта регенерирована, PLAN.md status: ready.

## Чего не хватило
Ничего существенного.
