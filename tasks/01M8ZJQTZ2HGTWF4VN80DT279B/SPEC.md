---
task: 01M8ZJQTZ2HGTWF4VN80DT279B
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_advance.py, orchestrator/preflight.py, tests/test_tests_writing.py, tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_exit_gates.py, tests/test_long_lived_step_end_to_end.py, tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py, tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py, tests/test_amend_long_lived.py
budget_usd: 50
---

# SPEC: правило случайного входа и для нового долгоживущего файла на выходе из `tests_writing` и в предпроверке автора тестов

## Контекст
Правило «случайный вход без закреплённого зерна»
(`orchestrator/test_lint.py:375`, `random_input_findings`) сегодня судит
новый долгоживущий файл только гейт формы на `in_dev -> verifying`
(`orchestrator/fsm_advance.py:885`) и на гейте слияния
(`orchestrator/fsm_merge_gate.py:211`) — когда тесты уже закреплены. Выход
из `tests_writing` (`_tests_writing_long_lived_gate`,
`orchestrator/advance_gates/tests_writing.py:662`) пропускает новые файлы
(статус `A`) только через проверки guard, а предпроверка автора тестов
(`orchestrator/preflight.py:274`, `cmd_preflight`) — так же. 03.12 это дало
две эскалации и две правки Оператора командой `amend-tests`
(01M8XXA5DGCCXWYDKHCB0886HR, 01M8Y3AMYESVF3JK1AK4KX18KQ). Задача ставит то
же правило на выход из `tests_writing` и в предпроверку для новых файлов —
у задачи артели, не канарейки, — не трогая путь guard (образцы с
`random.randrange(1 << 30)` в прямых вызовах guard не затрагиваются).

## Требования
1. Новая открытая функция
   `tests_writing.new_file_random_input_errors(path: str, text: str) -> list[str]`
   в `orchestrator/advance_gates/tests_writing.py`: находки правила
   `test_lint.random_input_findings(text, path)` без базы, строками
   «`<путь>::<функция>: <текст находки>`» в порядке словаря правила — те же
   строки, что `test_form.form_findings([(path, None, text)])` даёт для
   правила случайного входа на том же тексте. Текст, который не
   разбирается, — пустой список без исключения (ошибку разбора нового
   файла на выходе называет сухой сбор на выходе из `tests_writing`,
   `_tests_writing_dry_collect_gate`, `orchestrator/fsm_advance.py:646`, а
   не проверки guard; предпроверка её не называет — сухой сбор в её
   перечне непроверяемого, `orchestrator/preflight.py:75`). Своей копии
   правила нет.
2. `_tests_writing_long_lived_gate` получает именованный аргумент «правило
   случайного входа применяется» (по умолчанию — не применяется);
   `orchestrator/fsm_advance.py` передаёт в него
   `test_form.applies(conn, task_id, t)`. Когда применяется, к ошибкам
   каждого нового файла из `files` (статус `A`: и файл задачи по шаблону с
   префиксом, и новый файл модуля из зон) добавляются строки
   `new_file_random_input_errors(path, files[path])` — после строки группы
   этого файла и до проверок guard по всем файлам. Отказ — прежний:
   действие `LONG_LIVED_ACTION`, `_long_lived_refusal`, прежняя подсказка;
   шаг возвращается автору тестов до закрепления тестов.
3. Предпроверка `preflight.cmd_preflight` в пункте «долгоживущие файлы»
   добавляет строки `tests_writing.new_file_random_input_errors(path, text)`
   для каждого файла списка новых долгоживущих файлов (файлы задачи с диска
   рабочей копии и новые файлы модуля), если проект задачи — артель и
   задача не канарейка (условие гейта формы по строке задачи `row`, без
   соединения с БД). Пункт с такой находкой — «отказ», код выхода 1.
4. Не меняются: `test_lint.random_input_findings`, `test_form.form_findings`,
   `form_gate` и его места (узел `in_dev -> verifying` и гейт слияния
   остаются вторым рубежом), путь изменённого файла модуля (`M`), проверки
   guard, `scripts/guard.py`, `amend-tests`, перечень `NOT_CHECKED`
   предпроверки. У задачи внешнего проекта и у канарейки выход и
   предпроверка — прежние.
