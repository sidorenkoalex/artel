---
task: 01M8ZD55CB9BZM4797HJSVXF0J
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/test_lint.py, scripts/guard.py, orchestrator/project_profile.py, orchestrator/targets.py, orchestrator/advance_gates/tests_writing.py, orchestrator/amend.py, orchestrator/preflight.py, tests/test_targets.py, tests/test_test_lint.py, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_gate_paths.py, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_size_rules.py, tests/test_size_marks_sources.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py
budget_usd: 70
---

# SPEC: снять проверку метки размера

## Контекст
Находка ревизии CR-2026-12-02-5 (`docs/audits/code-revision-2026-12-02.md`).
Правило метки размера снято ADR-0033 п.15 («метка размера `size` — заявка
без проверки guard», `docs/adr/0033-test-suite-rules.md:33`; `:459` —
проверка в guard становится лишней); запись пульта `targets.yaml` не несёт
`size_marks: required`, локальный слой `.artel/targets.yaml` — тоже. Ветка
«правило включено» недостижима ни у одного проекта, но код проверки живёт:
разбор в `orchestrator/test_lint.py:407–706`, параметры `size_marks`/
`sandbox_sources` в `guard.long_lived_errors_from_files`, подполе записи
проекта, вызовы на путях `tests_writing`, `amend-tests`, `preflight` и
четыре файла тестов (1523 строки, ~15 с каждого прогона набора). Две точки
(`orchestrator/advance_gates/tests_writing.py:529`, `orchestrator/preflight.py:320`)
читают модули песочниц с диска на каждом вызове вхолостую. Решение
Оператора 03.12: «Снять».

## Требования

1. Разбор метки размера уходит из `orchestrator/test_lint.py`: раздел
   `:407–706` (константы `SIZE_MARK`, `HEAVY_SANDBOX_ROOTS`,
   `HEAVY_FIXTURES`, тексты нарушений размера; функции
   `heavy_sandbox_names`, `has_module_size_mark`, `_medium_findings`,
   `_small_findings`, `size_findings` и закрытые помощники только размера)
   удаляется, КРОМЕ имён, которые зовёт правило «предмет теста»:
   `SANDBOX_SOURCE_PATH`, `is_sandbox_source_path`, `_dotted`, `_mark_name`,
   `_function_params`, `_is_child_literal`, `_carries_child`,
   `_subprocess_calls`, `CHILD_ARTEL_SUFFIX`, `CHILD_PYTEST`,
   `SUBPROCESS_CALLS`. Их код и поведение не меняются; недостижимые после
   снятия ветки (`CHILD_ARTEL_SUFFIX` с веткой `pytest_only=False`,
   параметр `annotated=True` у `is_pytestmark_assign` и
   `pytestmark_marks`) остаются. Комментарий раздела над оставшимися
   именами перестаёт ссылаться на метку размера; в докстринге `_mark_name`
   пример `pt.mark.size(…)` → `pytest.mark.size` заменяется на `pt.main(…)`
   → `pytest.main`. В докстринге модуля (`:10–12`) снимаются только слова
   о правилах метки размера; фраза о разборе `pytestmark`, перенесённом из
   guard, остаётся. Если к старту задачи вне проверки размера появится
   пользователь ещё одного имени раздела — имя остаётся по тому же правилу.
2. В `scripts/guard.py`: у `long_lived_errors_from_files` нет параметров
   `size_marks` и `sandbox_sources`, их описаний в докстринге, построения
   перечня песочниц и ветки правил размера; уходят `SIZE_ADR`,
   `_size_rules_apply`, `sandbox_sources_from_dir`, `PLANK_LABEL_RE` (с
   комментарием). Остальные проверки функции (линт детерминизма, стиль
   pytest, признаки, «Ловит мутацию», сетевые адреса, файлы с меткой
   `AC-<n>: `) и их порядок не меняются; параметр `lint_base` остаётся.
   Комментарий над `_is_pytestmark_assign` (`:1417–1419`) перестаёт
   называть правила метки размера пользователем разбора.
