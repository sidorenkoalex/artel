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
`tests/sandbox.py:1552`) сегодня тоже не ловится ничем: обход по ссылкам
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
   изменений — пустой перечень. Каждый вариант утверждает, что перечень
   называет именно свою часть (свою таблицу, ссылку, HEAD, индекс, путь,
   переменную, атрибут, текущий каталог, процесс; у `origin_push` — путь
   репозитория origin, а не корня), а не только что он непуст (решение 5
   второго гейта SPEC). Отдельный случай — песочница со ссылкой
   `repo -> root` (`ARTEL_CLONE_IS_ROOT`): в отпечатке запись ссылки
   равна `("link", os.lstat(ссылка).st_size, os.readlink(ссылка))` — тем
   же порядком полей, что у `_snapshot_entry` (`tests/sandbox.py:2350-2354`),
   ключей под ссылкой в `files` нет (решение 1 гейта SPEC). Каждый вариант
   убирает за собой: процесс `live_child` завершается и собирается внутри
   варианта; переменные окружения, текущий каталог и атрибуты `config`,
   изменённые вариантом, возвращаются в блоке `finally` (или фикстурой
   уровня функции); после варианта отпечаток песочницы равен отпечатку до
   него (решение 2 гейта SPEC).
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
   (:2125-2144, :2264), код механизма в `_changed_fixture_names`
   (`scripts/guard.py:2445`; строки :2470-2477 и :2484-2485), поле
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
4. Правило `scope=` остаётся отказом без исключения для общей фикстуры:
   фикстура с `scope=` шире функции (литерал уровня модуля, класса, пакета,
   сессии либо не литерал) получает отказ с точным текстом «фикстура уровня
   <scope> запрещена — только уровня функции» (без ссылки на ADR);
   `scope="function"`, `scope=None` и вызов без `scope` отказа не получают.
   Освобождение такого нарушения залоченной базой `lint_base` остаётся, как
   у прочих нарушений стиля (`scripts/guard.py:4984-4990`, `:5128-5135`;
   решение 3 второго гейта SPEC).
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
   заменён на текст требования 4 (уровни, формы и выражения — те же).
   Положительные проверки (`test_ac1_wide_scope_literal_refused`,
   `test_ac1_non_literal_scope_refused_with_expression` и «запрещённая»
   сторона пар `scope_module_skipped`, `fixture_scope_assignment_skipped`)
   ищут полную строку «фикстура уровня <scope> запрещена — только уровня
   функции» с подстановкой уровня или выражения, записанную в теле теста
   или помощника пары, а не через константу модуля. Отрицательные проверки
   (`test_ac1_function_scope_not_refused` и «разрешённая» сторона тех же
   двух пар) проверяют, что ни одна строка ошибок не содержит неизменной
   части «запрещена — только уровня функции» (решение 1 второго гейта
   SPEC; сегодня там — подстрока `SCOPE_ADR`, не зависящая от уровня,
   `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py:141`,
   `:803`, `:810`). Константа `SCOPE_ADR` (:23) удаляется или не участвует
   в сравнении — в том числе в помощниках оставляемых пар
   `pair_scope_module`/`pair_scope_assign` (:798-810) (решение 3 первого
   гейта SPEC); в
   `test_ac7_each_named_mutation_flips_a_pair` удалены 7 пар механизма,
   оставлены 2 пары размера (`size_line_on_plank_file`,
   `inner_acceptance_tests_segment_loses_size`) и 2 пары правила `scope=`
   (`scope_module_skipped`, `fixture_scope_assignment_skipped`). Тесты AC-6
   не меняются. В требование входит и правка не-тестовых частей файла,
   которую вынуждает удаление тестов AC-2…AC-4 и AC-5 (решение 4 второго
   гейта SPEC): строка документации модуля (:1-4) переписывается без
   механизма, константы и помощники, которыми пользовались только
   удалённые тесты (`OTHER_CALL`, `BUILD_NOT_LOCAL`, `ASSERT_IN_FIXTURE`,
   `OTHER_SANDBOXES`, `SECOND_SHARED` :24-30, `IMPORT_FORMS`, `Shared`,
   `RELEVANT` :146-195 и им подобные), удаляются. Помощники оставленных
   тестов (AC-1, AC-6, оставленные пары AC-7) не меняются — кроме
   сравнения в `pair_scope_module`/`pair_scope_assign`, которое задают
   решения выше. Если гейт неослабления назовёт удалённый помощник,
   разработчик эскалирует с его именем — мандат дополняет Оператор.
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
изменений перечень пуст; каждый вариант утверждает, что перечень называет
именно свою часть, а не только что он непуст; в варианте со ссылкой запись ссылки в отпечатке
`shared_state_snapshot` равна `("link", os.lstat(ссылка).st_size,
os.readlink(ссылка))` — тем же порядком полей, что у `_snapshot_entry`, —
а ключей под ссылкой в `files` нет. Каждый вариант убирает за собой:
процесс `live_child` завершён и собран внутри варианта; окружение, текущий
каталог и атрибуты `config`, изменённые вариантом, возвращены в `finally`
(или фикстурой уровня функции); отпечаток песочницы после варианта равен
отпечатку до него. Мутация «`_shared_state_changes` всегда
отдаёт `[]`» — все 17 вариантов изменений красные; мутация «локальный
origin не входит в отпечаток» — вариант `origin_push` красный; мутация
«рабочее дерево и файлы — путь и размер без содержимого» — варианты
`worktree_same_length` и `untracked_same_length` красные; вариант со
ссылкой красный под каждой из двух мутаций: «`_snapshot_entry` берёт
`os.stat` вместо `os.lstat`» (размер записи не равен размеру ссылки) и
«обход `_snapshot_tree` идёт с `followlinks=True`» (`tests/sandbox.py:2371`;
под ссылкой появляются ключи) — каждая накладывается только на свою
функцию, не заменой `os.lstat` во всём процессе. Строки теста: «Ловит
мутацию: запись ссылки снимается с разыменованием (`os.stat`) или обход
идёт по ссылке (`followlinks=True`)»; «Ловит мутацию: вариант оставляет
живой процесс или изменённое окружение»; «Ловит мутацию: варианты
перепутаны местами» (перечень называет часть другого варианта — вариант
красный). Проверка — на временном дублёре
песочницы, не на настоящем репозитории. Критерий — о помощнике тестов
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
`scope="function"`, `scope=None` и вызова без `scope` в тех же формах ни
одна строка ошибок не содержит неизменной части «запрещена — только уровня
функции». Три теста AC-1 файла
`tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py` зелёные с
новым текстом: положительные тесты (`test_ac1_wide_scope_literal_refused`,
`test_ac1_non_literal_scope_refused_with_expression`) ищут полную строку с
подстановкой уровня или выражения, записанную в теле теста (не константой
модуля; `SCOPE_ADR` удалена или не участвует в сравнении);
`test_ac1_function_scope_not_refused` и «разрешённая» сторона пар
`scope_module_skipped`, `fixture_scope_assignment_skipped` проверяют
отсутствие неизменной части «запрещена — только уровня функции» в любой
строке ошибок (решение 1 второго гейта SPEC). Строки теста: «Ловит
мутацию: ожидание сужено до подстроки»; «Ловит мутацию: отказ на любой
`scope=`, в том числе `function`, `None` и вызов без `scope`». Мутация
«правило `scope=` снято» — `test_ac1_wide_scope_literal_refused` и
`test_ac1_non_literal_scope_refused_with_expression` красные; мутация
«отказ на любой `scope=`» (в том числе на `scope="function"`, `scope=None`
и вызове без `scope`, с любым написанием значения в тексте отказа) —
`test_ac1_function_scope_not_refused` красный. Освобождение нарушения
`scope=` залоченной базой `lint_base` критерий не меняет (требование 4).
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
в `scripts/guard.py` и `tests/sandbox.py` нет имён `_SandboxRefs`,
`_sandbox_class_names`, `COMMON_SANDBOX_FIXTURES`, `SANDBOX_ROOT_CLASSES`,
`_SharedFixture`, `_shared_readonly_calls`, `_shared_state_violations`,
поля `statements` у `_StyleViolation`, и ни в одной строке
`scripts/guard.py` и `tests/sandbox.py` нет ни формы «ADR-0032 п. 4», ни
формы «ADR-0032 п.4» — проверка идёт по всем строкам двух файлов, не по
перечню адресов (сегодня такие строки — `scripts/guard.py:2039`, `:4717`,
`:4719`; `tests/sandbox.py:2288`, `:2452`, `:2578`; решение 5 второго гейта
SPEC); три файла требования 6 в ветке отсутствуют. Тест AC-5 живёт в новом
долгоживущем файле задачи (`tests/test_01m8q2fwd0gregwqvfg44az8nn_*.py`) и
исключает из поиска ровно один путь — свой собственный файл, сравнением
полного пути (не маской и не префиксом); тест утверждает, что перечень
исключений состоит из одного этого пути (решение 2 второго гейта SPEC).
Строки теста: «Ловит мутацию: часть кода механизма осталась мёртвой»;
«Ловит мутацию: строка ADR-0032 п.4 осталась»; «Ловит мутацию: исключение
шире своего файла — остаток механизма в файлах задачи не виден».
Критерий — факт задачи (проверка дерева ветки), решения в нём нет, строки
поверхности нет.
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
- Полный набор `tests/` зелёный (часть AC-5 ТЗ) — её держит пульт (CI
  ветки и гейт мержа); отдельным тестом не проверяется, отступлением от
  ТЗ не считается (решение 5 гейта SPEC).