5. Существующие тесты — правка только литералов шести образцов (перечень —
   раздел «Материалы»): `random.randrange(1 << 30)` →
   `random.Random(20261203).randrange(1 << 30)` в тексте образца;
   утверждения, проверки, состав образцов и прочие функции не меняются.
   Мандат не нужен: правка литерала в строке-образце — правка входа теста
   (текст файла, который тест подаёт гейту), а не утверждения и не данных
   фикстуры (факт 11 ТЗ).

## Критерии приёмки
Тесты: функции pytest в новом файле модуля `tests/test_tests_writing.py`
(AC-1 — AC-4). Входы фиксированы литералами; генератор, если нужен, —
`random.Random(<литерал>)` в самом вызове; без `parametrize`. Только
открытые имена (`tests_writing.new_file_random_input_errors`,
`tests_writing.LONG_LIVED_ACTION`, `test_form.form_findings`,
`test_lint.RANDOM_INPUT`, `preflight.cmd_preflight`). Каждый тест первой
строкой утверждает `hasattr(tests_writing, "new_file_random_input_errors")`
— на коде базы падает провалом проверки. AC-1 и AC-2 — малые, без
песочницы, git и БД. AC-3 и AC-4 — два сценария задачи (ADR-0033 п.А2) на
стенде `ModuleSandbox` из
`tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py` (задача артели в
`tests_writing`, файлы модуля в зонах, зерно стенда закреплено), импорт
стенда — в новом файле; стенд не меняется (в его файле правятся только
литералы образцов `NEW_MODULE` и `OWN_FILE`, требование 5). Контроль
условия «артель и не канарейка» — в тех же сценариях: вторым входом на том
же стенде строка задачи с `is_canary=1` (через `set_row`) и третьим — тот
же вход у задачи внешнего проекта с профилем тестов артели (не артель:
`target` строки задачи — не проект артели, `repo_context.is_artel` ложно).
Внешний проект заводится так, чтобы проверка дошла до пункта «долгоживущие
файлы»: образец — `FunctionsSandbox.as_external()`
(`tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py:209`: запись
`tests.sandbox.artel_target_entry(name=…)` в `targets.yaml`, клон проекта,
`set_row(target=…)`, рабочая копия заново через `workspace.ensure`) либо
равносильная запись проекта с профилем — помощником в новом файле, стенд не
меняется. Вход через `set_row(target=…)` или `tests.sandbox.declare_target`
без профиля не годится: у проекта без профиля пункт «долгоживущие файлы» не
исполняется вовсе (`orchestrator/fsm_advance.py:620`,
`orchestrator/preflight.py:332`), и контроль был бы пустым. Каждый тест —
со строкой «Ловит мутацию: …».

Образец `SOURCE` (AC-1, AC-3, AC-4): файл со строкой «Группа:
долгоживущий» в докстринге, `import random`, на уровне модуля
`RNG = random.Random()`; функции `test_bad`
(`seed = random.randrange(1 << 30)`), `test_seeded`
(`rng = random.Random(20261203)` и вызов `rng.randrange(10)`),
`test_module_rng` (чтение `RNG.random()`), `test_plain` (без `random`), у
каждой — «Ловит мутацию».

AC-1. `new_file_random_input_errors("tests/test_probe.py", SOURCE)` —
ровно две строки, первая начинается с «tests/test_probe.py::test_bad: »,
вторая — с «tests/test_probe.py::test_module_rng: », обе содержат
`test_lint.RANDOM_INPUT`; список равен строкам
`test_form.form_findings([("tests/test_probe.py", None, SOURCE)])`,
содержащим `test_lint.RANDOM_INPUT`. Ловит мутацию: правилу передаётся
база, равная голове (находок нет); судится только первая функция;
закреплённое зерно `random.Random(20261203)` даёт находку; имя уровня
модуля не прослеживается; формат строки расходится с узлом гейта формы.
Отличающий элемент входа: `test_seeded` и `test_module_rng` рядом с
`test_bad`.
Поверхность решения: orchestrator.advance_gates.tests_writing.new_file_random_input_errors(path: str, text: str) -> list[str]

