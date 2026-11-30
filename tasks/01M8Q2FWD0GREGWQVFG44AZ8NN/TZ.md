---
task: 01M8Q2FWD0GREGWQVFG44AZ8NN
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: Снять механизм общей фикстуры shared_readonly, сохранив помощник отпечатка и правила размера

# Снять механизм общей фикстуры shared_readonly (ADR-0032 п.4), сохранив помощник отпечатка и правила размера

## Факты

Адреса — по `origin/main` 139095258.

1. ADR-0033 («Последствия», строка 63 файла) снимает механизм общего состояния ADR-0032 п.4: общую фикстуру `tests.sandbox.shared_readonly`, правила guard для неё и её тесты (задача Т9).
2. Части механизма в `tests/sandbox.py`: `SharedReadonly` (:2302), `SharedStateError` (:2305), `_kill_processes` (:2517), `_SharedModuleState` (:2529), `shared_readonly` (около :2577–2620); заголовок раздела (:2288) и строка документации `shared_state_snapshot` (:2452) ссылаются на ADR-0032 п.4. Вне тестов самого механизма удаляемые имена никто не использует (поиск по тестам, коду пульта, guard, скилам и шаблонам). После удаления в `tests/sandbox.py` могут стать неиспользуемыми `import signal` (:73) и `import pytest` (:88).
3. Помощники отпечатка `shared_state_snapshot` (`tests/sandbox.py:2451`) и `_shared_state_changes` (:2486), обход `_snapshot_tree` (:2366) и `_snapshot_entry` (:2346, `os.lstat`) использует настоящий тест `tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py:34-35, :149-151` — проверка «doctor ничего не пишет» (`changes == []` в :238, :270, :296, :336, :368, :375, :401, :422, :447).
4. Единственная проверка того, что `_shared_state_changes` называет изменённую часть, — `tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py::test_ac2_pollution_named_and_spreads` (:369), 17 случаев `POLLUTION_CASES` (около :290–365): `new_row`, `changed_row`, `new_commit`, `branch_and_tag`, `origin_push`, `head_switch`, `index`, `worktree`, `worktree_same_length`, `untracked_same_length`, `new_file`, `env_new`, `env_changed`, `env_removed`, `cwd`, `config_attr`, `live_child`. `tests/test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py:136` проверяет только неравенство отпечатков в 6 случаях. Если удалить файл без замены, мутацию «`_shared_state_changes` всегда отдаёт `[]`» не поймает ни один тест, и проверка в `backlog_rows_check` станет пустой. Origin в песочнице заводится вне корня (`add_origin`, `tests/sandbox.py:2059`, через `mkdtemp`); push меняет и репозиторий origin, и `refs/remotes/origin/main` корня.
5. Символьная ссылка `config.PROJECTS/artel/repo -> root` создаётся `link_artel_clone_to_root` (`tests/sandbox.py:1550`) при `ARTEL_CLONE_IS_ROOT` (:1948). Обход, идущий по ссылкам, на этой петле не зависает: его останавливает предел ОС на число ссылок в пути (macOS — 32 уровня; опыт проверяющего 30.11: обход закончился за 0,01 с на глубине 32), отпечатки до и после раздуты одинаково и `changes == []`. Поэтому разыменование ловится только содержимым отпечатка: запись ссылки вида `("link", …, цель)` и отсутствие ключей под ссылкой в `files`. Сейчас эту мутацию не ловит ни один тест.
6. Правила guard механизма (`scripts/guard.py`): `_Fixture.shared` :2025-2035, константы :2039-2048, `_imported_names` :2051, `_SharedFixture` :2080, `_shared_readonly_calls` :2091, часть `_fixture_table` о `shared_readonly` :2125-2144, :2264, часть `assertion_changes` :2470-2480, поле `_StyleViolation.statements` и освобождение по нему :4706-4714, :5133-5134, константы `SHARED_ADR`, `STYLE_OTHER_SHARED_CALL`, `STYLE_BUILD_NOT_LOCAL`, `STYLE_SECOND_SHARED`, `STYLE_OTHER_SANDBOXES` :4717-4727, `COMMON_SANDBOX_FIXTURES` и `SANDBOX_ROOT_CLASSES` :4728-4731, `_sandbox_class_names` :4750, `_SandboxRefs` :4776, `shared, other_shared_calls, builds` и `build_of` в `_style_violations` :4859-4860, :4871-4876 и её параметр `sandbox_names`, `_shared_state_violations` :4974-5065, параметр `sandbox_sources` у `pytest_style_errors_from_files` :5086-5115 и его передача :4573-4575, строка документации `long_lived_errors_from_files` «они же уходят проверке стиля» (около :4549-4553) и комментарий :4567-4570. `_FixtureScope.shared` (:2200) относится к общему модулю `tests/fixtures.py`, не к механизму.
7. В `_shared_state_violations` стоит правило «фикстура с `scope=` шире функции — отказ» (`scripts/guard.py:4995-4999`, текст «фикстура уровня <scope> — только через shared_readonly (ADR-0032 п. 4)»). Фикстур уровня модуля, класса, пакета или сессии в репозитории нет. В ADR-0033 этого правила нет.
8. Остаются и не относятся к механизму: `PLANK_LABEL_RE` (`scripts/guard.py:4734`), `_size_rules_apply` (:4605), `sandbox_sources_from_dir` (:4619), параметр `sandbox_sources` у `long_lived_errors_from_files` (объявление :4505, параметр :4512, использование :4557; вызывающие — `orchestrator/advance_gates/tests_writing.py:525`, `:651`, `orchestrator/amend.py:301`, `orchestrator/preflight.py:188-300`).
9. Файл `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`: AC-1 (:80, :102, :126) — правило `scope=`; AC-2, AC-3, AC-4 — механизм; AC-6 (`test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal` :753, `test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size` :777) — правила размера, других тестов этого свойства нет; `test_ac7_each_named_mutation_flips_a_pair` (:924) — 11 пар: 2 размера (`size_line_on_plank_file`, `inner_acceptance_tests_segment_loses_size`), 2 правила `scope=` (`scope_module_skipped`, `fixture_scope_assignment_skipped`), 7 механизма.
10. Правила для обычных (не общих) фикстур покрыты вне файлов механизма: `tests/test_guard_pytest_fixtures.py:95`, `:141`; `tests/test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_records.py:189`, `:376`; `tests/test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_gate.py:121`. Использование `sandbox_sources` правилами размера — `tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py:719`, `tests/test_size_marks_sources.py:37`.
11. `docs/codebase-map.md` перегенерирует `scripts/codebase_map.py`; свежесть карты проверяет задание CI на `main`.

