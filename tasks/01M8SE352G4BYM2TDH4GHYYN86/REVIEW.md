---
task: 01M8SE352G4BYM2TDH4GHYYN86
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: автор тестов дописывает функции в файл тестов модуля

## Фаза A: план
- Таблица покрытия PLAN полна: требования 1–13 → шаги 1–7. Шаги — размера
  MR (по одному модулю на шаг), подход не трогает `fsm_advance.py` и модули
  «только чтение» (подтверждено `--stat`: изменены только 5 файлов кода из
  зон и три долгоживущих файла задачи; карта — сгенерированная).
- «Влияние на систему» совпадает с диффом: новое поведение включается только
  при непустом `guard.module_test_files` (`tests_writing.py` `_module_files`/
  `_task_zones`, `checkpoint.py:421-423`, `runner.py:1589-1592`,
  `preflight.py` `modules = … if repo_context.is_artel(target)`). Откат —
  revert, схема БД не меняется.
- Приложения к защищённым путям (требование 12) — 4 диффа в PLAN, содержание
  соответствует требованию 12 (правило дописывания, фраза о классовом стиле,
  снятие абзаца ADR-0032 с сохранением списка, `zones` точными путями,
  coding-standards/review-checklist, пункт о состоянии модуля). Подаются
  Оператору на гейте мержа.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | файл модуля — только точный путь из `zones`/`zones_extension` через `guard.module_test_files`; парсинг зон одинаков в трёх местах (`mandate._split_zone_paths` ≡ `checkpoint._declared_zones`: деление по запятой, strip) |
| 2 | OK | `guard.appended_test_functions`: порядок — сумма кода вне функций головы → суммы функций головы (BOM/`\r` — причина `long_lived_function_digests`, код вне функций не сравнивается) → без базы все функции → то же для базы с префиксом «база не разбирается» → «код вне … изменён», «удалена»/«изменена», «определён дважды» (`head > max(base, 1)`). Своего разбора нет. Проверено вручную: дубликат нового имени и `coding: latin-1` дают ошибки |
| 3 | OK | `_test_author_own_paths` — база ветки (`diff_base(t["branch"])`), не голова; единый путь для успеха/таймаута/аварии/паузы через `_test_author_checkpoint`; удаление восстанавливается прежним `_role_may_delete` (файла нет на диске → не в `changed_modules`) |
| 4 | OK | `_tests_writing_long_lived_gate`: `M` по файлу модуля — ошибки правила (без проверок требования 5) либо `MODULE_FILE_NO_ADDED`; `A` — проверки файла целиком; прочее — прежний `_diff_entry_error`; подсказка с обоими путями только при непустых `modules` |
| 5 | OK | `function_plank_group` (dedent + `_group_of`), `appended_function_shape_errors` (а)–(е), `appended_function_errors` (группа, форма, признаки по импортам модуля с отбрасыванием строк импорта по смещению, заявка, сетевые адреса); неразбираемый текст — единственная ошибка; `form_findings` по тройке. См. наблюдение 1 |
| 6 | OK | `_tests_writing_code_diff`: ключи-узлы со строками добавленных функций, при ошибках — ключ-путь с текстом головы |
| 7 | OK | `_tests_writing_manifest_gate`: файлы модуля не в перечне файлов, узлы → перечень функций, новый файл модуля → все функции + «<сумма> -  <путь>» в `module_code_manifest_rel`, тем же коммитом; `extra` сухого сбора — ключи словаря |
| 8 | OK | `runner.own_long_lived_test` публичная, `_has_own_long_lived_test` сохранена; зоны только у задачи артели |
| 9 | OK | `preflight._module_files` — те же находки, что выход; тексты покрытия добавляются в трассируемость |
| 10 | OK | `fsm_advance.py` не тронут; имена/подписи закрытых функций сохранены; сторож равенства вызовов guard зелёный (новые guard-вызовы есть в теле гейта и в preflight). См. наблюдение 2 |
| 11 | OK | `test_function_occurrences.__test__ = False` |
| 12 | OK | приложения в PLAN |
| 13 | OK | дифф `tests/` — только три новых файла задачи (1530 строк вставок, 0 удалений); существующие сторожа зелёные |

## Замечания
Блокирующих, major и minor замечаний к разработчику нет.

Наблюдения для Оператора (не замечания: код следует букве SPEC):
1. `scripts/guard.py` `_bound_names` считает связанными в функции и имена
   импорта внутри тела. Поэтому `def test_x(): from orchestrator import
   config; config.ROOT = 1` (или `import os; os.environ["A"] = "1"`) не
   даёт ошибки (д) — проверено вызовом
   `guard.appended_function_shape_errors(...)` → `[]`. Буква требования 5
   (д) («не связанного в самой функции … имя, которому функция присваивает
   значение») это допускает, как и псевдоним `g = guard; g.X = 1`; это тот
   же класс, что принятый риск раздела «Не входит», но обход идиоматичный
   (локальный импорт в тесте — частый приём). Держит пункт приложения к
   `skills/review-checklist.md`; при желании закрыть — отдельная строка
   бэклога (импорт в теле не считать связыванием для (д)).
2. ANSWER-1 просит читать зоны «лениво — только если в диффе есть запись,
   которая может оказаться файлом модуля»; `_tests_writing_long_lived_gate`
   и `_long_lived_refusal` читают их всегда (`_task_zones` с
   `store.db_usable()`/`task_exists`). Наблюдаемая часть указания —
   `tests/test_network_address_gate.py::…test_long_lived_gate_passes_flag_through`
   зелёный без правок — выполнена; последствия у неленивого чтения нет,
   поэтому не замечание.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет.

## Вердикт
approved.

## Проверено исполнением
- `python3 …/artel.py plank-run 01M8SE352G4BYM2TDH4GHYYN86` — отказ «планки
  нет: в зафиксированной планке нет файлов test_*.py»: планка задачи —
  только долгоживущие файлы, прогнаны отдельно.
- `python3 -m pytest -p no:xdist -p no:cacheprovider -q
  tests/test_01m8se352g4bym2tdh4ghyyn86_appended_rule.py
  tests/test_01m8se352g4bym2tdh4ghyyn86_module_checkpoint.py
  tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py` — 120 passed
  (4 мин 37 с).
- `python3 -m pytest -p no:xdist -p no:cacheprovider -q -k
  "passes_flag_through or test_ac9_transition_guard_calls_equal_preflight_and_not_checked
  or test_ac13_python_long_lived_refusals_unchanged or labelled"
  tests/test_network_address_gate.py tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py
  tests/test_01m5aa5ts90rdj2afxb882wtpd_labelled_gates.py` — 30 passed,
  57 subtests passed (сторож равенства вызовов guard, прежние отказы
  правила «только добавление», ANSWER-1).
- `git diff 1d1a4876...HEAD --stat -- tests/` — только три новых файла задачи,
  удалённых/изменённых строк в существующих тестах нет.
- Прямые вызовы guard: дубликат нового имени → `([…test_b], […test_b
  определён дважды])`; голова с `coding: latin-1` → «объявление кодировки
  iso-8859-1: разрешена только utf-8» (значит строгий `decode("utf-8")` в
  гейте после правила без ошибок безопасен); локальный импорт +
  присваивание атрибуту → `[]` (наблюдение 1).

## Предложения системе
- Пакет ревью задачи, чья планка состоит только из долгоживущих файлов,
  предлагает `plank-run`, который отказывает «планки нет» — стоит, чтобы
  `plank-run` гонял и долгоживущие файлы перечня лока (orchestrator
  `plank-run`).