3. В `orchestrator/project_profile.py` уходят поле класса профиля
   `size_marks` и его заполнение (у `test_profile` и у компонента),
   `size_marks_required`, `sandbox_sources_at` и импорт `test_lint`
   (`:26`, других пользователей в модуле нет). В `orchestrator/targets.py`
   уходят подполе `size_marks` из `PROFILE_FIELDS` (а с ним — из
   `COMPONENT_FIELDS`) и из `PROFILE_OPTIONAL`, константа
   `SIZE_MARKS_REQUIRED` и ветка `size_marks` проверки значения.
4. Ключ `size_marks` в записи проекта после снятия — отказ схемы как
   неизвестный ключ, без особого случая: у `test_profile` — прежний текст
   «неизвестное подполе 'size_marks'», у компонента — «неизвестное поле
   'size_marks'»; так же в локальном слое.
5. Вызовы на трёх путях уходят:
   - `tests_writing` (`orchestrator/advance_gates/tests_writing.py`): оба
     места — флаг и чтение модулей песочниц рабочей копии для файлов
     планки (`:526–530`); флаг, чтение модулей песочниц из дерева кодовой
     ветки, отказ «проверка метки размера невозможна» и передача в guard
     (`:747–761`);
   - `amend-tests` (`orchestrator/amend.py`): `_sandbox_sources` с его
     отказом команды; `size_marks`/`sandbox_sources` в
     `_rule_plank_errors` с комментарием над ними; параметр
     `sandbox_sources` у `_labelled_long_lived_errors`, `_long_lived_errors`,
     `_check_code_head_long_lived`, `_refuse_code_head_static` и его
     передача (в том числе в `_amend_with_long_lived` и ветке
     `--from-branch`); комментарии у `:1549` и `:1873` называют только базу
     линта детерминизма;
   - `preflight` (`orchestrator/preflight.py`): параметр у `_groups` и
     `_long_lived`, чтение модулей песочниц в `cmd_preflight`.
   Поведение путей для всех прочих проверок, тексты отказов и запись в
   журнал не меняются.
6. Тесты:
   - файлы `tests/test_01m6xhjh6ej8d0br5prngzay8c_size_gate_paths.py`,
     `tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py`,
     `tests/test_01m8q2fwd0gregwqvfg44az8nn_size_rules.py`,
     `tests/test_size_marks_sources.py` удаляются целиком;
   - функция `test_sandbox_source_path` из `tests/test_size_marks_sources.py`
     дописывается без изменения утверждений и вариантов `parametrize` в
     `tests/test_test_lint.py`; прочие функции этого файла не меняются;
   - в `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`:
     а) удаляются функция
     `test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size`,
     пары `size_line_on_plank_file` и `inner_acceptance_tests_segment_loses_size`
     словаря `MUTATION_PAIRS` с помощниками `size_line`, `pair_plank_size`,
     `pair_inner_segment`, константа `NO_SIZE_MARK`, а также помощники
     `random_task_id` и `plank_label`, у которых не остаётся пользователей;
     `LONG_LIVED_SAMPLE` остаётся;
     б) в `test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal`
     снимаются вызов с `size_marks=True` и утверждение о строке размера;
     утверждение «перенеси файл в tests/» от `guard.long_lived_plank_errors`
     и оба варианта `parametrize` (`relative`, `snapshot`) остаются;
     случайные id задачи и имя файла заменяются литералами (поправка
     ADR-0033 от 02.12, А5), метка файла строится внутри функции из
     литералов, метка снимка — соединением частей
     (`"/".join(("tasks", …))`), id — вымышленный, не id этой задачи; имя
     функции не меняется, докстринг (сценарий и «Ловит мутацию») описывает
     только перенос;
     в) в `test_ac7_each_named_mutation_flips_a_pair` остаются две пары
     правила `scope=` (`scope_module_skipped`,
     `fixture_scope_assignment_skipped`) и их утверждение `(True, False)`;
     `seeded()` в теле заменяется фиксированным входом (литеральное зерно
     `random.Random(<число>)` либо литеральные имена в помощниках пар);
     раздел «Сценарий» докстринга перестаёт называть пары размера, «Ловит
     мутацию» описывает те же две мутации `scope=`;
     г) тесты AC-1 этого файла, `seeded()` и прочие помощники, которыми они
     пользуются, не меняются; докстринг модуля перестаёт называть правила
     размера (первая строка и абзац о публичных входах), кроме строки
     «Красен до реализации» (`:4`), которая остаётся дословно.

   Распределение работ требования 6 (решение Оператора на гейте SPEC,
   решение 3). Шаг `tests_writing` (автор тестов) дописывает в
   `tests/test_test_lint.py` функцию `test_sandbox_source_path` с теми же
   утверждениями и вариантами `parametrize`; в её докстринг добавляется
   строка «Группа: долгоживущий» (`scripts/guard.py:5470` — строка группы у
   дописанной функции обязательна) — единственная разница с исходной,
   утверждений она не меняет; там же — новые функции AC-4 и AC-5. Шаг
   `in_dev` (разработчик) удаляет четыре файла целиком и правит
   `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py` по пунктам
   а–г в объёме мандата (удаление и правка существующих функций на выходе
   из `tests_writing` отклоняются, `orchestrator/advance_gates/tests_writing.py:643`).
   Ни один шаг не правит утверждения вне перечня мандата.
