---
task: 01M8Q2FWD0GREGWQVFG44AZ8NN
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Снять механизм общей фикстуры shared_readonly, сохранив помощник отпечатка и правила размера

## Подход
Снятие кода, внесённого коммитами 7e228e20f (`scripts/guard.py`) и
c9dea29ea (`tests/sandbox.py`), по их диффам как карте: удаляется ровно
механизм общей фикстуры, правило `scope=` и правила размера остаются.
Новый тест требования 1 (`tests/test_01m8q2fwd0gregwqvfg44az8nn_state_changes.py`)
уже написан test_author и зелёный — удаление старых файлов идёт после него
(мандат ANSWER-1, п. 1).

Правило `scope=` переезжает из `_shared_state_violations` в новую функцию
`_wide_scope_violations` (имя `_shared_state_violations` AC-5 запрещает) с
текстом «фикстура уровня <scope> запрещена — только уровня функции»;
освобождение залоченной базой `lint_base` — прежним путём
(`_statement_owners` + общий цикл `pytest_style_errors_from_files`).

## Шаги
1. `scripts/guard.py`: удалены `_Fixture.shared`, константы
   `SANDBOX_IMPORT_MODULE`/`SHARED_READONLY_NAME`/`FIXTURES_IMPORT_MODULE`/
   `FIXTURES_SANDBOX_NAME`, `_imported_names`, `_SharedFixture`,
   `_shared_readonly_calls`; `_fixture_table` возвращён к виду до 7e228e20f;
   `fixture.shared` в `_FixtureScope.records`; часть общей фикстуры в
   `_changed_fixture_names`; `_StyleViolation.statements` и освобождение по
   нему; `SHARED_ADR`, `STYLE_OTHER_SHARED_CALL`, `STYLE_BUILD_NOT_LOCAL`,
   `STYLE_SECOND_SHARED`, `STYLE_OTHER_SANDBOXES`, `COMMON_SANDBOX_FIXTURES`,
   `SANDBOX_ROOT_CLASSES`, `_sandbox_class_names`, `_SandboxRefs`;
   `build`/`shared`/`sandbox_names` в `_style_violations`;
   `_shared_state_violations` → `_wide_scope_violations` (только `scope=`);
   параметр `sandbox_sources` у `pytest_style_errors_from_files` и его
   передача из `long_lived_errors_from_files`, комментарий и фраза строки
   документации. `_FixtureScope.shared`, `PLANK_LABEL_RE`,
   `_size_rules_apply`, `sandbox_sources_from_dir`, `sandbox_sources` у
   `long_lived_errors_from_files` не тронуты.
2. `tests/sandbox.py`: удалены `SharedReadonly`, `SharedStateError`,
   `_kill_processes`, `_SharedModuleState`, `shared_readonly`, импорты
   `signal` и `pytest`; ссылки на ADR-0032 п. 4 в заголовке раздела и
   строке документации `shared_state_snapshot` убраны. Помощники отпечатка
   не тронуты.
3. Удалены `tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py`,
   `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_construct_failure.py`,
   `tests/test_guard_shared_readonly_rules.py`.
4. `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`: удалены
   тесты AC-2…AC-4 и их помощники/константы (`SCOPE_ADR`, `OTHER_CALL`,
   `BUILD_NOT_LOCAL`, `ASSERT_IN_FIXTURE`, `OTHER_SANDBOXES`,
   `SECOND_SHARED`, `IMPORT_FORMS`, `Shared`, `indent`, `RELEVANT`,
   `relevant`, `fixture_variant`, `change_for`, `root_sources`,
   `sandbox_module`, `other_sandbox_errors`, `TAKES_TMP_ROOT`,
   `file_fixture_chain`, `SANDBOX_USES`, 7 пар механизма), импорт `config`;
   три теста AC-1 ищут полную строку нового текста в теле (положительные) и
   неизменную часть «запрещена — только уровня функции» (отрицательный);
   то же в `pair_scope_module`/`pair_scope_assign`; в AC-7 остались 4 пары;
   строка документации модуля переписана без механизма.
5. `python3 scripts/codebase_map.py` — карта перегенерирована.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | уже в ветке (test_author), проверено прогоном |
| 2 | 2 |
| 3 | 1 |
| 4 | 1, 4 |
| 5 | 1 (не тронуто) |
| 6 | 3 |
| 7 | 4 |
| 8 | 1, 2, 5 |
| 9 | 4 (строки «Ловит мутацию» в изменённых тестах) |

## Влияние на систему
Снимается проверка стиля, действовавшая только для файлов с общей
фикстурой (её в дереве больше нет — фикстура удалена). Правило `scope=`
остаётся отказом без исключения (решение Оператора 30.11, вариант А) и
освобождается базой как прежде. Правила размера и `sandbox_sources` у
`long_lived_errors_from_files` (вызывающие `tests_writing.py`, `amend.py`,
`preflight.py`) не меняются. Ослабление тестов — строго в пределах
мандата ANSWER-1; тесты AC-6 и `..._snapshot.py` не тронуты.

Проверено: планка `plank-run` — 13 passed; `pytest` по
`..._shared_state_rules.py`, `test_01m8q2fwd0gregwqvfg44az8nn_*.py`,
`test_guard_pytest_fixtures.py`, `test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_records.py`,
`..._fixture_gate.py`, `test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py`,
`test_size_marks_sources.py`, `..._snapshot.py`,
`test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py`,
`test_guard_helper_scope.py`, `test_01m4g8n9kbtvnnt7ygz59q5wbf_helper_assertions.py`,
`test_01m5nhxja3x7c66xtjn4j3e25w_shared_fixtures.py` — все зелёные.
Откат — revert merge-коммита задачи.

## Риски
Гейт неослабления может назвать удалённые помощники файла правил
(`Shared`, `change_for`, `other_sandbox_errors` и пр.), которыми
пользовались только удалённые тесты: по ANSWER-1 п. 2 это эскалация с их
именами — мандат дополняет Оператор.

## Предложения системе
- Шелл шага роли отклоняет составные команды (`;`, конвейер с `sed`/`awk`, `ls` без пути) — разведка дерева идёт через `git ls-files`/`find`; стоит упомянуть это в миссии шага.
