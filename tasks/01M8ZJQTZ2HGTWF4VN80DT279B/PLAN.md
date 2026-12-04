---
task: 01M8ZJQTZ2HGTWF4VN80DT279B
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: правило случайного входа для нового долгоживущего файла на выходе из `tests_writing` и в предпроверке

## Подход
Одна функция решения — `tests_writing.new_file_random_input_errors(path,
text)`: зовёт `test_lint.random_input_findings(text, path)` без базы и
форматирует находки строками «`<ключ>: <текст>`» — тем же выражением, что
`test_form.form_findings` (своей копии правила нет). `SyntaxError` — пустой
список (ошибку разбора называет сухой сбор на выходе).

Гейт выхода `_tests_writing_long_lived_gate` получает именованный аргумент
`random_input=False`; в цикле по новым файлам (`files` со статусом `A` —
и файлы по шаблону, и новые файлы модуля) строки правила добавляются сразу
после строки группы файла, до проверок guard. `fsm_advance.tests_writing`
передаёт `test_form.applies(conn, task_id, t)`.

Предпроверка: `_long_lived` получает `random_input` и добавляет строки
правила после строки группы каждого файла (тот же порядок, что гейт);
`cmd_preflight` считает условие по строке задачи без БД —
`repo_context.is_artel(target) and not row["is_canary"]` (то же, что
`test_form.applies`). Список файлов — `long_lived` уже после
`long_lived += new_modules`, так что охвачены оба вида новых файлов.

Существующие тесты: ровно 8 литералов в шести образцах из раздела
«Материалы» SPEC — `random.randrange(1 << 30)` →
`random.Random(20261203).randrange(1 << 30)`; прочие вхождения
(`tests/test_long_lived_step_end_to_end.py:186,218`, `self.seed = …` в
exit_gates/preflight) — код самих тестов, не образцы, не тронуты.

## Шаги
1. `orchestrator/advance_gates/tests_writing.py`: функция
   `new_file_random_input_errors`, импорт `test_lint`, аргумент
   `random_input` гейта и вызов в цикле новых файлов.
2. `orchestrator/fsm_advance.py`: импорт `advance_gates.test_form`, передача
   `random_input=test_form.applies(conn, task_id, t)`.
3. `orchestrator/preflight.py`: `_long_lived(..., random_input)` и условие
   «артель и не канарейка» по `row`.
4. Литералы шести образцов (8 строк) в пяти файлах `tests/`.
5. Карта `docs/codebase-map.md` регенерирована.

## Покрытие требований
| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1, 2 |
| 3 | 3 |
| 4 | 1–3 (правило, `form_gate`, путь `M`, guard, `NOT_CHECKED` не тронуты) |
| 5 | 4 |

Проверка: `python3 -m pytest tests/test_tests_writing.py
tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_exit_gates.py
tests/test_long_lived_step_end_to_end.py
tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py
tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py
tests/test_amend_long_lived.py tests/test_review_long_lived_exclude.py
tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py
tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py tests/test_preflight.py`
— 144 passed, 45 subtests passed. Мутация «аргумент не передан из
`fsm_advance`» (`random_input=False and …`) — красный
`test_ac3_exit_refuses_random_input_in_both_new_file_kinds`, код возвращён.

## Влияние на систему
Выход из `tests_writing` у задач артели (не канарейки) становится строже:
новый долгоживущий файл с незакреплённым зерном отказывается до закрепления
тестов, а не на `in_dev -> verifying`. Второй рубеж (гейт формы на
`in_dev -> verifying` и на гейте слияния) не снят; путь `M`, проверки guard,
`amend-tests`, `scripts/guard.py` не тронуты — ничего не ослаблено. У
внешних проектов и канарейки аргумент ложен — поведение прежнее.
Предпроверка только читает, как раньше. Откат — revert merge-коммита.

## Риски
- Иные тесты набора, подающие на выход из `tests_writing` новый файл с
  `random.randrange` без зерна, кроме перечисленных в SPEC, покраснеют;
  SPEC называет перечень 12 функций — полный набор держит CI/гейт приёмки.

## Предложения системе
- Песочница bash роли отказывает в `sed -i` по номерам строк и в heredoc
  Python (эвристики «expansion»): механическая правка N литералов идёт
  по одному Edit на строку — дорого при правках по перечню адресов.