7. Метки `pytest.mark.size(...)` в остающихся 92 файлах `tests/` не
   трогаются (заявка по ADR-0033 п.15).
8. Свойства, которые удаляемые тесты держали помимо размера (разбор
   псевдонима pytest в `_mark_name`; полнота перечня `SUBPROCESS_CALLS` и
   `_subprocess_calls`), покрываются двумя новыми функциями в
   `tests/test_test_lint.py` на `test_lint.suite_subject_findings`
   (AC-4, AC-5); код правила не меняется. Передача `lint_base` на пути
   правила планки `amend-tests` остаётся в коде и тестом не покрывается;
   над `_labelled_long_lived_errors` появляется комментарий: на этом пути
   параметр `lint_base` сейчас ни на что не влияет (линт детерминизма и
   стиль pytest здесь не исполняются) и оставлен для будущего правила.

## Критерии приёмки

Долгоживущий код тестов — три малые функции стиля pytest без настоящего
git и процессов; AC-1 берёт фикстуру `tmp_root` (`tests/fixtures.py:65`),
входы — литералы (А5; поправка ADR-0033 от 02.12: А1, А6 — файл модуля из
зон; сценариев по А2 нет): AC-1 — в новом файле `tests/test_targets.py`;
AC-4 и AC-5 — дописываются в `tests/test_test_lint.py` (их критерии стоят в
разделе «Зелёный с рождения» этого SPEC, в файле тестов такого заголовка
нет). Перенос `test_sandbox_source_path` (требование 6) — четвёртая
дописываемая функция, не критерий; неизменность переноса сверяет разовый
критерий AC-6, остальное — разовые тесты в документах задачи. Тест каждого критерия вне «Зелёного с рождения» на коде базы
падает провалом проверки: отсутствие удаляемого имени проверяется
утверждением, а не обращением к имени.

Признаки guard долгоживущих файлов действуют на `tests/test_targets.py`,
функции AC-4 и AC-5, перенос в `tests/test_test_lint.py` и правку
`tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`
(`scripts/guard.py:4112` `SIGN_TASKS`, `:4135` `_GIT_MODULES`, прямой git
через `subprocess`, закрытые имена пакетов `orchestrator` и `scripts`,
`patch` закрытого `:4140` `_PATCH_NAMES`, номер своей задачи в тексте).
AC-1 зовёт только открытые `check` и `TargetsError` модуля
`orchestrator/targets.py`, без git и подмен; перенесённая функция — только
открытую функцию отбора с литеральными путями `tests/…` и `orchestrator/…`;
новые и правленые функции несут «Ловит мутацию: …» в докстринге.

