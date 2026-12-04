---
task: 01M8ZJQTZ2HGTWF4VN80DT279B
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: правило случайного входа и для нового долгоживущего файла на выходе из `tests_writing` и в предпроверке

## Фаза A — план
- Таблица покрытия PLAN полна: требования 1–5 → шаги 1–4; шаг 5 — карта.
- Шаги размера MR, подход не расходится с архитектурой: одна функция решения
  (`new_file_random_input_errors`) зовётся и гейтом выхода, и предпроверкой.
  Своей копии правила нет — только вызов `test_lint.random_input_findings`.
- «Влияние на систему» совпадает с diff: 3 файла кода, 5 файлов тестов с
  правкой литералов (8 строк), новый `tests/test_tests_writing.py`, карта.
  Вне зон ничего не тронуто; откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/advance_gates/tests_writing.py:662` — вызов правила без базы, формат `f"{key}: {finding}"` в порядке словаря; `SyntaxError` → `[]`. Строки равны строкам `form_findings` с `RANDOM_INPUT` (AC-1 зелёный). |
| 2 | OK | Аргумент `random_input: bool = False` (`tests_writing.py:680`); вызов в цикле `for path in sorted(files)` по всем `A` (и по шаблону, и новые файлы модуля — ранний `continue` на `:712–713` стоит в первом цикле, во второй они входят через `files`), после строки группы и до `long_lived_errors_from_files` (`:761–765`). `fsm_advance.py:643` передаёт `test_form.applies(conn, task_id, t)`. Отказ — прежний `LONG_LIVED_ACTION`. |
| 3 | OK | `preflight.py:349` — `repo_context.is_artel(target) and not row["is_canary"]`; `target` взят из той же строки с тем же дефолтом `config.DEFAULT_TARGET`, что у `store.task_target` → условие равно `test_form.applies`. Вызов на `long_lived` после `long_lived += new_modules` (`:319`), значит оба вида новых файлов. Отказ пункта → код 1. |
| 4 | OK | `test_lint`, `test_form`, `form_gate`, путь `M`, guard, `scripts/guard.py`, `amend-tests`, `NOT_CHECKED` — без изменений (diff их не содержит). У внешнего проекта и канарейки аргумент ложен. |
| 5 | OK | Ровно 8 литералов в шести образцах из «Материалов» (адреса совпадают); утверждения, состав образцов и функции не тронуты; прочие `random.randrange` в коде тестов (`self.seed`, `test_long_lived_step_end_to_end.py:186,218`) не тронуты. |

Тесты: `tests/test_tests_writing.py` (8 функций, автор тестов, коммит 96691c5;
разработчик файл не менял — `git diff --stat 96691c5 3c74d8d` его не содержит).
Каждая функция — с «Ловит мутацию», заявки наблюдаемы (отказ/отсутствие строк
`RANDOM_INPUT`, код выхода). Контроли канарейки и внешнего проекта с профилем
артели (`as_external`) доказывают исполнение пункта находкой файла без строки
группы — как требуют AC-3/AC-4. Группа «долгоживущий» — свойство кода, верно.
Сужения данных под неизменными утверждениями нет: правка литерала —
правка входа (требование 5), ожидания тех же тестов прежние.

## Замечания
- minor — `orchestrator/fsm_advance.py:46` — рядом уже есть
  `from .advance_gates.test_form import form_gate`; новый
  `from .advance_gates import test_form` можно было слить в одну форму
  импорта. Поведения не меняет, замечание вкуса, в реестр не заводится.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Блокирующих и major-записей нет; minor выше — вкусовое, без записи в реестр.

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8ZJQTZ2HGTWF4VN80DT279B` — «планки нет: в
  источнике нет файлов test_*.py; pytest не запускался» (тесты задачи —
  долгоживущие, в `tests/test_tests_writing.py`).
- `python3 -m pytest -q -p no:cacheprovider tests/test_tests_writing.py
  tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_exit_gates.py
  tests/test_long_lived_step_end_to_end.py
  tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py
  tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py
  tests/test_amend_long_lived.py tests/test_review_long_lived_exclude.py
  tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py
  tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py tests/test_preflight.py`
  — 144 passed, 45 subtests passed (452 с).
- Временная мутация `preflight.py:349` → `random_input = not row["is_canary"]`
  (правило у внешнего проекта): `test_ac4_external_project_preflight_has_no_random_rule`
  красный; код возвращён.
- Временная мутация `tests_writing.py:763` → `if random_input and path in modules:`
  (правило только для новых файлов модуля): `test_ac3_exit_refuses_random_input_in_both_new_file_kinds`
  красный; код возвращён, `tests/test_tests_writing.py` — 8 passed,
  `git status` чистый.
- `python3 scripts/codebase_map.py` — расхождение с закоммиченной картой
  только в строке `built_at_sha` (карта свежа); регенерация откатена.

## Предложения системе
- `orchestrator/role_prompt.py` / review-checklist: у задачи без планки
  (все критерии в `tests/`) миссия ревьювера всё равно предлагает
  `plank-run` как «прогон планки» — стоит в пакете помечать «планки нет,
  критерии в tests/<файл>», чтобы ревьювер не тратил вызов.
