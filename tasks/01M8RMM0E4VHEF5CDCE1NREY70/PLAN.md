---
task: 01M8RMM0E4VHEF5CDCE1NREY70
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: гейт кода вне тестовых функций в общем файле модуля (Т6а-1)

## Подход
- Условие отбора тестовой функции вынесено в `guard._is_test_function`;
  `guard._qualified_test_nodes` отдаёт КАЖДОЕ определение (с повторами), а
  `_collect_qualified_test_functions` теперь `dict(_qualified_test_nodes(tree))`
  — тот же ответ (порядок вставки и «последний одноимённый побеждает»
  совпадают с прежним циклом).
- Сумма `guard.code_outside_tests_digest(bytes)`: разбор `_parse_python_bytes`
  по шагам требования 1 (`tokenize.detect_encoding` → нормализованное имя
  `utf-8`/`utf-8-sig`, иначе «объявление кодировки <имя>: разрешена только
  utf-8» → декодирование целиком → `ast.parse` от байтов; все сбои —
  (None, причина с текстом исключения)); из тела модуля и классов верхнего
  уровня убираются все узлы условия отбора; SHA-256 `ast.dump(...,
  include_attributes=False)`.
- `guard.test_function_occurrences(bytes)` — квалифицированные имена всех
  определений с повторами (для находок (в)–(д)).
- Перечень требования 2: `guard.LONG_LIVED_MODULE_CODE_MANIFEST_NAME` и
  строгий `guard.parse_long_lived_module_code_manifest` (повтор пути — ошибка).
- Новый `orchestrator/advance_gates/module_code.py`: `module_code_manifest`
  (чтение из дерева лока, как `acceptance.long_lived_manifest`),
  `module_code_findings` (область — перечень функций минус перечень файлов;
  перечень файлов не читается — «сверка невозможна: …»; база — `gitcmd.diff_base`,
  наличие файла в базе — перечислением дерева базы), `module_code_gate`
  (находки — `MODULE_CODE_ACTION`, «чинит роль»; (None, причина) —
  `MODULE_CODE_GIT_ACTION`, «чинит Оператор»). Область определяется до
  обращения к кодовой ветке и базе.
- Подключение — одной строкой `_run_gates` в `fsm_advance.in_dev` сразу за
  `_long_lived_manifest_refuses` и до `_capacity_gate_refuses`.

## Шаги
1. guard: условие отбора, сумма, имена с повторами, разбор перечня
   требования 2. Проверка: `tests/test_01m8rmm0e4vhef5cdce1nrey70_outside_digest.py`
   (37 passed), guard-тесты соседних модулей.
2. `module_code.py` + константы в `refusal_classes.py` + вызов в
   `fsm_advance.py`. Проверка:
   `tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py` (41 passed),
   `tests/test_refusal_classes.py`.
3. Регрессия соседей: `test_long_lived_manifest`, `test_long_lived_transitions`,
   `test_01m45fk56dwmnbrka1vwm12h19_in_dev_gates`,
   `test_01m8q3y2vwrmr3qrsp3rkvebe4_*`, `test_fsm_advance_gate_framework`,
   `test_fsm_advance_gate_smoke`, `test_guard_*` (затронутые),
   `test_test_integrity_gate`, `test_invariants` — все зелёные. Карта
   `docs/codebase-map.md` перегенерирована.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1, 2 |
| 3 | 2 |
| 4 | 2 |
| 5 | 2 |
| 6 | 2 (запись перечня не вводится; без строк гейт отвечает `None`) |
| 7 | 1–3 (имена и подписи закрытых функций не менялись; существующие тесты не правились) |
| 8 | тесты — долгоживущие файлы test_author; своих тестов не добавлялось: свойства покрыты ими |

## Влияние на систему
- Новый гейт только на `in_dev -> verifying`; для задач без перечня функций
  Т5 (все прежние и внешние проекты) или без общих файлов он отвечает `None`
  без git-вызовов кодовой ветки (одно лишнее чтение дерева лока при наличии
  лока). Прочие гейты, их порядок и тексты не менялись.
- `_collect_qualified_test_functions` переписан через общий генератор с тем
  же ответом — гейты неослабления, формы, заявки мутации видят прежнее.
- Ничего не ослабляется: гейт только добавляет отказ. Откат — revert
  merge-коммита (новый модуль, вызов, две записи перечня классов).

## Риски
- Сумма зависит от версии Python (`ast.dump`) — принято решением Оператора 1;
  нормализация — в Т6а-2/Т6в.
- Сбор `tests/test_01m45fk56dwmnbrka1vwm12h19_in_dev_gates.py` ПЕРВЫМ файлом
  прогона падает циклическим импортом `checkpoint → fixation → workspace →
  lease → artifact_branch → fixation` — не от этой задачи (тот же сбой у
  `python3 -c "import orchestrator.checkpoint"`, цепочка моих файлов не
  касается); при ином порядке сбора файл зелёный.

## Предложения системе
- `orchestrator/checkpoint.py`: `import orchestrator.checkpoint` первым
  импортом пакета падает циклом через `fixation`/`artifact_branch`
  (значение по умолчанию `fixation.FIXATION_AUTHOR_NAME` в подписи
  `artifact_branch`) — тест, импортирующий checkpoint первым, не собирается
  в одиночном прогоне.