AC-2. Текст «`def test_x(:`» — пустой список без исключения; текст без
`random` (только `test_plain`) — пустой список. Ловит мутацию:
`SyntaxError` правила проходит наружу и обрывает гейт выхода вместо отказа
сухого сбора на выходе из `tests_writing` (`orchestrator/fsm_advance.py:646`;
предпроверка ошибку разбора не называет, `orchestrator/preflight.py:75`).
Поверхность решения: orchestrator.advance_gates.tests_writing.new_file_random_input_errors(path: str, text: str) -> list[str]

AC-3. Сценарий выхода (критерий подключения команды `advance` в состоянии
`tests_writing`; исход — отказ, строки отказа совпадают с выводом
`new_file_random_input_errors` на тексте каждого нового файла; отдельной
поверхности нет — решение принимает функция AC-1, здесь проверяется её
вызов гейтом выхода): ветка задачи добавляет новый файл модуля из зон
`tests/test_fresh.py` (зона дописывается в строку задачи стенда) с текстом
`SOURCE` и новый файл задачи по шаблону с префиксом с единственной функцией
`test_ac1_old` (`seed = random.randrange(1 << 30)`); остальное по стенду
пропускает выход. `advance` из `tests_writing`: задача остаётся в
`tests_writing`, в журнале отказ действием
`tests_writing.LONG_LIVED_ACTION`, его деталь содержит строку
`new_file_random_input_errors` для `tests/test_fresh.py::test_bad`, для
`tests/test_fresh.py::test_module_rng` и для `test_ac1_old` файла по
шаблону и не содержит «::test_seeded» и «::test_plain»;
`tests_locked_sha` не записан. Контроль: та же ветка у задачи с
`is_canary=1` — в журнале и выводе перехода нет ни одной строки с
`test_lint.RANDOM_INPUT`. Контроль внешнего проекта: та же ветка у задачи
внешнего проекта с профилем тестов артели (форма входа — выше, не
`set_row(target=…)`/`declare_target` без профиля) — тест утверждает, что
проверка долгоживущих файлов на выходе исполнилась (например, на том же
входе есть другая находка этого пункта — строка отказа действием
`tests_writing.LONG_LIVED_ACTION` не из правила случайного входа; элемент
входа, дающий её, выбирает автор тестов), и что в журнале и выводе перехода
нет ни одной строки с `test_lint.RANDOM_INPUT`. Ловит
мутацию: правило применяется без условия гейта формы (канарейка получает
находку); правило применяется к внешнему проекту; правило вызвано только для
одного из двух видов новых файлов (новый файл модуля пропущен ранним
`continue` либо файл по шаблону не входит); вызов есть в функции, но гейт
выхода его не зовёт (переход в `in_dev`); аргумент применения не передан
из `fsm_advance`. Отличающий элемент входа: два новых файла разного вида в
одной ветке.

AC-4. Сценарий предпроверки (критерий подключения команды `preflight` в
состоянии `tests_writing`; исход — «отказ» пункта и код 1, строки
совпадают с выводом `new_file_random_input_errors` на тексте файла;
отдельной поверхности нет — решение принимает функция AC-1, здесь
проверяется её вызов предпроверкой): тот же стенд, в рабочей копии кода —
два незакоммиченных новых файла с текстом `SOURCE`: файл задачи по шаблону
с префиксом и новый файл модуля из зон `tests/test_fresh.py` (статус
«новый»: базы у файла нет; зона дописывается в строку задачи стенда, как в
AC-3); вывод `preflight.cmd_preflight` содержит «долгоживущие файлы:
отказ» и строки `new_file_random_input_errors` для `::test_bad` и
`::test_module_rng` каждого из двух файлов, без «::test_seeded»; код
выхода 1. Контроль: те же файлы у задачи с `is_canary=1` — в выводе нет
строк с `test_lint.RANDOM_INPUT`. Контроль внешнего проекта: те же файлы у
задачи внешнего проекта с профилем тестов артели (форма входа — выше, не
`set_row(target=…)`/`declare_target` без профиля) — тест утверждает, что
пункт «долгоживущие файлы» предпроверки исполнился (например, на том же
входе в выводе есть другая находка этого пункта, не из правила случайного
входа; элемент входа, дающий её, выбирает автор тестов), и что в выводе
нет строк с `test_lint.RANDOM_INPUT`. Ловит мутацию: предпроверка
применяет правило без условия «артель и не канарейка»; правило
применяется к внешнему проекту; предпроверка не зовёт правило для новых
файлов (пункт «пройдена», код 0 при отказе выхода); правило в предпроверке
только для файлов по шаблону (новый файл модуля пропущен — вызов до
`long_lived += new_modules`, `orchestrator/preflight.py:315`); правило
зовётся только для новых файлов модуля. Отличающий элемент входа: два
новых файла разного вида в одной рабочей копии.

