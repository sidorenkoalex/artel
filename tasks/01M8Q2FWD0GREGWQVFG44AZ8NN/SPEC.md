---
task: 01M8Q2FWD0GREGWQVFG44AZ8NN
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: tests/sandbox.py, scripts/guard.py, docs/codebase-map.md, tests/test_01m8q2fwd0gregwqvfg44az8nn_*.py, tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_construct_failure.py, tests/test_guard_shared_readonly_rules.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py
budget_usd: 45
---

# SPEC: Снять механизм общей фикстуры shared_readonly (ADR-0032 п.4), сохранив помощник отпечатка и правила размера

## Контекст
ADR-0033 («Последствия», строка 63) снимает механизм общего состояния
ADR-0032 п.4: общую фикстуру `tests.sandbox.shared_readonly`, правила
guard для неё и её тесты (задача Т9). Помощники отпечатка состояния
песочницы (`shared_state_snapshot`, `_shared_state_changes`,
`_snapshot_tree`, `_snapshot_entry`) при этом остаются: на них стоит
проверка «doctor ничего не пишет» в
`tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py`. Единственная
проверка того, что `_shared_state_changes` называет изменённую часть,
живёт в удаляемом файле
`tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py::test_ac2_pollution_named_and_spreads`
(17 случаев `POLLUTION_CASES`); без замены мутацию «`_shared_state_changes`
всегда отдаёт `[]`» не поймает ни один тест. Разыменование символьной
ссылки `config.PROJECTS/artel/repo -> root` (`link_artel_clone_to_root`,
`tests/sandbox.py:1550`) сегодня тоже не ловится ничем: обход по ссылкам
останавливает предел ОС, отпечатки до и после раздуты одинаково. Правило
guard «фикстура с `scope=` шире функции — отказ» (`scripts/guard.py:4995-4999`)
остаётся без исключения — решение Оператора 30.11 (вариант А), с новым
текстом без ссылки на ADR. Адреса — по `origin/main` 139095258.

## Требования

1. Новый долгоживущий тест задачи — до удаления файла
   `tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py` — прямыми
   вызовами `shared_state_snapshot` и `_shared_state_changes` на песочнице
   `tests/sandbox.py`: для каждого из 17 случаев (`new_row`, `changed_row`,
   `new_commit`, `branch_and_tag`, `origin_push`, `head_switch`, `index`,
   `worktree`, `worktree_same_length`, `untracked_same_length`, `new_file`,
   `env_new`, `env_changed`, `env_removed`, `cwd`, `config_attr`,
   `live_child`, по тем же именам) изменение даёт непустой перечень,
   называющий именно эту часть (у `origin_push` — репозиторий origin); без
   изменений — пустой перечень. Отдельный случай — песочница со ссылкой
   `repo -> root` (`ARTEL_CLONE_IS_ROOT`): в отпечатке запись ссылки вида
   `("link", …, цель)`, ключей под ссылкой в `files` нет.
2. Из `tests/sandbox.py` удалены `SharedReadonly`, `SharedStateError`,
   `_kill_processes`, `_SharedModuleState`, `shared_readonly` и ставшие
   неиспользуемыми импорты (кандидаты — `import signal` :73,
   `import pytest` :88). `shared_state_snapshot`, `_shared_state_changes`,
   `_snapshot_tree`, `_snapshot_entry` и их помощники остаются с прежними
   именами и без изменения поведения; ссылки на ADR-0032 п.4 в заголовке
   раздела (:2288) и строке документации `shared_state_snapshot` (:2452)
   убраны.
3. Из `scripts/guard.py` удалены правила механизма: `_Fixture.shared`,
   константы :2039-2048, `_imported_names`, `_SharedFixture`,
   `_shared_readonly_calls`, часть `_fixture_table` о `shared_readonly`
   (:2125-2144, :2264), часть `assertion_changes` (:2470-2480), поле
   `_StyleViolation.statements` и освобождение по нему (:4706-4714,
   :5133-5134), константы `SHARED_ADR`, `STYLE_OTHER_SHARED_CALL`,
   `STYLE_BUILD_NOT_LOCAL`, `STYLE_SECOND_SHARED`, `STYLE_OTHER_SANDBOXES`,
   `COMMON_SANDBOX_FIXTURES`, `SANDBOX_ROOT_CLASSES`, `_sandbox_class_names`,
   `_SandboxRefs`, части `_style_violations` (`shared`,
   `other_shared_calls`, `builds`, `build_of`, параметр `sandbox_names`),
   `_shared_state_violations` (кроме правила `scope=`), параметр
   `sandbox_sources` у `pytest_style_errors_from_files` и его передача
   (:4573-4575), фраза строки документации `long_lived_errors_from_files`
   «они же уходят проверке стиля» и комментарий :4567-4570.
   `_FixtureScope.shared` (:2200, общий модуль `tests/fixtures.py`) не
   трогается.
4. Правило `scope=` остаётся отказом без исключения: фикстура с `scope=`
   шире функции (литерал уровня модуля, класса, пакета, сессии либо не
   литерал) получает отказ с точным текстом «фикстура уровня <scope>
   запрещена — только уровня функции» (без ссылки на ADR); `scope="function"`,
   `scope=None` и вызов без `scope` отказа не получают.
