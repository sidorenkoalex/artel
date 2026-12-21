## Выяснено
ANSWER-11: вариант Б, answer.py только чтение. HEAD 3aee5e10d458afbd0214bdb052bb09248968172d и main 89adfdbecdccf74f720674857c9c6c6289b8474d совпали с выпиской; show in_dev. Лок 1c972a8bf7cfe5acf93d82cf9b663acc5e287e1f неизменён.

## Не сработало
Обнаружен незакрытый атомарный стык: fsm_advance.review подтверждает history/reviewed_iter до review_iters либо answer_baseline. Авария между ними оставляет частичное событие; повтор уже не свежий. Закреплённый AC-12 моделирует только approved и не наблюдает эти два поля. Статическое доказательство и запрос дополнения через amend-tests — в PLAN, status escalate.

## Где остановился
Добавлен общий отказ store.review_checkpoint_refusal/refuse_review_checkpoint, подключения approve до SHA, advance, run до зоны и перед spawn_agent, auto. 78 проверок правил/свежести/ответа и 111 проверок auto/агентских сбоев/answer/CAS прошли (31 subtest). Первая планка 50 passed / 16 failed; исправлен пропущенный alert=False у auto_stop, повтор: 51 passed / 15 failed (пульт 9.46 s). auto после ожидания ещё советует budget/kill. Не закончены разрешение, стадии, миграция, наблюдаемость, docs и приложение. Самопроверка полного/неполного ответа по ANSWER-11 ещё не выполнена. Тесты не менялись.

## Чего не хватило
Закреплённого аварийного примера совместности history/reviewed_iter с review_iters и answer_baseline для отрицательных вердиктов; имеющиеся AC-12 покрывают approved и возвраты verifying/merge_gate.

Карта обновлена, git diff --check и guard PLAN/NOTE прошли.
