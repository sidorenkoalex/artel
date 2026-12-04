---
task: 01M8ZD55CB9BZM4797HJSVXF0J
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: в) пути-признаки (тесты): tests/, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_gate_paths.py, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_size_rules.py, tests/test_other.py, tests/test_probe.py, tests/test_size_marks_sources.py, tests/test_targets.py, tests/test_test_lint.py; в) пути-признаки (гейты): orchestrator/advance_gates/tests_writing.py; г) budget_usd 70 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032, ADR-0033.
spec_sha: e015f7f7ab43d109108b3a439228aafbf568cb21
schema_version: 5
---

# SPEC-AUDIT: снять проверку метки размера

Глубина — полный разбор. Код сверен по рабочему каталогу (HEAD d5052404 —
та же база, что в ТЗ). sha SPEC сверен (`git hash-object` = e015f7f7…).
Решений Оператора на гейте SPEC и файлов ANSWER-n.md у задачи нет:
в каталоге документов только TZ.md, SPEC.md, PASSPORT.md.

## ТЗ и SPEC

Требования 1–8 ТЗ перенесены в SPEC по существу и почти дословно
(SPEC «Требования» 1–8). Номера критериев сдвинуты, соответствие названо
в SPEC «Материалы»: AC-5/AC-6 ТЗ → AC-4/AC-5 SPEC, ссылки требования 8
пересчитаны верно.

Расхождения:
- AC-4 ТЗ («manual — полный набор `tests/` зелёный, тесты Фактов 7 и 8
  проходят без правок») в SPEC не критерий, а первый пункт раздела
  «Не входит» (SPEC.md, «Не входит», п.1). Смысл сохранён (там же: «её
  держит пульт»), но раздел «Не входит» по смыслу — вне объёма задачи, а
  это обязательство задачи. Замечание, не отклонение: гейт мержа всё
  равно прогоняет полный набор.
- Сверх ТЗ в SPEC нет ничего. Строки «Поверхность решения» у AC-1, AC-3,
  AC-4, AC-5 и фраза об отсутствии поверхности у AC-2 — форма
  ADR-0032, не новое требование.
- В ТЗ (раздел «Мандат Оператора») сказано, что мандат подаётся строкой в
  ANSWER на гейте SPEC вместе с матрицей неослабления; черновик
  `ANSWER-CR5-mandate.md` «рядом с ТЗ». В каталоге документов задачи его
  нет. SPEC передаёт это верно (SPEC «Материалы»), но мандата пока нет
  (см. «Матрица неослабления», отклонение 1).

## Факты против кода

Подтвердилось (файл:строка по рабочему каталогу):
- `orchestrator/test_lint.py:407–706` — раздел размера; `SIZE_MARK` :410,
  `USEFIXTURES_MARK` :411, `HEAVY_SANDBOX_ROOTS` :414, `HEAVY_FIXTURES`
  :417, `SUBPROCESS_CALLS` :421, `CHILD_ARTEL_SUFFIX`/`CHILD_PYTEST`
  :422–423, тексты нарушений :424–428, `SANDBOX_SOURCE_PATH` :431,
  `is_sandbox_source_path` :434, `_dotted` :438, `heavy_sandbox_names` :456,
  `_mark_name` :483 (докстринг с примером `pt.mark.size(…)` :484),
  `has_module_size_mark` :518, `_function_params` :579, `_small_findings`
  :584, `_is_child_literal` :617, `_carries_child` :625, `_subprocess_calls`
  :631, `_medium_findings` :646, `size_findings` :671; докстринг модуля
  :10–12. Пользователи остающихся имён вне раздела: `is_sandbox_source_path`
  :892, `_subprocess_calls` :822, `_carries_child` :821/:864/:1147,
  `_mark_name` :1146, `_function_params` :850 — есть.
- Удаляемые имена раздела (`_base_name`, `_imported_names`, `_heavy_classes`,
  `_size_value`, `_size_shown`, `_module_size_marks`, `_test_size_marks`,
  `PROCESS_MODULES`, `OS_PROCESS_CALLS`, `OS_SPAWN_PREFIX`, `SIZE_NAMES`, …)
  вне раздела и вне удаляемых тестов никто не зовёт (поиск по
  `orchestrator/`, `scripts/`, `tests/`); `USEFIXTURES_MARK` у guard свой —
  `scripts/guard.py:1968`, :2161.