5. Остаются без изменения поведения: `PLANK_LABEL_RE`, `_size_rules_apply`,
   `sandbox_sources_from_dir`, параметр `sandbox_sources` у
   `long_lived_errors_from_files` и правила размера.
6. Удалены файлы `tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py`,
   `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_construct_failure.py`,
   `tests/test_guard_shared_readonly_rules.py`.
7. В `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`: удалены
   тесты AC-2, AC-3, AC-4; три теста AC-1
   (`test_ac1_wide_scope_literal_refused`,
   `test_ac1_non_literal_scope_refused_with_expression`,
   `test_ac1_function_scope_not_refused`) оставлены, ожидаемый текст
   заменён на текст требования 4 (уровни, формы и выражения — те же); в
   `test_ac7_each_named_mutation_flips_a_pair` удалены 7 пар механизма,
   оставлены 2 пары размера (`size_line_on_plank_file`,
   `inner_acceptance_tests_segment_loses_size`) и 2 пары правила `scope=`
   (`scope_module_skipped`, `fixture_scope_assignment_skipped`). Тесты AC-6
   не меняются.
8. Упоминания ADR-0032 п.4 в строках и описаниях `scripts/guard.py`
   убраны. Карта `docs/codebase-map.md` перегенерирована
   (`python3 scripts/codebase_map.py`).
9. Каждый новый и изменённый тест несёт строку «Ловит мутацию: …»;
   мутации — в памяти отдельного процесса, не правкой файлов на диске.

## Критерии приёмки

AC-1. Новый тест требования 1 несёт каждый из 17 случаев отдельным
вариантом (по тем же именам) и вариант со ссылкой `repo -> root`; все
варианты зелёные: изменение даёт непустой перечень `_shared_state_changes`,
называющий именно эту часть (у `origin_push` — репозиторий origin), без
изменений перечень пуст; в варианте со ссылкой отпечаток
`shared_state_snapshot` несёт запись ссылки вида `("link", …, цель)`, а
ключей под ссылкой в `files` нет. Мутация «`_shared_state_changes` всегда
отдаёт `[]`» — все 17 вариантов изменений красные; мутация «локальный
origin не входит в отпечаток» — вариант `origin_push` красный; мутация
«рабочее дерево и файлы — путь и размер без содержимого» — варианты
`worktree_same_length` и `untracked_same_length` красные; мутация
«`_snapshot_entry` разыменовывает ссылку» (`os.stat` вместо `os.lstat`) —
вариант со ссылкой красный. Критерий — о помощнике тестов
`tests/sandbox.py`, а не о правиле пульта: имя `_shared_state_changes` ТЗ
сохраняет закрытым (его читает файл только для чтения
`tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py`), поэтому
строки поверхности решения нет.
Размер проверки: средний

AC-2. `tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py` и
`tests/test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py` зелёные и в ветке не
изменены относительно main. Критерий — факт задачи (неизменность и цвет
двух файлов), отдельного решения в нём нет, строки поверхности нет.
Размер проверки: средний

AC-3. Правило `scope=` (требование 4): для фикстуры с литералом `scope=`
уровня `module`, `class`, `package`, `session` и для не литерала (имя
константы модуля) в формах декоратор, декоратор через псевдоним
`import pytest as pt` и присваивание `pytest.fixture(scope=…)(f)` среди
ошибок есть строка «фикстура уровня <scope> запрещена — только уровня
функции» (для не литерала `<scope>` — текст выражения); для
`scope="function"`, `scope=None` и вызова без `scope` в тех же формах такой
строки нет. Три теста AC-1 файла
`tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py` зелёные с
новым текстом. Мутация «правило `scope=` снято» —
`test_ac1_wide_scope_literal_refused` и
`test_ac1_non_literal_scope_refused_with_expression` красные; мутация
«отказ на любой `scope=`» — `test_ac1_function_scope_not_refused` красный.
Поверхность решения: scripts.guard.pytest_style_errors_from_files([(метка, исходник)]) -> list[str]
Размер проверки: малый

AC-4. Правила размера (требование 5): тесты AC-6
(`test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal`,
`test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size`)
и оставленные 4 пары `test_ac7_each_named_mutation_flips_a_pair`
(`size_line_on_plank_file`, `inner_acceptance_tests_segment_loses_size`,
`scope_module_skipped`, `fixture_scope_assignment_skipped`) зелёные. Мутация
«правила размера применяются к файлам планки» —
`test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal` и пара
`size_line_on_plank_file` красные; мутация «путь с сегментом
`acceptance_tests/` теряет размер» —
`test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size`
и пара `inner_acceptance_tests_segment_loses_size` красные.
Поверхность решения: scripts.guard.long_lived_errors_from_files([(метка, исходник)], id_задачи, size_marks=True) -> list[str]
Размер проверки: малый