AC-1. Долгоживущий, `tests/test_targets.py` (новый), фикстура `tmp_root`
(как у образца схемы записи `tests/test_size_marks_sources.py::test_non_string_size_marks_named`),
`parametrize` литералами по двум осям, четыре случая: место ключа —
подполе `test_profile` либо поле компонента `default` записи
`components:`; слой — запись `targets.yaml` (`local=False`) либо сведённая
запись локального слоя (`local=True`, так её проверяет
`targets.merge_local`, `orchestrator/targets.py:556`; требование 4, «так же
в локальном слое»). Запись вымышленного проекта со всеми обязательными
полями (образец полей — названный тест) сначала проходит `targets.check`
без ключа — первое утверждение теста; та же запись с
`size_marks: required` даёт `pytest.raises(targets.TargetsError)`, текст
которого содержит «неизвестное подполе 'size_marks'» (место
`test_profile`) либо «компонент 'default'» и «неизвестное поле
'size_marks'» (место компонента) — тем же текстом в обоих слоях. На базе
все четыре случая красные провалом `DID NOT RAISE` (ключ там известен,
значение `required` годно; проверено опытом на d5052404 и для
`local=True`); каждый случай судится отдельно. Ловит мутацию: подполе
оставлено в схеме (запись с ключом принимается молча); ключ снят из
профиля, но остался в полях компонента; ключ пропускается особым случаем;
локальный слой принимает `size_marks`.
Поверхность решения: orchestrator.targets.check(<имя>, <запись: словарь>, local=<bool>) -> None | исключение TargetsError(<текст>)

AC-2. Разовый тест в документах задачи; факт снятия кода, отдельного
правила-решения в нём нет — критерий без строки поверхности. После правки
утверждениями «имени нет у модуля» (`hasattr` ложно): в
`orchestrator/test_lint.py` нет `size_findings`, `_medium_findings`,
`_small_findings`, `heavy_sandbox_names`, `has_module_size_mark`,
`SIZE_MARK`, `HEAVY_SANDBOX_ROOTS`, а остающиеся имена
`is_sandbox_source_path`, `SANDBOX_SOURCE_PATH`, `_dotted`, `_mark_name`,
`_function_params`, `_carries_child`, `_subprocess_calls` — есть
(утверждение того же теста); в `scripts/guard.py` нет
`sandbox_sources_from_dir`, `SIZE_ADR`, `_size_rules_apply`,
`PLANK_LABEL_RE`; в `orchestrator/project_profile.py` нет
`size_marks_required`, `sandbox_sources_at`, а среди полей класса профиля
нет `size_marks`; в `orchestrator/targets.py` нет `SIZE_MARKS_REQUIRED`, а
ключа `size_marks` нет в `PROFILE_FIELDS`, `COMPONENT_FIELDS` и
`PROFILE_OPTIONAL`; у `guard.long_lived_errors_from_files` по сигнатуре
нет параметров `size_marks` и `sandbox_sources`. Пути требования 5
(решения Оператора на гейте SPEC: первый возврат, решение 2; второй
возврат, решение 1): у `amend._rule_plank_errors` параметров размера нет и
на базе (сигнатура `(task_id, files, rule, profile)`,
`orchestrator/amend.py:296`; размер передаётся аргументами вызова guard в
теле, `:311`), поэтому утверждение — по тексту функции:
`inspect.getsource(amend._rule_plank_errors)` не содержит `size_marks` и
`sandbox_sources`; у шести функций, у которых параметр `sandbox_sources`
есть на базе, — `amend._labelled_long_lived_errors`,
`amend._long_lived_errors`, `amend._check_code_head_long_lived`,
`amend._refuse_code_head_static`, `preflight._groups`,
`preflight._long_lived`, — утверждение по сигнатуре (`inspect.signature`):
параметра `sandbox_sources` нет (параметра `size_marks` у них нет и на
базе, такое утверждение ничего не ловит и в тест не входит); у модуля
`orchestrator/amend.py` нет `_sandbox_sources` (`hasattr` ложно). Каждое
утверждение этого критерия на базе ложно (проверено опытом на d5052404:
текст `_rule_plank_errors` содержит оба имени, у шести функций параметр
`sandbox_sources` есть, `amend._sandbox_sources` есть) — автор теста
сверяет это опытом при написании. Закрытые имена здесь — предмет разового
теста факта снятия, не поверхность решения. На базе — красный первым же
утверждением. Ловит мутацию: любая из перечисленных частей проверки
оставлена; путь `amend-tests` или `preflight` сохранил передачу размера.

