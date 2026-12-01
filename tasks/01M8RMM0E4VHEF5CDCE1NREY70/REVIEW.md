---
task: 01M8RMM0E4VHEF5CDCE1NREY70
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: гейт кода вне тестовых функций в общем файле модуля (Т6а-1)

## Фаза A: план
- Таблица покрытия PLAN закрывает требования 1–8; шаги — три проверяемые единицы (guard → модуль гейта с подключением → регрессия соседей), без микроопераций.
- Подход не противоречит архитектуре: новый модуль в `advance_gates/` по образцу `acceptance.long_lived_manifest`, подключение через существующий `_base._run_gates`, условие отбора вынесено в одну функцию guard (`_is_test_function`), как требует требование 1.
- «Влияние на систему» сходится с diff: 4 файла (module_code.py новый, refusal_classes.py +2 записи, fsm_advance.py +1 вызов, guard.py), плюс перегенерированная карта. Откат — revert merge-коммита, описан.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `guard._parse_python_bytes` проходит шаги по порядку: `tokenize.detect_encoding` → `codecs.lookup(...).name` ∈ {utf-8, utf-8-sig}, иначе «объявление кодировки <имя>: разрешена только utf-8» → `source.decode` целиком → `ast.parse(source)` от байтов; `SyntaxError`/`ValueError`/`LookupError`/`UnicodeDecodeError` превращаются в (None, причина с текстом исключения). Вычитаются все узлы `_is_test_function` из тела модуля и тел классов верхнего уровня, список фильтруется без словаря, поэтому оба одноимённых определения уходят. `_collect_qualified_test_functions` = `dict(_qualified_test_nodes(tree))`: порядок вставки и правило «побеждает последний» те же, что у прежнего цикла. |
| 2 | OK | `parse_long_lived_module_code_manifest`: строгий `fullmatch`, повтор пути — ошибка. `module_code_manifest` читает из дерева `tests_locked_sha` через `ls_tree_files` + `gitcmd.show`; файла нет — `{}`. |
| 3 | OK | Область `_shared_scope` = пути перечня функций минус перечень файлов; перечень файлов не читается → «сверка невозможна: …». Ответ «перечня нет» и пустая область обходятся без обращения к `diff_base` и кодовой ветке. Наличие файла в базе определяется через `ls_tree_files` дерева базы. Ветки (а)–(д) в `_file_findings` повторяют формулировки SPEC, включая условие (д) «>1 и > чем в базе». Находки по путям отсортированы (`shared` сортирован). |
| 4 | OK | Обе константы совпадают с текстами SPEC и стоят в `REFUSAL_CLASSES` с классами «чинит роль» / «чинит Оператор»; подсказка соответствует SPEC; сбой чтения головы ветки и (None, причина) дают `MODULE_CODE_GIT_ACTION`. |
| 5 | OK | `fsm_advance.in_dev`: вызов стоит сразу за `_long_lived_manifest_refuses` и до блока гейта ёмкости; на других переходах гейта нет. |
| 6 | OK | Функции записи перечня нет; без строк и без перечня функций гейт отвечает `None`. |
| 7 | OK | Имена и подписи закрытых функций сохранены; существующие тесты в diff не тронуты (в `tests/` изменений нет вовсе, кроме залоченных файлов задачи). |
| 8 | OK | Тесты — два долгоживущих файла test_author, у каждого теста заявка «Ловит мутацию»; своих тестов разработчик не добавлял, поэтому повтора нет. |

## Замечания
Замечаний blocker/major нет.

Наблюдения (не замечания, в реестр не заносятся):
- `tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py` в последнем прогоне шёл 67 с — выше порога 60 с для долгоживущего файла. Файл залочен (автор тестов), разработчик его не правит; это повод для Оператора решить, держать ли файл одним или делить через `amend-tests`.
- Тексты действий повторены литералами в `module_code.py` и `refusal_classes.py` (`MODULE_CODE_REFUSAL_ACTION`) — тот же приём, что у соседних гейтов (форма тестов). Расхождение ловит `test_ac5_actions_registered_in_refusal_classes`.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m8rmm0e4vhef5cdce1nrey70_outside_digest.py tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py tests/test_refusal_classes.py` — 81 passed, 16 subtests passed (152 с).
- `artel.py plank-run 01M8RMM0E4VHEF5CDCE1NREY70` — «планки нет: нет файлов test_*.py»: разовой планки у задачи нет, все критерии закрыты долгоживущими файлами в `tests/`.
- Временная мутация (возвращена через `git checkout`, `git status` после неё чистый): (1) в `module_code._file_findings` ветка (д) заменена на `elif False` → оба случая `test_ac3_second_def_of_base_function_outside_manifest` красные; (2) в `guard._parse_python_bytes` выключена проверка кодировки не utf-8 → красные `test_ac1_refused_encoding_or_unparsable_bytes[utf-7…]`, `[latin-1]` и `test_ac3_branch_edit_outside_tests_refused[объявление utf-7]`. Сторожа ловят заявленные мутации.
- `python3 scripts/codebase_map.py` → `git diff docs/codebase-map.md` отличается только строкой `built_at_sha`, карта свежа (изменение откачено).
- Точечно прочитаны: `fsm_advance._run_gates` (импорт из `_base`), `gitcmd.diff_base` (merge-base принимает sha головы), `guard.TEST_NAME_SEP = "::"` (разбор идентификатора в `_shared_scope`).

## Предложения системе
- PLAN, раздел «Риски»: `import orchestrator.checkpoint` первым импортом падает на цикле `fixation ↔ artifact_branch` — стоит проверить отдельно, это вне задачи.
