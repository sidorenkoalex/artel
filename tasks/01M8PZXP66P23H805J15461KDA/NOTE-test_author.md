# Записка test_author

## Выяснено
- Все AC — долгоживущие файлы (SPEC: «Тесты — в новых долгоживущих файлах»); планка acceptance_tests/ пуста, plank-run отвечает «планки нет» — ожидаемо.
- tests/test_01m8pzxp66p23h805j15461kda_backlog_link_rules.py — AC-1, AC-2 (small, чистые функции notes.*).
- tests/test_01m8pzxp66p23h805j15461kda_new_backlog_argv.py — AC-3 (small).
- tests/test_01m8pzxp66p23h805j15461kda_backlog_link_flow.py — AC-4..AC-9 (medium, real_git + клон артели + толкатель).
- Шаг 2 (после ANSWER-1, вариант (а)): пометки escalate AC-6/7/9 сняты; done-часть — через публичную `cleanup.commit_closing(conn, task_id)` на задаче, переведённой в `done` через `store.set_state` (помощник `close_done`). Добавлены: `test_ac6_done_closing_only_holds_closing_record[окно]`, `test_ac9_hold_failure_keeps_done_closing[kind]`; `test_ac7_pending_lists_and_flush_delivers_in_order` и `test_ac9_task_without_link_touches_no_backlog` параметризованы исходом killed/done.
- Done-тесты провалидированы временным стабом (notes/catalog/cleanup; hold в конце `_commit_closing`, `commit_closing = _commit_closing`): 9 passed; стаб откатан `git checkout`. Красная фаза: 39 failed / 1 passed (plain set-state). preflight — все проверки «пройдена».

## Не сработало
- heredoc с `{…'…'}` и `$?` в Bash отклоняются фильтром — стаб правился через Edit.

## Где остановился
- Сдано: эскалаций нет, все AC покрыты тестами.

## Чего не хватило
- —