## Требуется

1. Новый тест (до удаления файла из факта 4) прямыми вызовами `shared_state_snapshot` и `_shared_state_changes` на песочнице `tests/sandbox.py`: для каждого из 17 случаев факта 4 (по тем же именам) — изменение даёт непустой перечень, называющий именно эту часть (у `origin_push` — репозиторий origin); без изменений — пустой перечень. Отдельный случай — песочница со ссылкой `repo -> root` (факт 5): в отпечатке запись ссылки вида `("link", …, цель)`, ключей под ссылкой в `files` нет.
2. Удалить из `tests/sandbox.py`: `SharedReadonly`, `SharedStateError`, `_kill_processes`, `_SharedModuleState`, `shared_readonly` и ставшие неиспользуемыми импорты. `shared_state_snapshot`, `_shared_state_changes`, `_snapshot_tree`, `_snapshot_entry` и их помощники остаются без изменения поведения; ссылки на ADR-0032 п.4 в заголовке раздела и строке документации убираются.
3. Удалить из `scripts/guard.py` правила механизма (факт 6), кроме правила о `scope=`: отказ фикстуре с `scope=` шире функции остаётся без исключения, точный текст — «фикстура уровня <scope> запрещена — только уровня функции» (без ссылки на ADR). Код факта 8 остаётся, его поведение не меняется.
4. Удалить файлы `tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py`, `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_construct_failure.py`, `tests/test_guard_shared_readonly_rules.py`.
5. В `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`: удалить тесты AC-2, AC-3, AC-4; три теста AC-1 — оставить, ожидаемый текст заменить на текст требования 3 (уровни, формы и выражения — те же); в `test_ac7_each_named_mutation_flips_a_pair` — удалить 7 пар механизма, оставить 2 пары размера и 2 пары правила `scope=`. Тесты AC-6 не меняются.
6. Упоминания ADR-0032 п.4 в строках и описаниях `scripts/guard.py` убираются. Карта `docs/codebase-map.md` перегенерирована.