AC-3. Разовый тест в отдельном файле планки с маркером `Зелёный с рождения:
правило размера выключено у всех проектов, задача сохраняет это поведение и
снимает код` в докстринге модуля; других критериев в файле нет.
`guard.long_lived_errors_from_files` на фиксированном долгоживущем образце
без `pytestmark` и на том же образце с `pytestmark = pytest.mark.size("bogus")`
даёт одинаковый список ошибок, и ни одна строка не содержит «размер —». На
базе зелёный (правило выключено по умолчанию), после правки — тоже. Ловит
мутацию: правила размера остались в guard безусловно включёнными.
Поверхность решения: scripts.guard.long_lived_errors_from_files(<файлы: список (путь, текст)>, <id задачи>) -> список строк ошибок

AC-4. Долгоживущий, `tests/test_test_lint.py`, в стиле соседних тестов
файла (исходник-литерал, путь `tests/test_probe.py`,
`test_lint.suite_subject_findings(source, REL)` без `base`; помощник сверки
`check_findings` — если подходит, без правки). Исходник `import pytest as pt`
с функцией `test_x`, которая зовёт `pt.main(["tests/test_other.py"])`, —
находка «запуск pytest или загрузчика unittest по файлу набора» у ключа
`tests/test_probe.py::test_x` на строке вызова с именем `pt.main`; текст
находки оканчивается подсказкой о разовой проверке (ADR-0033 п.11). На базе
зелёный. Ловит мутацию: `_mark_name` перестаёт разворачивать псевдоним `pt`
в `pytest` (`orchestrator/test_lint.py:1146` сравнивает с `pytest.main`) —
находки нет.
Поверхность решения: orchestrator.test_lint.suite_subject_findings(<исходник>, <путь>) -> {«файл::функция»: [нарушения]}

AC-5. Долгоживущий, `tests/test_test_lint.py`, в том же стиле, что AC-4;
`parametrize` литералами по пяти вариантам — всем именам `SUBPROCESS_CALLS`:
`run`, `Popen`, `call`, `check_call`, `check_output` (вызов
`subprocess.<имя>`). Исходник `import subprocess` с функцией `test_x`,
которая зовёт вариант со списком `["uv", "run", "pytest", "tests/test_other.py"]`
(`"pytest"` не первым и не после `"-m"`), — находка той же формулировки,
что в AC-4, у `tests/test_probe.py::test_x` с именем вызова варианта; на
базе зелёный. Ловит мутацию: из перечня `SUBPROCESS_CALLS` выпало любое имя
(или `_subprocess_calls` его не учитывает) — находки нет у варианта этого
имени.
Поверхность решения: orchestrator.test_lint.suite_subject_findings(<исходник>, <путь>) -> {«файл::функция»: [нарушения]}

AC-6. Разовый тест в документах задачи; предмет — текст файлов `tests/`
(ADR-0033 пп.11, 13), отдельного правила-решения в нём нет — критерий без
строки поверхности. После правки файла `tests/test_size_marks_sources.py`
в рабочей копии нет (первое утверждение), а в `tests/test_test_lint.py`
есть ровно одна функция верхнего уровня `test_sandbox_source_path`, у
которой декоратор `parametrize` (имена параметров и все шесть вариантов
по порядку) и тело без докстринга совпадают по `ast.dump` с исходной
функцией `tests/test_size_marks_sources.py` базы d5052404 (исходный текст —
из удаляемой части диффа задачи `_pult.branch_diff()` либо литералом,
снятым с базы), а докстринг несёт строку «Группа: долгоживущий». На базе
красный первым утверждением (файл есть: удаляет его шаг `in_dev`). Ловит
мутацию: переносимая функция изменила утверждения или варианты.

