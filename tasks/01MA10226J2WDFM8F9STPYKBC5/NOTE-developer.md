## Выяснено
PLAN ready. Реализованы spec_zone_decision/spec_zone_refusal_event, общий узел fsm._spec_entry_refuses для пяти стадий, JSON detail v1 и классы auto. SHA проверяется прежде A2; legitimize и снятие без ANSWER пишутся после A2. Только три адаптации по ANSWER-3, остальные тесты/фикстуры и закреплённая планка неизменны. Карта обновлена, guard PLAN и diff --check прошли.

## Не сработало
Исправлены: класс отказа после смены ошибочного защищённого пути; совместимость schema_1 без зон; подготовка двух адаптаций без записи state -> spec_audit.
Четыре проверки поставки ждут автосохранения: AC-12 не видит PLAN в ссылке; AC-15–17 не видят рабочий diff в HEAD. AST-сверка границ методов прошла. git add: index.lock Operation not permitted, поэтому код коммитит пульт. Планка и _pult не подменялись.

## Где остановился
144 малых passed; вместе с refusal_classes — 147 passed/16 subtests. Два модуля аудита: 35 passed и два исправленных падения; повтор трёх адаптаций — 3 passed/4 subtests. Прежний --note — 1 passed. Фиксация и пути гейта — 28 passed. Планка: commands 11 passed; fresh_inputs 25 passed/1 ждёт PLAN; auto 6 passed; legacy 1 passed; adaptations 3 ждут коммита. Мутации подтвердили все три адаптации: обход A2, потеря пути/категории, отсутствие record_entry. Все подмены в памяти сняты. Полный tests/ не запускался.

## Чего не хватило
_pult.artifact_text/branch_diff не видят первый PLAN и рабочий diff до автокоммита конца шага. После него нужны штатные plank-run test_fresh_inputs.py и test_adaptations.py. Подробности и команды в PLAN.