Существующие тесты, названные в разделе «Материалы», после правки
литералов (требование 5) остаются зелёными; остальные — без изменений и
зелёные, в том числе тесты правила и узла
`tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py`,
`tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py` (это держит полный
зелёный набор пульта — отдельного критерия нет). Условие «артель и не
канарейка» существующие тесты не держат — его держат только контроли
`is_canary=1` и внешнего проекта в AC-3 и AC-4.

## Оценка объёма и деление
Сработавший сигнал: число файлов зоны 9 (порог 5). Из них по существу
меняются три файла кода и создаётся один файл тестов; пять существующих
файлов тестов получают только правку литерала образца (8 строк).

Решение — материал для монолита (утверждает Оператор): правка литералов
(требование 5) неотделима от правила на выходе (требования 1–3). Без
правила правка литералов — пустая смена входа; правило без правки
литералов красит 12 существующих функций (перечень ТЗ), то есть часть с
механикой сама по себе не мержима с зелёной планкой. Правило выхода и
предпроверки опираются на одну функцию (требование 1) и одни образцы;
предпроверка без гейта выхода — рассогласование «предпроверка пройдена,
выход отказал» в обратную сторону. Порознь части оставляют либо красный
набор, либо промежуточное несогласованное состояние.

Бюджет: калибровочная таблица для 9 файлов зоны даёт ориентир ~$85,
`budget_usd` взят по рамке Оператора из ТЗ ($50, его оценка $40–50):
пять из девяти файлов — однострочная правка литерала. Гейт SPEC покажет
предупреждение «рамка ниже калибровки» — ожидаемо.

## Не входит
- ложный отказ гейта неослабления на замене зерна литералом в данных
  фикстуры (случай 01M8XQKX; `scripts/guard.py:2820`, `_strictness_sign`;
  вызов в гейте — `orchestrator/advance_gates/test_integrity.py:687`) —
  отдельная задача; правка литералов в строках-образцах этой задачи его не
  вызывает;
- `amend-tests`: правило там не действует и не вводится — находку в её
  результате ловит узел `in_dev -> verifying` (второй рубеж не снимается);
- правило «предмет теста — настоящие файлы набора» (CR-4) и прочие правила
  гейта формы для новых файлов на выходе из `tests_writing` — только
  случайный вход;
- правило в `guard.long_lived_errors_from_files` и в прямых вызовах guard
  (образцы, идущие только этим путём, не затрагиваются);
- снятие узла `in_dev -> verifying` и гейта слияния для нового файла;
- правка `skills/test-authoring.md` — коммит Оператора;
- правка п.А5 `docs/adr/0033-test-suite-rules.md` — коммит Оператора после
  слияния;
- полный зелёный набор `tests/` (в том числе существующие тесты, правленые
  требованием 5, и тесты правила и узла 01M8W8S2) — её держит пульт;
- только чтение: `orchestrator/` вне зон (в том числе
  `orchestrator/test_lint.py`, `orchestrator/advance_gates/test_form.py`,
  `orchestrator/fsm_merge_gate.py`, `orchestrator/amend.py`), `scripts/`,
  `tests/sandbox.py`, `tests/fixtures.py`,
  `tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py`,
  `tests/test_review_long_lived_exclude.py`, `tests/test_amend_remove.py`,
  `tests/test_01m8se352g4bym2tdh4ghyyn86_module_checkpoint.py`,
  `tests/test_preflight.py`, `tests/test_long_lived_transitions.py`,
  `tests/test_invariants.py`.

## Материалы
Правка литералов образцов (требование 5; `random.randrange(1 << 30)` →
`random.Random(20261203).randrange(1 << 30)`, адреса по пину e9941480):
1. помощник `fixture_source` — литерал
   `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_exit_gates.py:109`;
2. константа `LONG_LIVED_SOURCE` — литералы
   `tests/test_long_lived_step_end_to_end.py:72` и `:78`;