## Зелёный с рождения

AC-3 — правило размера выключено по умолчанию у всех проектов (`size_marks=False`), на базе списки ошибок образца с меткой и без неё совпадают; задача сохраняет это поведение и снимает код.
AC-4 — правило «предмет теста» (`test_lint.suite_subject_findings`) уже разворачивает псевдоним `pt` в `pytest.main` на базе (проверено автором ТЗ на `origin/main` d5052404); код правила задача не меняет.
AC-5 — перечень `SUBPROCESS_CALLS` на базе уже содержит все пять имён, находка есть у каждого варианта (проверено автором ТЗ на `origin/main` d5052404); код правила задача не меняет.

## Оценка объёма и деление

Сработавшие сигналы: файлов зоны ≥ 5 (14: семь модулей кода, семь файлов
тестов, из них четыре удаляются целиком); `budget_usd` ≥ $30 (рамка
Оператора в ТЗ — $70; калибровка по 14 файлам даёт ~$85, $70 выше двух
третей ориентира).

Обоснование монолита (материал для решения Оператора): снятие — одна
смена сигнатуры `guard.long_lived_errors_from_files` (параметры
`size_marks`/`sandbox_sources`), которую протаскивают три пути
(`tests_writing`, `amend-tests`, `preflight`) и тесты проверки. Снятие
параметров в guard без правки путей ломает их `TypeError`; правка путей
без guard оставляет мёртвые параметры и тесты, которые зовут их с
`size_marks=True`; удаление тестов без кода снимает охрану живого кода
(ослабление без основания), а удаление кода без тестов красит набор.
Остаётся единственный кандидат на отдельную часть — схема записи
(`orchestrator/targets.py`, требование 4 / AC-1), но `Profile.size_marks`
и `size_marks_required` (`orchestrator/project_profile.py`) питают те же
три пути, и порознь схема ушла бы раньше потребителей поля либо осталась
бы после них — промежуточная мелочь ценой отдельного цикла задачи
(~$25 сверху). Части кода тонкие (в основном удаление), объём держат
удаляемые тесты.

## Не входит

- Ручной критерий AC-4 ТЗ: полный набор `tests/` зелёный, тесты свойств переноса из планки
  (`tests/test_long_lived_manifest.py::PlankLongLivedErrorTest::test_long_lived_file_in_plank_named_with_tests_hint`,
  `tests/test_01m5aa5ts90rdj2afxb882wtpd_labelled_gates.py::Ac13OldOutcomesTest::test_ac13_python_plank_group_refusals_unchanged`)
  и прочие вызовы `long_lived_errors_from_files` в `tests/` проходят без
  правок — её держит пульт (прогон полного набора на гейте мержа;
  правило skills/spec-authoring.md для проверок, которые исполняет пульт;
  отдельный критерий не нужен — решение Оператора на гейте SPEC,
  решение 4).
- Метки `pytest.mark.size(...)` в 92 файлах `tests/`, регистрация метки и
  её комментарий в `pyproject.toml` (защищённый путь) — заявка по п.15
  остаётся.
- Комментарий записи пульта `targets.yaml:53` (защищённый путь) — после
  снятия остаётся верным.
- `.artel/targets.yaml` — локальный слой записи проектов; задача его не
  меняет (ключа `size_marks` в нём нет), только чтение.
- Пометки об исполнении в ADR (`docs/adr/0033-test-suite-rules.md:38`,
  `:459`; `docs/adr/0032-test-cost-and-growth.md:52`, `:98`, `:113`;
  `docs/adr/0027-pytest-style-tests.md:6`) — приложение Оператора после
  слияния.