- `scripts/guard.py`: параметры :4432–4433, докстринг :4465–4473, перечень
  песочниц :4476–4479, ветка правил :4510–4514, `SIZE_ADR` :4518,
  `_size_rules_apply` :4521, `sandbox_sources_from_dir` :4534,
  `PLANK_LABEL_RE` с комментарием :4632–4634 (единственный пользователь —
  :4527), комментарий :1417–1419. Параметр `lint_base` и порядок проверок
  :4486–4509 подтверждены.
- `orchestrator/project_profile.py`: импорт `test_lint` :26 (единственный
  пользователь — :270), поле :72–75, заполнение :145 и :532,
  `size_marks_required` :252–257, `sandbox_sources_at` :260–275.
- `orchestrator/targets.py`: подполе :76–79, `PROFILE_OPTIONAL` :97–99,
  `SIZE_MARKS_REQUIRED` :103, `COMPONENT_FIELDS = dict(PROFILE_FIELDS, …)`
  :136, отказ «неизвестное подполе» :1289–1293, «неизвестное поле»
  :1336–1339, ветка значения :2016–2018. Локальный слой своего перечня
  подполей с `size_marks` не держит — сводится через те же проверки.
- `orchestrator/advance_gates/tests_writing.py:526–530`, :747–761;
  `orchestrator/amend.py:311–335`, :343, :361–362, :1075, :1102–1103,
  :1549–1563, :1873–1910, :1958–2008; `orchestrator/preflight.py:235`,
  :249–250, :256, :267–268, :306–320, :355, :359 — совпадают с описанием.
- Тесты `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`:
  `NO_SIZE_MARK` :21, `random_task_id` :152, `plank_label` :157,
  `test_ac6_plank_file_…` :165, `…_keeps_size` :189, помощники :229–248,
  `MUTATION_PAIRS` :253–258, `test_ac7_…` :262 — как в SPEC. У
  `random_task_id`/`plank_label` после правки пользователей не остаётся —
  верно.
- Других вызовов `long_lived_errors_from_files` с `size_marks`/
  `sandbox_sources` вне удаляемых тестов и `shared_state_rules` нет;
  `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py:244` проверяет только
  `lint_base`; обёртка `tests/test_01m4kaj0bj9ec37rwxnfkqn7dw_amend_network_scope.py:410`
  передаёт настоящей функции только файлы и id — снятие её не заденет.
  `tests/test_docs_dir_layout.py:485` зовёт `_check_code_head_long_lived` с
  подменённым `_long_lived_errors` — согласованная правка сигнатур её не
  ломает.
- Импортов удаляемых тестовых модулей другими тестами нет; карточек знаний
  на `orchestrator/test_lint.py` и `guard.long_lived_errors_from_files` нет.

Проверено опытом на базе (процесс вне pytest, временный файл в каталоге
документов, удалён `task-rm`):
- `targets.check` принимает запись с `test_profile.size_marks: required` и
  запись с компонентом `default` (поля профиля образца
  `tests/test_size_marks_sources.py:97–105`) с тем же ключом — AC-1 на базе
  красный провалом `DID NOT RAISE` в обоих вариантах; без ключа обе записи
  проходят — первое утверждение AC-1 выполнимо.
- AC-3: образец без `pytestmark` и с `pytest.mark.size("bogus")` — оба
  списка `[]`, равны; при `size_marks=True` первый даёт «размер — нет метки
  размера …» — мутация ловится.
- AC-4: находка `строка 5: … запуск pytest или загрузчика unittest по файлу
  набора — pt.main; разовая проверка — в документы задачи (ADR-0033 п.11)`;
  `_mark_name` без псевдонимов — находки нет.
- AC-5: у каждого из пяти имён `SUBPROCESS_CALLS` находка есть, снятие
  имени из перечня снимает её ровно у своего варианта.

