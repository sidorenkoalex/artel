---
task: 01M8MS8D27A5M0VFN8Y2BHMCBR
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Раннер compose: полный набор — команда записи целиком, без подстановки каталога долгоживущих тестов

## Подход
Одна правка `orchestrator/acceptance.py`:
- `_compose_targets` (`subset is None`): цели полного прогона — пустой
  список; `--ignore` остатка выкладки планки остаётся как был (тот же
  расчёт `ignored`). Подмножество — без изменений.
- Новая публичная `compose_full_suite_refusal(paths, long_lived_dir) -> str`:
  нормализует пути и каталог `posixpath.normpath` (снимает `./` и
  завершающую `/`), признаёт файл каталога по границе `<каталог>/`; ни
  одного — причина с именем каталога.
- `_compose_report_run`: после `outcome.verdict` при `subset is None` и
  вердикте `GREEN` — `long_lived_dir` вне `workdir` либо отказ правила на
  путях отчёта (из `id` записей, `project_profile.parse_test_id`) → вердикт
  `UNKNOWN` с этой причиной (текст «неизвестно» — `unknown_line`, начало
  `UNKNOWN_PREFIX`). Красный, отказ, предел — не трогаются.
- `COMPOSE_FULL_SUITE_RULE` — строка правила; входит в `data["compose"]`
  ключа `_report_suite_result_key` рядом с `rule` (правило перекрытия не
  вытесняется). Публичное имя `report_suite_result_key` уже существует
  (`acceptance.py`, блок публичных псевдонимов).

## Шаги
1. Правка `orchestrator/acceptance.py` по «Подходу» + регенерация карты
   `scripts/codebase_map.py`; прогон долгоживущих файлов задачи и
   существующих тестов compose (`tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py`).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 (`_compose_targets`: пустые цели полного прогона) |
| 2 | 1 (`--ignore`, запрет повторов, cacheprovider, отчёт — прежняя сборка `_compose_pytest_argv`; подмножество не тронуто) |
| 3 | 1 (`compose_full_suite_refusal` + подключение в `_compose_report_run`) |
| 4 | 1 (`COMPOSE_FULL_SUITE_RULE` в ключе `compose`) |
| 5 | 1 (правка только в ветках `compose`; `pytest-own`/прочие не затронуты) |

## Влияние на систему
Меняется только полный прогон раннера `compose`: состав набора теперь
определяет команда записи; защиту «без тестов `long_lived_dir` зелёным не
бывает» несёт проверка состава вместо цели — гейт не ослаблен, наоборот,
отчёт без тестов при коде 0 у `compose` больше не зелёный. Итоги,
сохранённые прежним правилом, не переиспользуются (новый признак в ключе).
Ключи прочих раннеров неизменны. Откат — revert коммита задачи.

Проверено в шаге: `tests/test_01m8ms8d27a5m0vfn8y2bhmcbr_compose_full_suite.py`,
`..._compose_full_suite_rule.py`, `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py`
— 109 passed; прочие файлы tests/ со словом compose — 150 passed, 5 subtest
падений только в `tests/test_01m56kcvctw5bv9twth54tw9q9_own_run_path.py`
место `two_sided._run_side` («pytest не позван») — ветка `pytest-own`
(`own_cwd`/`place_command`), которую дифф не трогает; сверка на базе в шаге
роли недоступна (подмена файла требует подтверждения) — пусть решит CI.

## Риски
- Проект, у которого команда записи без целей собирает не те тесты
  (например `testpaths` не задан и рабочий каталог шире набора), — это
  сверка Оператора до перевода главной копии (SPEC «Не входит»).

## Предложения системе