3. помощник `long_lived_source` — литерал
   `tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py:139`;
4. константа `NEW_MODULE` — литералы
   `tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py:131` и `:141`;
5. константа `OWN_FILE` — литерал
   `tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py:162`;
6. константа `EDIT_TEMPLATE` — литерал `tests/test_amend_long_lived.py:68`
   (образец берут `tests/test_amend_long_lived.py` и
   `tests/test_review_long_lived_exclude.py` через помощник `edited_source`).

Функции, которые без правки краснеют от новой находки (12): 
`tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_exit_gates.py::CleanAndBrokenFilesTest::test_ac5_clean_files_pass_exit`;
`tests/test_long_lived_step_end_to_end.py::LongLivedStepToInDevTest::test_prefixed_file_counts_after_checkpoint_and_advance`
(оба варианта);
`tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py::LongLivedDraftTest::test_ac3_uncommitted_long_lived_file_covers_criterion`,
`tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py::CleanDraftAndProfileTest::test_ac5_clean_draft_passes_and_lists_not_checked`;
`tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py::test_ac2_exit_writes_function_manifest_for_appended_function`
(вариант с новым файлом модуля),
`tests/test_01m8se352g4bym2tdh4ghyyn86_module_exit.py::test_ac2_task_without_module_zone_keeps_old_manifests_and_targets`;
`tests/test_review_long_lived_exclude.py::ReviewPackageExcludeTest` — пять
методов и `CapacityGateExcludeTest::test_gate_does_not_measure_manifest_file`.

Правка также возвращает силу тестам, ждущим отказа выхода по другой
причине (`LongLivedDeadlineLoopTest::test_ac3_long_lived_deadline_loop_refused_before_lock`,
`PlankViolationsTest::test_ac4_one_off_plank_sleep_and_live_file_refused_before_lock`,
`LongLivedStepToInDevTest::test_unprefixed_file_keeps_tests_writing`).

Решения Оператора на первом гейте SPEC (вердикт SPEC-AUDIT `concerns`):
- Ф1 — обоснование пустого списка на неразбираемом тексте исправлено в
  требовании 1 и AC-2: ошибку разбора называет сухой сбор на выходе
  (`orchestrator/fsm_advance.py:646`, сверено), предпроверка не называет
  (`orchestrator/preflight.py:75`, сверено); поведение не меняется,
  проверяется AC-1/AC-2 (малые, без песочницы).
- В2 — во вход AC-4 добавлен новый файл модуля из зон (сверено:
  `orchestrator/preflight.py:315`, `long_lived += new_modules`);
  проверяется AC-4 на временном стенде `ModuleSandbox`.
- В3 — случай внешнего проекта назван в AC-3 и AC-4 (условие
  `test_form.applies`, `orchestrator/advance_gates/test_form.py:69`);
  проверяется AC-3 и AC-4 на временном стенде, не на настоящем
  репозитории.

Решение Оператора на втором гейте SPEC (вердикт SPEC-AUDIT `concerns`,
В1; уточняет №1.3, противоречий с №1.1–№1.3 нет):
- Решение 1 — контроль внешнего проекта в AC-3 и AC-4 заводится внешним
  проектом с профилем тестов артели (образец `FunctionsSandbox.as_external()`,
  `tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py:209`,
  сверено), а не `set_row(target=…)`/`declare_target` без профиля
  (`tests/sandbox.py:1220`; без профиля пункт пропускается —
  `orchestrator/fsm_advance.py:620`, `orchestrator/preflight.py:332`,
  сверено). Тест утверждает, что пункт «долгоживущие файлы» исполнился, и
  что строк правила случайного входа нет. Проверяется AC-3 и AC-4 на
  временном дублёре (стенд `ModuleSandbox`), не на настоящем репозитории;
  строка теста — «Ловит мутацию: правило применяется к внешнему проекту»
  (уже в обоих критериях). Выполнимо в зонах: помощник входа — в новом
  файле `tests/test_tests_writing.py`.

Почему новые тесты в `tests/test_tests_writing.py`, а не в
`tests/test_preflight.py`: сценарию нужен новый импорт стенда, а правка
кода вне тестовых функций существующего файла — отказ выхода
(`APPENDED_OUTSIDE_CHANGED`); файла `tests/test_tests_writing.py` на пине
нет.