Неподтверждённых утверждений SPEC о коде не найдено.

## Проверяемость критериев

Все тесты критериев — разбор строк в памяти, без процессов, git и
песочниц: красная фаза безопасна (нет рекурсии, порождения процессов,
меняющих команд). Долгоживущие AC-1, AC-4, AC-5 не обходят `tests/`, не
зовут чужих тестов и не запускают pytest по файлам набора (образцы pytest —
только строки). «Зелёный с рождения»: AC-3, AC-4, AC-5 на базе проходят
(проверено опытом), AC-1 и AC-2 на базе красны — перечень верен, критериев
нового поведения в нём нет.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да; до кода — `DID NOT RAISE` в обоих вариантах | подполе оставлено в `PROFILE_FIELDS`; снято из профиля, но осталось в `COMPONENT_FIELDS`; ключ пропущен особым случаем |
| AC-2 | да (разовый); до кода — красный первым утверждением | любое из перечисленных имён guard/test_lint/профиля/схемы оставлено; параметры в сигнатуре guard оставлены; снято остающееся имя `is_sandbox_source_path`/`_dotted`/… |
| AC-3 | да (разовый, зелёный с рождения) | правила размера в guard включены безусловно (строка «размер —» или разные списки) |
| AC-4 | да (зелёный с рождения) | `_mark_name` не разворачивает псевдоним `pt` — находки нет |
| AC-5 | да (зелёный с рождения), пять вариантов | любое имя выпало из `SUBPROCESS_CALLS` либо не учтено `_subprocess_calls` |

Пробелы (отклонение 2 вердикта):
- Требование 5 (снятие на путях `amend-tests` и `preflight`) не держит ни
  один критерий. Если guard потеряет параметры, вызовы в путях обязаны
  измениться (иначе `TypeError`/`AttributeError` на полном наборе), но
  мёртвые остатки — `amend._sandbox_sources` с отказом команды
  (`orchestrator/amend.py:319–335`), параметр `sandbox_sources` у
  `_labelled_long_lived_errors`, `_long_lived_errors`,
  `_check_code_head_long_lived`, `_refuse_code_head_static`, у `_groups` и
  `_long_lived` (`orchestrator/preflight.py:235`, :256) с переменной
  `sandbox_sources` в `cmd_preflight` (:308) — проходят все AC. Заявка AC-2
  «Ловит мутацию: любая часть проверки оставлена» шире проверяемого: не
  проверены `HEAVY_FIXTURES`, тексты `SIZE_NO_MARK`/`SIZE_SEVERAL`/`SIZE_CHILD`,
  `_size_value`, `_module_size_marks`, `_test_size_marks`, `_heavy_classes`,
  `USEFIXTURES_MARK` модуля `test_lint`.
- «Так же в локальном слое» требования 4 тестом не проверяется (AC-1 зовёт
  `targets.check` без `local=True`). Риск мал: локальный слой проходит тот
  же `_check_profile`/`_check_components`.
- Правки `test_ac7_…` и `test_ac6_…` на фиксированный вход (требование 6
  б, в) не держит ни критерий, ни правило А5: `random_input_findings`
  (`orchestrator/test_lint.py:341–404`) видит только прямые обращения к
  модулю `random`, вызов локального `seeded()` в изменённой функции
  находкой не считается. Держит только ревью (см. «Пути обхода»).

Цена проверки (ADR-0032): у AC-1, AC-3, AC-4, AC-5 строка поверхности
есть; у AC-2 названо, почему её нет; критериев подключения нет.

## Зоны

- Зоны SPEC покрывают все места, которые меняют требования 1–8: семь
  модулей кода, `tests/test_targets.py` (новый),
  `tests/test_test_lint.py`, четыре удаляемых файла и
  `shared_state_rules`. Других пользователей удаляемых имён и параметров
  нет (поиск выше), правок вне зон требования не вызывают.
- Защищённых путей в зонах нет (сверено `config.is_protected_path`);
  `pyproject.toml`, `targets.yaml`, `docs/adr/` правильно отнесены в «Не
  входит». `docs/codebase-map.md` вне зон без вреда: джоб свежести карты
  идёт только на `main` (`.github/workflows/ci.yml:394–396`), карту
  пересобирает `fsm_postmerge`.
