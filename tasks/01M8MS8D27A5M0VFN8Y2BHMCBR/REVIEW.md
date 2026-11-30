---
task: 01M8MS8D27A5M0VFN8Y2BHMCBR
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Раннер compose: полный набор — команда записи целиком, без подстановки каталога долгоживущих тестов

## Фаза A: план
- Таблица покрытия полна (требования 1–5 → шаг 1); один шаг размера MR оправдан — правка одного модуля, атомарность обоснована в SPEC.
- Подход не конфликтует с архитектурой: решение правила — в публичной функции `compose_full_suite_refusal` (поверхность AC-3), подключение — в `_compose_report_run`, ключ — тем же приёмом, что `COMPOSE_OVERRIDE_RULE`.
- «Влияние на систему» соответствует диффу: изменён только `orchestrator/acceptance.py` (+ карта); ключи прочих раннеров не тронуты.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/acceptance.py:1532` — `args = []` при `subset is None`; цель `long_lived_dir` снята, иных целей не добавлено. |
| 2 | OK | Расчёт `--ignore` выкладки сохранён (`:1533-1535`), сборка `_compose_pytest_argv` прежняя; ветка подмножества не тронута. AC-1 проверяет `-p no:cacheprovider` и `NO_RERUN_PLUGINS_ARGS`, AC-2 — цель подмножества. |
| 3 | OK | `compose_full_suite_refusal` (`:1558`) — нормализация `posixpath.normpath`, граница каталога `base + "/"`; `_compose_full_suite_check` (`:1572`) — безусловный исход по записи при `long_lived_dir` вне `workdir` (указание Оператора п.1), иначе правило по путям отчёта. Подключено только при `subset is None` и `state == GREEN` (`:2054`) — красный/отказ/предел не трогаются. Пути берутся из id записей (`parse_test_id(...)[1]`), которые `reporters/outcome.py:_Ids` строит от корня дерева через `_root_path(workdir, rel)` — согласовано с контрактом функции «пути от корня дерева». |
| 4 | OK | `"full_suite": COMPOSE_FULL_SUITE_RULE` добавлен рядом с `"rule"` (`:4402-4403`) только в ветке `_compose(profile) is not None`. `report_suite_result_key` уже публичен (указание Оператора п.4). |
| 5 | OK | Проверка состава живёт только в `_compose_report_run`; `pytest-own` и прочие не затронуты (AC-4 (е), AC-5). Новых полей/команд/состояний нет; тексты существующих исходов не менялись. |

Указание Оператора на гейте SPEC, пп. 1–3, сверены по долгоживущему файлу задачи: п.1 — `test_ac4_long_lived_dir_outside_workdir_unknown_even_if_report_hits_it`; п.2 — `test_ac1_…` проверяет `-p no:cacheprovider` и (у компонента) `NO_RERUN_PLUGINS_ARGS`, заявка «полный прогон собирается отдельной веткой без запрета плагинов повторов» на месте; п.3 — `test_ac4_pytest_own_report_not_checked_for_composition` утверждает `green is True` литералом. Расхождений нет.

Тесты: каждый метод несёт «Ловит мутацию» с наблюдаемым расхождением; группы — «долгоживущий», свойства кода (верно). Существующие тесты `tests/` в диффе не менялись. Ветка под литералы планки в коде отсутствует — правило общее.

## Замечания

Замечаний blocker/major/minor нет.

Наблюдение (не замечание): PLAN сообщает 5 subtest-падений в `tests/test_01m56kcvctw5bv9twth54tw9q9_own_run_path.py` (ветка `pytest-own`, дифф её не трогает); CI коммита 69a8fb3f зелёный по 16 проверкам — значит, падения средовые для шага роли, не регрессия задачи.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m8ms8d27a5m0vfn8y2bhmcbr_compose_full_suite.py tests/test_01m8ms8d27a5m0vfn8y2bhmcbr_compose_full_suite_rule.py tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py` — 109 passed за 69.7 с.
- `artel.py plank-run 01M8MS8D27A5M0VFN8Y2BHMCBR` — отказ «планки нет: в источнике нет файлов test_*.py»: тесты задачи — долгоживущие в `tests/` (прогнаны выше).
- Временная мутация (снять `subset is None` в `_compose_report_run` и проверку «вне workdir») не выполнена: запись в файл кода в шаге потребовала подтверждения. Чувствительность сверена чтением: (д) требует зелёного итога подмножества при отчёте вне каталога, тест «вне workdir» — путь отчёта `../<каталог>/…`, который правило путей пропустило бы; AC-5 сверяет ключ с литералом кода базы.
- Чтение `orchestrator/project_profile.py::parse_test_id` и `orchestrator/reporters/outcome.py::_Ids` — подтвердить, что путь из id записи — от корня дерева (контракт `compose_full_suite_refusal`).

## Предложения системе
- `plank-run` у задачи, вся планка которой — долгоживущие файлы в `tests/`, отвечает отказом «планки нет»; бриф ревьювера всё равно предписывает гонять планку им — стоит либо гонять перечень лока, либо не предписывать (`orchestrator/role_prompt.py`).