- Упрощение: снятие мёртвой передачи `lint_base` и лишних чтений git на
  пути правила планки (`orchestrator/amend.py:1551`, `_code_head_long_lived`;
  `:1876`, `_locked_long_lived_texts`), а также недостижимых после снятия
  ветвей `CHILD_ARTEL_SUFFIX`/`pytest_only=False` и `annotated=True` в
  `orchestrator/test_lint.py` — отдельно.
- Скилы и шаблоны (`skills/`, `templates/`) — проверку размера не
  называют, правки не нужны.
- Карта кодовой базы `docs/codebase-map.md` — пересобирается после слияния
  (`orchestrator/fsm_postmerge.py`).
- `docs/backlog.md` (строки находки CR-2026-12-02-5 там нет) и пометка об
  исполнении в отчёте ревизии — Оператор после слияния.
- Помощники `tests/sandbox.py` и фикстуры не меняются; если гейт
  неослабления назовёт помощник, которым пользовались только удалённые
  тесты, — эскалация с его именем.

## Материалы

- ТЗ: `tasks/01M8ZD55CB9BZM4797HJSVXF0J/TZ.md` (факты 1–12 с адресами по
  `origin/main` d5052404).
- Находка CR-2026-12-02-5: `docs/audits/code-revision-2026-12-02.md`
  (раздел находки и «Приложение А»).
- Мандат на снятие тестов требования 6 — ANSWER на гейте SPEC (слово
  Оператора 03.12); переносимая `test_sandbox_source_path` меняет только
  путь файла — её идентификаторы
  `tests/test_size_marks_sources.py::test_sandbox_source_path[…]` исчезают
  вместе с файлом и появляются в `tests/test_test_lint.py` с теми же
  вариантами.
- Объём мандата (по ТЗ, раздел «Мандат Оператора»): удаление четырёх файлов
  с переносом `test_sandbox_source_path`, функции `..._keeps_size`, правка
  `test_ac7_each_named_mutation_flips_a_pair` и
  `test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal`.
  Утверждение «перенеси файл в tests/» и пары правила `scope=` мандатом не
  снимаются.
- Соответствие номеров критериев ТЗ → SPEC: AC-1 → AC-1; AC-2 → AC-2;
  AC-3 → AC-3; AC-4 (manual, полный набор) → «Не входит» (держит пульт);
  AC-5 → AC-4; AC-6 → AC-5. Ссылки ТЗ «AC-5, AC-6» в требовании 8 и зонах
  соответствуют AC-4, AC-5 этого SPEC. AC-6 SPEC — новый разовый критерий
  по решению 3 гейта SPEC (см. ниже).
- Решения Оператора на гейте SPEC (первый возврат) и чем они проверяются:
  решение 1 — строка мандата выше, файлов не меняет; решение 2 — AC-2
  (сигнатуры путей `amend-tests`/`preflight`, `amend._sandbox_sources`) и
  AC-1 (случаи `local=True`), оба на временных записях и именах модулей,
  не на настоящем репозитории; решение 3 — распределение работ в
  требовании 6 и разовый AC-6. Решение 3 называет проверкой «AC-5», но AC-5
  этого SPEC — долгоживущий тест `SUBPROCESS_CALLS`, а критерий о тексте
  файлов `tests/` обязан быть разовым (ADR-0033 пп.11, 13), поэтому
  проверка переноса со строкой «Ловит мутацию: переносимая функция
  изменила утверждения или варианты» вынесена в отдельный AC-6; решение 4 —
  первый пункт «Не входит».
- Решения Оператора на гейте SPEC (второй возврат) и чем они проверяются:
  решение 1 — AC-2 (текст `_rule_plank_errors` по `inspect.getsource`,
  параметр `sandbox_sources` у шести функций, `amend._sandbox_sources`;
  разовый тест на загруженных модулях рабочей копии, не на настоящем
  репозитории пульта и без git); решение 2 — фиксированный вход
  `test_ac7_each_named_mutation_flips_a_pair` (требование 6 в) сверяет
  ревью, SPEC не меняется; решение 3 — вводный абзац «Критериев приёмки»
  (фикстура `tmp_root` у AC-1), файлов не меняет.
