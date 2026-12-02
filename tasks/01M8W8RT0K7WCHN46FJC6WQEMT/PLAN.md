---
task: 01M8W8RT0K7WCHN46FJC6WQEMT
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Гейт «тесты красные до кода» принимает долгоживущий тест критерия раздела «Зелёный с рождения»

## Подход
Правка двух модулей зон задачи, без новых файлов.

- `orchestrator/advance_gates/tests_writing.py`:
  - `_green_list` → публичная `green_list`: построчный разбор раздела —
    номер в начале строки (после «- »/«* »), дальше только номера сразу
    после запятой (`, *AC-<n>`); за номером — конец строки, пробел, тире,
    двоеточие или запятая (регулярки `_GREEN_LINE_HEAD`/`_GREEN_LINE_NEXT`).
  - `_criterion_findings` → публичная `criterion_findings(..., *,
    long_lived_green=False)`: новая ветка — при признаке задачи пульта
    запись не планки (`not cfile.plank`), чей критерий по метке записи в
    `green`, судится `not_passed_kind` (как файл с маркером) с находкой
    `LONG_LIVED_GREEN_NOT_PASSED`. Ветки файла планки — без изменений и
    стоят раньше, поэтому правила планки (AC-4) прежние. Закрытые имена
    не оставлены: внешних пользователей у них нет (`git grep`).
  - `green_long_lived_nodes(files, by_file, green)`: узел
    `<компонент>:<путь>::<имя без [..]>` из `record_location` (без номера
    повтора), порядок первого появления, без повторов.
  - Гейт `_tests_writing_fail_to_pass_gate`: `long_lived_green =
    repo_context.is_artel(target)`; у задачи пульта запись
    `GREEN_LONG_LIVED_COUNTED_ACTION` на раннем выходе «пометка вместо
    теста» («нет») и на выходе без находок (узлы через «; » или «нет»).
    При отказе записи нет — она пишется только после сбора находок.
- `orchestrator/fsm_autogate.py`: `green_birth_stop_reason(conn, task_id)`
  — проход по журналу, вход «state -> tests_writing» сбрасывает
  последнюю деталь; узлы → причина «автогейт: тесты засчитаны зелёным с
  рождения — нужна приёмка с прогоном мутаций: <узлы>» (вина — «не
  установлена»: начала нет в перечнях `models`). Вызов — сразу после
  пробного периода, через `_green_birth_stop(task_id)`, который читает
  БД пульта (`store.db()`), а не `conn` вызывающего — тот же приём, что
  `_plank_rule` того же модуля: существующие юнит-тесты
  `tests/test_fsm_autogate.py` подают `object()` вместо соединения, и
  прямое чтение `conn` уронило 13 их тестов. Импорт `tests_writing` —
  отложенный (цепочка `tests_writing → knowledge_cards → brief → fsm`).

Бюджет SPEC не пересматривается.

## Шаги
1. `tests_writing.py`: `green_list`, `criterion_findings`,
   `green_long_lived_nodes`, константы, запись журнала в гейте.
2. `fsm_autogate.py`: `green_birth_stop_reason`, `_green_birth_stop`,
   проверка после пробного периода.
3. `python3 scripts/codebase_map.py`; прогон долгоживущих тестов задачи,
   планки и тестов затронутых модулей.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 1 |
| 6 | 2 |
| 7 | — (без изменений: `_tests_writing_long_lived_gate` не тронут; держит AC-9 планки) |

Проверки (шаг 3):
- `python3 -m pytest tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py
  tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_advance.py` — 25 passed.
- `artel.py plank-run 01M8W8RT0K7WCHN46FJC6WQEMT` — 2 passed, код 0.
- `tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py`,
  `tests/test_fsm_autogate*.py`, `tests/test_01m3rwa2786hcac8pt3xsbkqt4_autogate.py`,
  `tests/test_model_sets.py`, `tests/test_01m3ychp14179r32sfjvkqb32g_model_sets.py`,
  `tests/test_tests_writing_new_module_dir.py`,
  `tests/test_fsm_advance_tests_writing_*.py`,
  `tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py` — зелёные (после
  перевода чтения журнала автогейта на БД пульта).

## Влияние на систему
- Гейт честного FAIL_TO_PASS у внешних проектов не меняется:
  `long_lived_green` ложен, ветка пропускается (AC-8). У пульта
  ослабления нет: прошедший долгоживущий тест раздела принимается только
  вместе с записью журнала, по которой автогейт приёмки останавливает
  задачу до Оператора (требование 6) — приём без остановки невозможен в
  одном коммите.
- `green_list` строже прежнего (номер пояснения больше не засчитывается):
  это сужает перечень принятых «зелёных», то есть усиливает гейт и для
  файла планки с маркером. Фикстуры существующих тестов пишут «- AC-<n>» —
  принимаются.
- Автогейт: без записи требования 5 перечень условий и деталь перехода
  прежние; новое условие стоит раньше полного набора и только
  останавливает.
- Откат — revert коммита задачи.

## Риски
- `_green_birth_stop` читает журнал своим соединением `store.db()`, а не
  `conn` перехода; в пульте это та же БД `config.DB`, запись гейта
  сделана в прошлом `advance` и закоммичена. БД непригодна — `None`
  (как `workspace.task_target`); в рабочем пульте недостижимо.

## Предложения системе
- `tests/test_fsm_autogate.py` (и `_long_lived`) подают `object()` вместо
  соединения в `_autogate_conditions`: любое новое условие автогейта,
  читающее журнал по `conn`, роняет эти тесты; SPEC такой задачи этого
  не видит («существующие тесты не меняются»). Стоит перевести фикстуру
  на соединение песочницы БД.