- Песочница ролей не расширяется.
- Распределение работ по ролям SPEC не называет (замечание 3 вердикта).
  Гейт «только добавление» на выходе из `tests_writing`
  (`orchestrator/advance_gates/tests_writing.py:643–665`) отказывает в
  записях `M`/`D` файлов, не относящихся к файлам модуля. Поэтому удаление
  четырёх файлов и правка `shared_state_rules` возможны только в `in_dev`.
  Если перенос `test_sandbox_source_path` дописывает автор тестов, гейт
  требует строку «Группа: долгоживущий» в собственном докстринге
  дописанной функции (`scripts/guard.py:5470–5475`). У исходной функции
  (`tests/test_size_marks_sources.py:76–82`) такой строки нет, и SPEC об
  этом молчит. Правка докстринга требованию 6 не противоречит.
  `tests/test_size_marks_sources.py` в зонах подходит под форму файла
  модуля (`guard.module_test_files`, `scripts/guard.py:5031`); его
  удаление в `in_dev` предпроверка пропускает (`orchestrator/preflight.py:170`).

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Правила метки размера в guard (`scripts/guard.py:4476–4514`) и разбор (`orchestrator/test_lint.py:410–705`) | Метка размера долгоживущего файла (ADR-0032 п.2) — `tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py` (16 функций), `tests/test_01m8q2fwd0gregwqvfg44az8nn_size_rules.py:56`, :75 | нет — правило снято ADR-0033 п.15, у всех проектов выключено | не покрыто (свойство снимается); отсутствие кода — AC-2, неизменность исхода — AC-3 | мандат Оператора («CR-5 — даю мандат заранее», 03.12) — строкой в ANSWER на гейте |
| Подполе `size_marks` схемы (`orchestrator/targets.py:79`, :98, :103, :2016–2018) | Проверка значения `required` — `tests/test_size_marks_sources.py:87`, `…_size_rules.py:550` | заменяется отказом «неизвестное подполе/поле» | AC-1 (`tests/test_targets.py`, новый) | требование 4 + мандат |
| Пути `tests_writing`/`amend-tests` с размером | `tests/test_01m6xhjh6ej8d0br5prngzay8c_size_gate_paths.py:441`, :473, :498 | нет (размер), передача `lint_base` на пути правила планки — без влияния на исход (Факт 12 ТЗ) | не покрыто; комментарий над `_labelled_long_lived_errors` (требование 8) | мандат; решение автора ТЗ 04.12 не снимать передачу |
| Отбор путей модулей песочниц `is_sandbox_source_path` (`orchestrator/test_lint.py:434`) | `tests/test_size_marks_sources.py:75` | да (зовёт правило «предмет теста», :892) | перенос той же функции в `tests/test_test_lint.py` без смены утверждений и вариантов | перенос по требованию 6; исчезновение старых идентификаторов — в мандат |
| Разбор псевдонима pytest в `_mark_name` (`orchestrator/test_lint.py:1146`) | удаляемые `…_size_rules.py:428` (формы меток) | да | AC-4 (`tests/test_test_lint.py`) | замена по требованию 8 |
| Полнота `SUBPROCESS_CALLS`/`_subprocess_calls` (`orchestrator/test_lint.py:421`, :631) | удаляемый `…_size_rules.py:386` | да | AC-5 (`tests/test_test_lint.py`), пять вариантов | замена по требованию 8 |
| Исключение планки из правил размера — файл планки не получает строки размера (`scripts/guard.py:4527`) | `shared_state_rules.py:165` (первое утверждение), :229–248, пары AC-7 | нет (вместе с правилом) | не покрыто | мандат (правка `test_ac6_…`, две пары `test_ac7_…`) |
| Отказ «перенеси файл в tests/» (`guard.long_lived_plank_errors`) | `shared_state_rules.py:185–186`; `tests/test_long_lived_manifest.py:126`; `tests/test_01m5aa5ts90rdj2afxb882wtpd_labelled_gates.py:1094` | да | те же функции (утверждение и оба варианта остаются по требованию 6б) | без ослабления |
| Пары `scope=` AC-7 (`shared_state_rules.py:210–226`) | `test_ac7_…` варианты `scope_module_skipped`, `fixture_scope_assignment_skipped` | да | тот же тест, утверждение `(True, False)` | без ослабления |
| Существующие тесты, которые зовут меняемые функции | `tests/test_docs_dir_layout.py:485`; `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py:244`; `tests/test_01m4kaj0bj9ec37rwxnfkqn7dw_amend_network_scope.py:410`; вызовы Факта 8 | да | без правок (сверено по коду: ни один не передаёт и не проверяет снимаемые параметры) | правок не нужно |