AC-5. В `tests/`, `scripts/guard.py`, `tests/sandbox.py`, коде пульта
(`orchestrator/`), `skills/`, `templates/` нет упоминаний
`shared_readonly`, `SharedReadonly`, `_SharedModuleState`,
`SharedStateError`, `SHARED_ADR`, `STYLE_OTHER_SHARED_CALL`,
`STYLE_BUILD_NOT_LOCAL`, `STYLE_SECOND_SHARED`, `STYLE_OTHER_SANDBOXES`;
три файла требования 6 в ветке отсутствуют. Критерий — факт задачи
(разовая проверка дерева ветки), решения в нём нет, строки поверхности
нет.
Размер проверки: малый

## Оценка объёма и деление

Сработавшие сигналы: файлов зоны 8 (≥ 5); `budget_usd` 45 (≥ $30).

Материал для решения Оператора (монолит либо нарезка — решает Оператор на
гейте SPEC):

- **За монолит.** Новый тест требования 1 — замена единственной проверки
  `_shared_state_changes`, живущей в удаляемом файле; ТЗ требует его «до
  удаления файла», то есть замена и удаление — одна смена покрытия.
  Мандат на удаление и правку тестов (требования 6–7) ТЗ подаёт одним
  ответом Оператора на гейте SPEC на весь состав. Удаления в
  `tests/sandbox.py` и `scripts/guard.py` по объёму — в основном снятие
  кода; рамка ТЗ $45 на всю задачу, а нарезка на 2–3 подзадачи с планкой
  не ниже $25 на каждую дороже рамки.
- **Возможная нарезка (если Оператор её предпочтёт).** Технически
  разрезы есть: (1) новый тест требования 1 — самостоятельно мержим
  (только добавляет покрытие); (2) снятие `shared_readonly` из
  `tests/sandbox.py` с удалением
  `tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py` и
  `..._construct_failure.py` — после части 1; (3) снятие правил из
  `scripts/guard.py` с удалением `tests/test_guard_shared_readonly_rules.py`
  и правкой `..._shared_state_rules.py` — независимо от части 2. Части 2–3
  требуют каждая своего мандата на удаление тестов.

## Не входит

- Правка ADR и `docs/invariants.md` — их делает Оператор (ADR-0033 строка
  63 говорит «пять файлов тестов», задача сохраняет `..._snapshot.py` и
  часть `..._shared_state_rules.py`).
- Снятие других тестов о тестах (задача Т8) и проверка формы тестов
  (задача Т7).
- `sandbox_sources` у `long_lived_errors_from_files` и правила размера —
  остаются (требование 5); вызывающие места
  `orchestrator/advance_gates/tests_writing.py`, `orchestrator/amend.py`,
  `orchestrator/preflight.py` не меняются.
- `skills/` и `templates/` — упоминаний механизма в них нет.
- Правка кода пульта `orchestrator/` — упоминаний механизма в нём нет,
  AC-5 только проверяет их отсутствие.
- Правка файлов только для чтения из ТЗ:
  `tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py`,
  `tests/test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py`,
  `tests/test_guard_pytest_fixtures.py`,
  `tests/test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_records.py`,
  `tests/test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_gate.py`,
  `tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py`,
  `tests/test_size_marks_sources.py`, `tests/fixtures.py`,
  `scripts/codebase_map.py`, `orchestrator/config.py`,
  `docs/adr/0032-test-cost-and-growth.md`, `docs/adr/0033-test-suite-rules.md`.
- Полный набор `tests/` зелёный (часть AC-5 ТЗ) — её держит пульт.
- Свежесть `docs/codebase-map.md` на `main` — её держит задание CI.

## Материалы

- ТЗ: `tasks/01M8Q2FWD0GREGWQVFG44AZ8NN/TZ.md`, факты 1–11.
- Мандат (из ТЗ): удаление и правка тестов требований 6–7 — только по
  мандату Оператора, решение 30.11 (вариант А — правило `scope=` остаётся
  отказом без исключения), подаётся ответом Оператора на гейте SPEC.
  Состав: три файла требования 6 целиком и перечисленные по имени тесты
  AC-1…AC-4 и AC-7 файла `..._shared_state_rules.py`; тесты AC-6 этого
  файла и файл `..._snapshot.py` в мандат не входят.
- Почему смена текста AC-1 не оформлена разделом «Меняемое поведение»:
  ожидаемый текст держит константа модуля `SCOPE_ADR`
  (`tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py:23`), в
  утверждениях методов — имя и f-строка, а не литерал; `approve` сверяет
  «было» по литералам утверждения метода и его помощников первого уровня
  (`scripts/guard.py::method_literal_keys`, :6312) и такую строку отказал
  бы. Смена идёт мандатом выше; регулярное выражение
  `test_ac1_non_literal_scope_refused_with_expression` («уровня X — …»)
  под новый порядок слов «уровня X запрещена — …» тоже правится в его
  рамках.
- Существующие проверки обычных (не общих) фикстур, не затрагиваемые
  задачей: `tests/test_guard_pytest_fixtures.py:95`, `:141`;
  `tests/test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_records.py:189`, `:376`;
  `tests/test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_gate.py:121`.
