---
task: 01M70S01R1H22M9EEYC2ATXSNG
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Раннер compose: контейнеры стенда с init — процессы без родителя не копятся

## Фаза A: план
- Таблица покрытия полна: требования 1–3 — шаг 1 (`orchestrator/acceptance.py`), 4 — долгоживущие файлы test_author.
- Шаг один, размера MR; подход (одна точка правки `_compose_override` + смена версии `COMPOSE_OVERRIDE_RULE`) следует комментарию `orchestrator/acceptance.py:1367-1369` и не конфликтует с архитектурой.
- «Влияние на систему» соответствует diff: изменён только `orchestrator/acceptance.py` (+ регенерированная карта); смена ключа итога заявлена; откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/acceptance.py:1805-1806`: `dict({…без ports}, init=True)` — `init` ставится безусловно каждому сервису, `init: false` проекта перекрывается (ключевой аргумент `dict` побеждает); `service: None` тоже получает `init`. |
| 2 | OK | `orchestrator/acceptance.py:1371`: «3: services -ports +labels +init; …» — номер увеличен, `+init` в части сервисов до первой `;`; прочий текст строки не тронут (подстроки `test_ac10_override_rule_new_version` целы). |
| 3 | OK | Снятие `ports`, `_with_labels`, сети (`internal`, `default`) и `_compose_config_refusal` не менялись; тесты ядра compose зелёные. |
| 4 | OK | Тесты — долгоживущие файлы задачи `tests/test_01m70s01r1h22m9eeyc2atxsng_{compose_init,override_rule}.py`, песочница `stand` файла ядра, канал — подменённый `docker`; у каждого теста «Ловит мутацию: …» с наблюдаемым расхождением; размеры `medium`/`small` совпадают с критериями. Существующие тесты не правились (diff `tests/` пуст). |

## Замечания
Нет.

Наблюдение для Оператора: планки `acceptance_tests/` у задачи нет (`plank-run` — «в источнике нет файлов test_*.py»); все критерии закрыты долгоживущими тестами `tests/`, что по ADR-0018 п. 3 и есть сторож после мержа.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py tests/test_01m70s01r1h22m9eeyc2atxsng_override_rule.py tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py` — 138 passed (124.7 с).
- Временная мутация по заявке AC-2: в `_compose_override` `init=True` заменён на `(service or {}).get("init", True)` (эквивалент `setdefault`) — `test_compose_init.py`: 3 failed (`test_ac2_…[tests|dependency|both]`), 2 passed; код восстановлен `git checkout -- orchestrator/acceptance.py`, рабочая копия чистая.
- `python3 scripts/codebase_map.py` → `git diff docs/codebase-map.md` — расхождение только в строке `built_at_sha`, карта свежа; изменение отменено.
- `artel.py plank-run 01M70S01R1H22M9EEYC2ATXSNG` — отказ «планки нет» (у задачи нет `acceptance_tests/`), pytest не запускался.

## Предложения системе
