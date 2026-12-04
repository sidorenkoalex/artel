---
task: 01M91E22GDC4A4RSP6XP64MVA6
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: откат пина без аргумента — только среди предков пина; циклы на откаченном коде

## Подход
Образец — `canary.merges_since_last_green_run`: отбор по истории над
`store.green_canary_runs`. В `orchestrator/pin.py` новая публичная
`latest_green_ancestor_run(conn, pin_sha)`: перебор строк от свежих к
старым, пропуск пустого/`NULL` `main_sha` без git, совпадение с пином по
префиксу (`_already_at_run_sha`) — без git, иначе `gitcmd.is_ancestor(main_sha,
pin_sha)`. `cmd_pin_to(None)` берёт цель из неё; `None` — отказ через
`_refuse_rollback` с фразой «нет зелёного прогона канарейки среди предков
пина», sha пина[:8] и подсказкой `pin --to <sha>`. Строка самого пина —
прежний отказ «пин уже на sha последнего зелёного прогона».

После успешного `reset` и записи «pin откатан» — `_report_stale_cycles`
с моментом, взятым сразу после `reset`; общая функция получает параметр
заголовка (`[pin-update]` по умолчанию, `[pin]` у отката) и текст сдвига.

`doctor/stale_cycles.check_stale_cycles` — запрос `action IN ('pin
обновлён', 'pin откатан')`, порядок по `id`; текст «ok» называет обе записи.
Докстринги обоих модулей приводятся к новому поведению.

Тесты: долгоживущие тесты задачи (AC-1…AC-5) уже в `tests/test_pin.py` и
`tests/test_pin_update_stale_cycles.py` — их не правлю; своих не
добавляю: все свойства SPEC покрыты ими.

## Шаги
1. `orchestrator/pin.py`: `latest_green_ancestor_run`, ветка без
   аргумента в `cmd_pin_to`, перечень циклов после отката, параметр
   заголовка `_report_stale_cycles`, докстринг модуля.
2. `orchestrator/doctor/stale_cycles.py`: запрос по двум действиям, текст
   «ok», докстринг модуля.
3. Регенерация `docs/codebase-map.md`, прогон `tests/test_pin.py`,
   `tests/test_pin_update_stale_cycles.py` и соседних тестов stale-cycles.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 1 |
| 6 | 2 |
| 7 | 1, 2 |
| 8 | 3 |

## Влияние на систему
`pin --to` без аргумента становится строже: цель только среди предков пина
— откат больше не может сдвинуть пин вперёд в обход сверки CI и
`merge --ff-only` (`pin-update`). Ветка с явным sha, отсутствие
fetch/push/CI у отката, вывод и журнал `pin-update` не меняются.
`doctor` теперь видит и момент отката — проверка становится полнее, текст
предупреждения прежний. Гейты, лимиты и тесты не ослабляются. Откат —
revert коммита задачи.

## Риски
- `store.latest_green_canary_run` остаётся без вызывающих в коде — удаление
  вне задачи (SPEC «Не входит»).

## Предложения системе
