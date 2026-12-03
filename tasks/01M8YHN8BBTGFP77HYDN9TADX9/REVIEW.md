---
task: 01M8YHN8BBTGFP77HYDN9TADX9
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: публикация полного набора CI читается у исполненной проверки

## Фаза A: план
- Покрытие: требования 1 и 2 SPEC — оба на шаге 1; таблица полна.
- Шаг один, по размеру как MR (правка одной функции и регенерация карты),
  проверка названа: тесты файла задачи.
- С архитектурой не спорит: завершённость берётся из единого правила
  `check_finished` (`orchestrator/ci.py:549`), своего правила не заведено.
- «Влияние на систему» сходится с diff: тронуты только
  `orchestrator/ci.py::full_suite_publication` (отбор, текст отказа,
  docstring) и дописанные тесты в `tests/test_ci_publication_parse.py`.
  Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/ci.py:1520-1522`: отбор `name == FULL_SUITE_JOB and check_finished(run)[0] and conclusion != "skipped"`; аннотации запрашиваются по `suite[0]["id"]`, то есть у единственной исполненной; отказ «исполненных проверок «…» у коммита N, ждётся одна» (`:1523-1525`); docstring описывает отбор (`:1507-1514`). |
| 2 | OK | `parse_publication`, `PUBLICATION_TITLE`, `accepted_full_suite`, разбор аннотаций и `acceptance.py` не тронуты: в diff только тело отбора и docstring. |
| AC-1 | OK | `test_ac1_skipped_check_ignored_publication_read_from_executed`: пропущенная стоит первой, id разные, аннотация есть только у исполненной. |
| AC-2 | OK | `test_ac2_two_executed_checks_refuse_by_executed_count`, параметры (success, success) и (failure, success); проверяет «исполненных», «2» и что аннотации не запрашивались. |
| AC-3 | OK | `test_ac3_only_skipped_check_refuses_with_zero_executed`: подмена отдаёт публикацию на любой запрос аннотаций, значит отказ может прийти только от отбора. |
| AC-4 | OK | `test_ac4_running_check_not_executed_finished_against_status_is`, случаи (а) и (б) — как в SPEC, долгоживущий, в `tests/`. |

Тесты: в diff `tests/` только дописанные функции, прежние утверждения файла
не тронуты. Прежний `test_two_full_suite_checks_refuse_publication`
проверяет непустой однострочный отказ и что аннотации не запрашивались — при
новом тексте он остаётся верным (17 passed). У каждого нового теста есть
`Группа: долгоживущий`; это свойство кода, так что группа верная. Заявки
`Ловит мутацию` называют наблюдаемое расхождение. Все они проверены
временной мутацией — см. ниже. Модульного состояния тесты не меняют:
подмена идёт через `mock.patch.object` в контексте. Других потребителей
прежнего текста отказа «проверок «…» у коммита» нет: grep по
`orchestrator/`, `tests/` и `docs/adr/` находит только новую строку
`ci.py:1524`.

Безопасность и целостность: правок `.github/`, `gates.yaml`, `skills/`,
`templates/` нет. Ни один гейт и ни один тест не ослаблен. Отбор стал
строже к идущим проверкам — это требование SPEC (AC-4а).

## Замечания

Нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_ci_publication_parse.py -p no:cacheprovider -q` — 17 passed.
- `artel.py plank-run 01M8YHN8BBTGFP77HYDN9TADX9` отказал: «планки нет — в
  refs/artifacts нет test_*.py». Критерии AC-1…AC-4 у задачи покрыты
  долгоживущими тестами в `tests/`.
- Временные мутации `orchestrator/ci.py::full_suite_publication`. После
  каждой гонялся `pytest tests/test_ci_publication_parse.py -k ac`, затем
  код возвращался на место; `git status` после прогона чистый.
  - Пропущенная учитывается (убран фильтр `skipped`) — 4 failed (AC-1, AC-3, AC-4а, AC-4б).
  - Без проверки завершённости (только `!= "skipped"`) — 1 failed (AC-4а).
  - Отбор по `conclusion == "success"` — 1 failed (AC-2б, failure+success).
  - Завершённость по одному `status == "completed"` — 1 failed (AC-4б).
  - Аннотации читаются у первой проверки `FULL_SUITE_JOB` — 2 failed (AC-1, AC-4б).
- `python3 scripts/codebase_map.py` — карта отличается от закоммиченной
  только строкой `built_at_sha`, то есть она свежая. Регенерацию я откатил:
  `git checkout -- docs/codebase-map.md`.

## Предложения системе
- `.artel/home` / оболочка Bash роли: heredoc с `{r.get('name')...}` внутри
  отклоняется проверкой «brace with quote character». Скрипт временной
  мутации пришлось писать файлом в каталог документов и потом убирать
  `task-rm`. Можно положить в пульт штатную команду «временная мутация»
  (замена строки, прогон названных файлов, возврат), чтобы ревьювер не
  писал такой скрипт руками в каждой задаче.