## Критерии приёмки

- AC-1: новый тест требования 1 — каждый из 17 случаев отдельным вариантом и вариант со ссылкой. Мутация «`_shared_state_changes` всегда отдаёт `[]`» — все 17 вариантов изменений красные; мутация «локальный origin не входит в отпечаток» — вариант `origin_push` красный; мутация «рабочее дерево и файлы — путь и размер без содержимого» — варианты `worktree_same_length` и `untracked_same_length` красные; мутация «`_snapshot_entry` разыменовывает ссылку» (`os.stat` вместо `os.lstat`) — вариант со ссылкой красный.
- AC-2: `tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py` и `tests/test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py` зелёные без правок.
- AC-3: три теста AC-1 файла `..._shared_state_rules.py` зелёные с новым текстом. Мутация «правило `scope=` снято» — `test_ac1_wide_scope_literal_refused` и `test_ac1_non_literal_scope_refused_with_expression` красные; мутация «отказ на любой `scope=`» — `test_ac1_function_scope_not_refused` красный.
- AC-4: тесты AC-6 и оставленные 4 пары AC-7 зелёные. Мутация «правила размера применяются к файлам планки» — `test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal` и пара `size_line_on_plank_file` красные; мутация «путь с сегментом `acceptance_tests/` теряет размер» — `test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size` и пара `inner_acceptance_tests_segment_loses_size` красные.
- AC-5: в `tests/`, `scripts/guard.py`, `tests/sandbox.py`, коде пульта, `skills/`, `templates/` нет упоминаний `shared_readonly`, `SharedReadonly`, `_SharedModuleState`, `SharedStateError`, `SHARED_ADR`, `STYLE_OTHER_SHARED_CALL`, `STYLE_BUILD_NOT_LOCAL`, `STYLE_SECOND_SHARED`, `STYLE_OTHER_SANDBOXES`; полный набор `tests/` зелёный.

Каждый новый и изменённый тест — со строкой «Ловит мутацию: …». Мутации — в памяти отдельного процесса, не правкой файлов на диске.

## Мандат

Удаление и правка тестов требований 4–5 — только по мандату Оператора: решение 30.11 (вариант А — правило `scope=` остаётся отказом без исключения), мандат подаётся ответом Оператора на гейте SPEC. Состав мандата: три файла требования 4 целиком и перечисленные по имени тесты AC-1…AC-4 и AC-7 файла `..._shared_state_rules.py`; тесты AC-6 этого файла и файл `..._snapshot.py` в мандат не входят.

Зоны: `tests/sandbox.py`, `scripts/guard.py`, `docs/codebase-map.md`, `tests/` (новый долгоживущий файл задачи; три удаляемых файла требования 4; `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`).

Только чтение: `tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py`, `tests/test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py`, `tests/test_guard_pytest_fixtures.py`, `tests/test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_records.py`, `tests/test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_gate.py`, `tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py`, `tests/test_size_marks_sources.py`, `tests/fixtures.py`, `scripts/codebase_map.py`, `orchestrator/config.py`, `orchestrator/advance_gates/tests_writing.py`, `orchestrator/amend.py`, `orchestrator/preflight.py`, `docs/adr/0032-test-cost-and-growth.md`, `docs/adr/0033-test-suite-rules.md`.

Не входит:
- правка ADR и `docs/invariants.md` — их делает Оператор (ADR-0033 строка 63 говорит «пять файлов тестов», задача сохраняет `..._snapshot.py` и часть `..._shared_state_rules.py`);
- снятие других тестов о тестах (задача Т8) и проверка формы тестов (задача Т7);
- `sandbox_sources` у `long_lived_errors_from_files` и правила размера — остаются;
- `skills/` и `templates/` — упоминаний механизма в них нет.

Приоритет 2.

Рамка: $45. Набор моделей — по умолчанию.
