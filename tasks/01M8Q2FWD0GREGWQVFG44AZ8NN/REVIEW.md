---
task: 01M8Q2FWD0GREGWQVFG44AZ8NN
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Снять механизм общей фикстуры shared_readonly, сохранив помощник отпечатка и правила размера

## Фаза A: план
- Таблица покрытия PLAN полна: требования 1–9 привязаны к шагам; требование 1 закрыто тестом test_author до удаления файлов (порядок мандата ANSWER-1 п. 1 соблюдён: `aaf57f6b3` раньше `74e20796d`).
- Шаги — единицы размера MR (guard / sandbox / удаление файлов / правка файла правил / карта), не микрооперации.
- Подход (вынести правило `scope=` в `_wide_scope_violations`, освобождение базой прежним путём через `_statement_owners` и общий цикл) не конфликтует с архитектурой guard; «Влияние на систему» совпадает с диффом: 6 файлов, все в `zones` SPEC (плюс карта).

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `tests/test_01m8q2fwd0gregwqvfg44az8nn_state_changes.py`: 17 вариантов по тем же именам, `fullmatch` своего названия части, `origin_push` — путь origin ≠ корня, уборка в `finally`, сверка отпечатка до/после; вариант ссылки `repo -> root` с записью `("link", lstat.st_size, readlink)` и без ключей под ссылкой. |
| 2 | OK | `tests/sandbox.py`: удалены `SharedReadonly`, `SharedStateError`, `_kill_processes`, `_SharedModuleState`, `shared_readonly`, `import signal`, `import pytest`; `namedtuple` оставлен законно (`RoleMapFixture`, :344). Помощники отпечатка не тронуты; ADR-ссылки в заголовке раздела и docstring сняты. |
| 3 | OK | `scripts/guard.py`: снят весь перечень (`_Fixture.shared`, константы импорта, `_imported_names`, `_SharedFixture`, `_shared_readonly_calls`, часть `_fixture_table`, `fixture.shared` в `records`, часть `_changed_fixture_names`, `_StyleViolation.statements`, `SHARED_ADR`, `STYLE_*`, `COMMON_SANDBOX_FIXTURES`, `SANDBOX_ROOT_CLASSES`, `_sandbox_class_names`, `_SandboxRefs`, `sandbox_sources` у `pytest_style_errors_from_files` и его передача, комментарий и фраза docstring). `_FixtureScope.shared` не тронут. |
| 4 | OK | `_wide_scope_violations` — текст «фикстура уровня <scope> запрещена — только уровня функции»; освобождение базой: логика цикла `pytest_style_errors_from_files` после снятия `statements` эквивалентна прежней (для `scope=` `statements` был пуст). |
| 5 | OK | `PLANK_LABEL_RE`, `_size_rules_apply`, `sandbox_sources_from_dir`, `sandbox_sources` у `long_lived_errors_from_files` (:4451) на месте; вызывающие `tests_writing.py:525`, `amend.py:316`, `preflight.py:265` не тронуты. |
| 6 | OK | Три файла удалены. |
| 7 | OK | AC-2…AC-4 удалены; три теста AC-1 — полная строка в теле теста (положительные), неизменная часть (отрицательный); `SCOPE_ADR` удалена; `pair_scope_module`/`pair_scope_assign` — полная строка у «запрещённой» стороны, неизменная часть у «разрешённой»; в AC-7 4 пары; AC-6 и их помощники не тронуты; docstring модуля переписан. Изменения покрыты мандатом ANSWER-1 (раздел «Изменённые утверждения тестов» пакета — «покрыто мандатом ANSWER-1» по обоим методам). |
| 8 | OK | Ни «ADR-0032 п. 4», ни «п.4» в двух файлах (тест AC-5 зелёный). Карта свежа по содержимому: перегенерация даёт расхождение только в `built_at_sha`. |
| 9 | OK | Изменённые тесты несут «Ловит мутацию: …» с наблюдаемым расхождением (новые строки у `test_ac1_wide_scope_literal_refused`, `test_ac1_function_scope_not_refused`); мутации проверены в памяти процесса (см. ниже). |

Тесты: заявки сверены временными мутациями в памяти — все заявленные красные. Повторов долгоживущих тестов разработчиком нет: оставленные AC-1 файла правил — существующие тесты, сохранённые по требованию 7 SPEC, не новые. Ослабления вне мандата нет: удалённые помощники (`Shared`, `change_for`, `other_sandbox_errors` и др.) использовались только удалёнными тестами; помощники AC-6 (`size_line`, `pair_plank_size`, `pair_inner_segment`) в диффе не меняются.

## Замечания
Замечаний blocker/major/minor нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8Q2FWD0GREGWQVFG44AZ8NN` — 13 passed, код выхода pytest 0.
- `python3 -m pytest -q -p no:cacheprovider` по 12 файлам: четыре `tests/test_01m8q2fwd0gregwqvfg44az8nn_*.py`, `test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`, `test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py`, `test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py`, `test_guard_pytest_fixtures.py`, `test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_records.py`, `test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_gate.py`, `test_size_marks_sources.py`, `test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py` — 231 passed.
- Временные мутации плагином pytest в памяти процесса (файлы кода не правились, плагины убраны `task-rm`):
  - `_wide_scope_violations` → `[]`: красные все 12 `test_ac1_wide_scope_literal_refused`, 3 `test_ac1_non_literal_…`, 2 пары AC-7 (`scope_*`), а также 15 соответствующих в `…_scope_rule.py` (32 failed).
  - отказ на любой `scope=` (`_fixture_scope_text` отдаёт `function` вместо `None`): красные все 9 `test_ac1_function_scope_not_refused`, 2 пары AC-7, 9 `test_ac3_function_scope_not_refused` (20 failed).
  - `_shared_state_changes` → `[]`: красные все 17 вариантов `test_ac1_change_names_its_own_part`.
  - `_snapshot_entry` с `os.stat` вместо `os.lstat` (только внутри этой функции): `test_ac1_link_repo_to_root_recorded_not_followed` красный (размер 192 — каталога, не ссылки).
- `python3 scripts/codebase_map.py` — дифф карты только в `built_at_sha`; изменение возвращено.

## Предложения системе
- Шелл шага ревьювера отклоняет `VAR=… cmd`/`env VAR=…` и `pytest.main([...])` в `python3 -c` (сторож полного прогона не видит путей) — временную мутацию в памяти приходится оформлять модулем-плагином в рабочей копии с `-p` и потом `task-rm`; стоит описать этот приём в review-checklist («Сторож — проверен временной мутацией»).
