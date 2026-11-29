---
task: 01M70S01R1H22M9EEYC2ATXSNG
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Раннер compose: контейнеры стенда с init — процессы без родителя не копятся

## Подход
Одна точка правки — `_compose_override` (`orchestrator/acceptance.py:1797`):
словарь сервиса после снятия `ports` дополняется `init=True` через
`dict(..., init=True)` — прочие поля сервиса сохраняются, `init: false`
проекта перекрывается на `true`. Метки ставятся как прежде (`_with_labels`).
`COMPOSE_OVERRIDE_RULE` (`:1370`) — версия «3: », в части сервисов `+init`;
остальной текст строки не тронут (его подстроки проверяет
`test_ac10_override_rule_new_version`). Отказы `_compose_config_refusal` не
меняются: `init` им не проверяется.

## Шаги
1. `orchestrator/acceptance.py`: `init: true` каждому сервису в
   `_compose_override`, докстринг дополнен причиной; `COMPOSE_OVERRIDE_RULE`
   → «3: services -ports +labels +init; …». Карта регенерирована
   (`python3 scripts/codebase_map.py`).

Тесты — долгоживущие файлы test_author (зафиксированы, не правились):
`tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py` (AC-1..AC-3),
`tests/test_01m70s01r1h22m9eeyc2atxsng_override_rule.py` (AC-4). Свои тесты
не добавлялись: все свойства SPEC покрыты ими.

Прогон: `python3 -m pytest` этих двух файлов + `test_01m6paj61d4pyap79adrpa6mwv_compose_run.py`,
`test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py`,
`test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py` — 143 passed, 1 skipped.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 (прочие правила не тронуты; AC-3 и тесты ядра зелёные) |
| 4 | долгоживущие файлы test_author |

## Влияние на систему
Смена версии правила меняет ключ итога `suite_result_key` — сохранённые
итоги compose-прогонов до мержа не переиспользуются (так и задумано
комментарием `:1367-1369`). Прогоны `pytest-own`/`pult-pytest` не
затронуты. Гейты, лимиты, тесты не ослабляются. Откат — revert коммита.

## Риски
Проект, сервис которого опирается на собственный PID 1 (например, образ со
своим init-процессом), получит `docker-init` перед ним — для обычных
образов это безвредно; поведение Compose проверит Оператор живым прогоном.

## Предложения системе
- Наборы подключённых проектов в раннере `pytest-own` на машине не страдают
  (PID 1 — системный), но любой другой контейнерный путь запуска тестов
  проекта вне `_compose_override` (если появится) стоит проверить на тот же
  класс «нет init → зомби» — SPEC «Не входит», п. 3.