Существующих тестов, которые сломаются без правки из перечня мандатов,
не найдено. Раздела «Меняемое поведение» в SPEC нет, и он не нужен: смены
ожидаемых литералов нет, есть только снятие под мандатом.

## Пути обхода гейтов

1. Мёртвые остатки на путях (`amend._sandbox_sources`, параметры
   `sandbox_sources` в `amend`/`preflight`) проходят все AC. Буква
   требования 5 нарушена, гейт не заметит — держит только ревью.
2. `test_ac7_…` и `test_ac6_…` можно оставить на `seeded()` и
   `random_task_id(rng)`: правило случайного входа не видит вызов
   локального помощника (`orchestrator/test_lint.py:341–364`, :392–399), и
   требование 6 б–в нарушается без находки гейта формы. Держит только
   ревью.
3. Строку мандата нужно составить так, чтобы она называла и варианты
   `test_ac7_each_named_mutation_flips_a_pair[size_line_on_plank_file]`,
   `[inner_acceptance_tests_segment_loses_size]`, и снятое утверждение
   `test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal`. Иначе
   гейт исходов (`orchestrator/advance_gates/outcome_integrity.py`,
   находка «исчез») либо гейт неослабления откажут, и снимать будут
   задним числом. Слишком широкая строка (весь файл `shared_state_rules`)
   прикрыла бы и пары `scope=` с «перенеси файл», которые мандатом не
   снимаются (ТЗ, «Мандат Оператора»).

## Вердикт

**concerns** — SPEC годен для гейта. Факты о коде подтверждены, критерии
проверяемы, зоны полны. Отклонения решаемы Оператором на гейте:

1. Мандата на снятие тестов в ANSWER нет (в каталоге документов нет
   ANSWER-n.md и черновика `ANSWER-CR5-mandate.md`). Без строки мандата
   удаление четырёх файлов, `test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size`,
   двух вариантов `test_ac7_…` и утверждения в `test_ac6_plank_file_…`
   (SPEC требование 6, «Материалы») — ослабление. Строку надо подать на
   гейте вместе с матрицей неослабления, точными элементами (п.3 «Путей
   обхода»), исчезающими идентификаторами переносимой
   `tests/test_size_marks_sources.py::test_sandbox_source_path[…]` и строкой
   независимой проверки.
2. Требование 5 (`orchestrator/amend.py:319–335`, :343, :1075, :1958,
   :1999; `orchestrator/preflight.py:235`, :256, :308) и локальный слой
   требования 4 не держит ни один критерий. Заявка AC-2 «любая часть
   проверки оставлена» шире перечня AC-2. Решение — принять (держит
   ревью) либо дописать имена/параметры в AC-2.
3. Распределение работ не названо (SPEC требование 6). Удаление файлов и
   правка `shared_state_rules` возможны только в `in_dev`
   (`orchestrator/advance_gates/tests_writing.py:643–665`). Перенос
   `test_sandbox_source_path` на шаге `tests_writing` требует строки
   «Группа: долгоживущий» в докстринге функции (`scripts/guard.py:5470–5475`),
   у исходной (`tests/test_size_marks_sources.py:76`) её нет.
4. Замечание: AC-4 ТЗ (manual, полный набор) перенесён в «Не входит» SPEC.
   Смысл сохранён, но раздел выбран неудачно.