- Свежесть `docs/codebase-map.md` на `main` — её держит задание CI.

## Материалы

- ТЗ: `tasks/01M8Q2FWD0GREGWQVFG44AZ8NN/TZ.md`, факты 1–11.
- Решения Оператора на гейте SPEC 30.11 (первое решение гейта) и где они
  проверяются (все — на временном дублёре, не на настоящем репозитории):
  решение 1 (запись ссылки целиком, две точечные мутации) — AC-1, вариант
  со ссылкой; решение 2 (вариант убирает за собой) — AC-1, все варианты;
  решение 3 (полная строка в теле теста, `SCOPE_ADR` вне сравнения) —
  требование 7, AC-3; решение 4 (мёртвый код механизма и строки
  «ADR-0032 п. 4»/«п.4») — AC-5; решение 5 (полный набор держит пульт) —
  «Не входит»; решение 6 (адреса `_changed_fixture_names`
  `scripts/guard.py:2445`, :2470-2477, :2484-2485; `link_artel_clone_to_root`
  `tests/sandbox.py:1552`) — требование 3, «Контекст». Адреса сверены с
  кодом ветки (`tests/sandbox.py:2350-2354`, `:2371`, `:2288`, `:2452`;
  `scripts/guard.py:2039`, `:4717`) — сходятся.
- Решения Оператора на втором гейте SPEC 30.11 и где они проверяются (все
  — на временном дублёре): решение 1 (отрицательная проверка `scope=` —
  отсутствие «запрещена — только уровня функции», полная строка только в
  положительных) — требование 7, AC-3; решение 2 (тест AC-5 в своём файле,
  исключение ровно своего пути) — AC-5; решение 3 («без исключения» — для
  общей фикстуры, освобождение базой остаётся) — требование 4, AC-3;
  решение 4 (не-тестовые части `..._shared_state_rules.py`) — требование
  7, AC-4, AC-5; решение 5 (обе формы «п. 4»/«п.4» по всем строкам двух
  файлов; вариант называет свою часть) — требование 1, AC-1, AC-5. Адреса
  сверены с кодом ветки: `scripts/guard.py:4719`, `:4984-4990`,
  `:5128-5135`; `tests/sandbox.py:2578`;
  `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py:23-30`,
  `:141`, `:194`, `:798-810` — сходятся.
- Мандат (из ТЗ; по д2 аудита подаётся ответом Оператора при одобрении
  SPEC): удаление и правка тестов требований 6–7 — только по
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
