---
task: 01M8MJWX6DDABGEGDFAAGPMGVY
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/targets.py, tests/test_projects_target_set.py, tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py, tests/test_01m6phs9xqtppz73v80acgszjs_target_set_key.py, tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py, tests/test_01m8mjwx6ddabgegdfaagpmgvy_*.py
budget_usd: 45
---

# SPEC: Запись проекта: поле sandbox принимает только off, пока песочницы нет

## Контекст
Сейчас поле `sandbox` записи проекта проверяется только как непустая
строка и только в разделе `policy` локального слоя
(`orchestrator/targets.py:605-608`, `_check_local_sections`); в записи
пульта в `targets.yaml` (`targets.yaml:43`, `sandbox: off`) значение не
проверяется вовсе (`check`, `orchestrator/targets.py:976`). Значение нигде
не читается как условие запуска: проект с `sandbox: required` исполняется
без изоляции и без предупреждения. По решению Оператора (ТЗ; решения эпика
E01M6XF2S9HW3XZF4Q734444JSZ №8 и №10 от 30.11.2026; `ANSWER-1.md`;
поправка 30.11.2026 к ADR-0023, которую Оператор вносит отдельно), пока
песочница отложена, допустимы только `off` или отсутствие поля; любое
иное значение — отказ проверки записи со ссылкой на
`docs/deferred/untrusted-project-isolation.md`.

Ссылки на строки — по коду `main` (d630269a/4a90f245); рабочая копия
задачи может отставать от `main`.

## Требования
1. Проверка записи проекта — и записи локального слоя, и записи пульта в
   `targets.yaml`: поле `sandbox`, если оно есть, равно `off` (точно, без
   приведения регистра и обрезки пробелов). Иное значение, в том числе
   `required`, — отказ `TargetsError`, текст которого называет имя записи,
   имя поля, значение и содержит «песочница не построена:
   docs/deferred/untrusted-project-isolation.md».
2. Запись без поля `sandbox` — как сейчас: читается, проект исполняется
   без песочницы; в сведённой записи ключа `sandbox` нет, умолчание не
   подставляется. Запись со значением `off` читается, значение в
   сведённой записи — строка `'off'`.
3. `target-set <имя> policy.sandbox <значение>` с недопустимым значением
   отказывает той же проверкой; файл локального слоя не меняется.
4. Новой проверки `doctor` не заводится: ошибка записи видна в `doctor`
   тем же путём, что прочие ошибки записи проекта.
5. Новое правило живёт только в `orchestrator/targets.py` (локальный слой
   — через `merge_local`, `targets.py:522`; запись пульта — через `check`,
   `targets.py:976`); `orchestrator/projects.py` не меняется. Поэтому в
   `cmd_target_set` проверка журнала (`store.db_usable()`,
   `projects.py:441`) остаётся раньше сверки `_target_set_mismatches`
   (`projects.py:446`) и сведения слоя: случай «журнал недоступен»
   по-прежнему отказывает текстом `projects.NO_JOURNAL`. Отказ по новому
   правилу в `target-set` приходит из сверки текстом `TargetsError` в
   строке «сверка не прошла — …». Значение-не-строка или пустое значение
   `policy.sandbox` по-прежнему отказывает текстом, который называет
   `policy.sandbox` (прежней проверкой `targets.py:605-608` либо новым
   правилом, если оно её заменит).
6. Существующие тесты, которые подают `policy.sandbox` произвольным
   значением, правятся по мандату Оператора (`ANSWER-1.md`, раздел
   «Мандат») — ровно девять функций, перечисленных в разделе «Меняемое
   поведение», и ровно так, как там сказано. Поле замены —
   `policy.ref_required`: его значение проверяется только как «непустая
   строка» (`targets.py:1027-1031`), задача ограничений значения этому
   полю не добавляет. Прочие существующие тесты не меняются; если
   какой-то тест вне перечня покраснеет, разработчик эскалирует, а не
   правит его.
7. Тесты задачи — в новом долгоживущем файле задачи
   `tests/test_01m8mjwx6ddabgegdfaagpmgvy_<имя>.py` (имя в нижнем
   регистре), на песочнице с локальным слоем по образцу
   `tests/test_projects_target_set.py` (`initialized_tmp_root`,
   `tests.sandbox.artel_target_entry`); настоящие записи проектов главной
   копии не читаются; каждый тест несёт строку «Ловит мутацию: …».

## Критерии приёмки

AC-1. Правило значения поля `sandbox` вынесено в публичную функцию, на
плоской записи проекта: записи без ключа `sandbox` и записи со значением
`'off'` — пустая строка (отказа нет); значениям `'required'`, `'box'`,
`'OFF'`, `' off'`, `'off '` и любому иному, отличному от `'off'`, —
непустой текст причины, содержащий само значение и подстроку
«песочница не построена: docs/deferred/untrusted-project-isolation.md».
Поверхность решения: orchestrator.targets.sandbox_error(entry: dict) -> str
Размер проверки: малый

AC-2. Локальный слой (требования 1, 2; AC-1 ТЗ), в песочнице:
(а) запись слоя с `policy.sandbox: required` — `targets.load()`
отказывает `TargetsError`, текст которого содержит имя записи, имя поля
точной формой в кавычках (`'policy.sandbox'` либо `'sandbox'`, не
подстрокой `sandbox`, которая есть в пути временного каталога), значение
`required` и «песочница не построена:
docs/deferred/untrusted-project-isolation.md»;
(б) запись со значением `off` — `targets.load()[<имя>]["sandbox"] ==
"off"`, именно строка;
(в) запись без поля `sandbox` — запись читается, в
`targets.load()[<имя>]` ключа `sandbox` нет.
Критерий подключения правила AC-1 к чтению локального слоя (успех и
отказ).
Размер проверки: малый

AC-3. Запись пульта (требование 1; AC-2 ТЗ), в песочнице: запись в
`config.TARGETS` временного каталога со значением `sandbox: required` —
`targets.load()` отказывает `TargetsError`, текст которого содержит имя
записи, имя поля точной формой `'sandbox'` (в кавычках, как в текстах
`check`, не подстрокой), значение `required` и «песочница не построена:
docs/deferred/untrusted-project-isolation.md»; со значением `off` —
запись читается, значение — строка `'off'`. Критерий подключения правила
AC-1 к чтению записи пульта (успех и отказ).
Размер проверки: малый

AC-4. Команда `target-set` (требования 3, 5; AC-3 ТЗ), в песочнице
`initialized_tmp_root`, вызов через `artel.main()`:
`target-set <имя> policy.sandbox required` — команда завершается
отказом, вывод содержит «песочница не построена:
docs/deferred/untrusted-project-isolation.md», файл локального слоя
побайтно прежний, копии файла нет;
`target-set <имя> policy.sandbox off` — команда успешна, в файле слоя у
записи `policy.sandbox` равно `off`. Критерий подключения команды к
правилу AC-1 (отказ и успех).
Размер проверки: средний

AC-5. Форма тестов задачи (требование 7): тесты AC-1–AC-4 лежат в новом
долгоживущем файле `tests/test_01m8mjwx6ddabgegdfaagpmgvy_<имя>.py`
(нижний регистр), каждый тест несёт строку «Ловит мутацию: …», ни один
не читает записи проектов главной копии (`config.TARGETS` и локальный
слой — только во временном каталоге песочницы). Критерий — форма тестов,
решения в нём нет, поэтому без строки поверхности.
Размер проверки: малый

## Меняемое поведение
Мандат Оператора — `ANSWER-1.md`, раздел «Мандат» (строка «Ослабление
тестов разрешено: …», девять элементов `<файл>::<функция>`); матрица
неослабления — там же. Все девять — функции модуля без класса: форма
пункта раздела `путь::Класс::метод` их не выражает, поэтому перечень дан
свободным текстом (требование 6). В каждой функции меняется только
названное; утверждения, проверка байтов файла, отсутствие копий,
параметризация и строки «Ловит мутацию: …» прежние. В строках описания и
«Ловит мутацию» имя `policy.sandbox` меняется на `policy.ref_required`
там, где оно было; сами строки не удаляются.

1) `tests/test_projects_target_set.py::test_comment_after_block_key_refused`
   (строка 44): аргумент `policy.sandbox box` → `policy.ref_required box`.
2) `tests/test_projects_target_set.py::test_hash_without_space_is_value`
   (строка 58): аргумент и ключ утверждения `["policy"]["sandbox"]` →
   `["policy"]["ref_required"]`; значение `a#b` прежнее.
3) `tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py::test_ac3_policy_sandbox_moves_to_top_level`
   (строка 354): поле остаётся `policy.sandbox`; перебор
   `["off", "required", "s" + слово]` → только `"off"`; в описании строка
   «Сценарий» (перечень «`off`, `required` или случайным словом»)
   исправляется на «только `off`», строка «Ловит мутацию» остаётся.
   Параметр `own_runner`, утверждения `expected["sandbox"] == value` и
   `targets.load()[name] == expected` прежние; помощник `profile_pair` не
   меняется. Потерянный перенос `required` и произвольного слова закрывают
   AC-2 (а)–(в).
4) `tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac3_refusals_leave_file_and_no_copy`
   (строка 284): правка только в помощнике `refusal_case` (строка 231), в
   случаях «необъявленный проект», «несводимый слой», «строка с #»,
   «журнал недоступен»: `policy.sandbox` → `policy.ref_required`. Перечень
   девяти случаев параметризации прежний; утверждение
   `projects.NO_JOURNAL in out` для «журнал недоступен» прежнее
   (требование 5).
5) `tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac4_value_read_otherwise_refused`
   (строка 343): три варианта `("policy.sandbox", …)` (строки 337-339) →
   `("policy.ref_required", …)`; значения и три других варианта прежние.
6) `tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac9_comment_in_old_text_refused`
   (строка 450): аргумент `policy.sandbox` → `policy.ref_required`.
7) `tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac9_hash_inside_quotes_not_comment`
   (строка 479): аргумент и ключ утверждения `record["policy"]["sandbox"]`
   → `record["policy"]["ref_required"]`; утверждения о `description.base`
   прежние.
8) `tests/test_01m6phs9xqtppz73v80acgszjs_target_set_key.py::test_ac11_old_form_unchanged`
   (строка 469): аргумент, ключ утверждения и деталь журнала →
   `policy.ref_required` (деталь сохраняет форму «(нет) → …»); утверждения
   о поле токенов, журнале, выводе и одной копии прежние.
9) `tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py::test_ac8_value_key_and_show_forms_unchanged`
   (строка 616): первый шаг и его деталь → `policy.ref_required`; шаги
   `--key`, `--drop-key` и `--show` прежние.

Не меняются, хотя подают `policy.sandbox` (мандат их не покрывает):
`tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac7_role_environment_refused`,
`tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py::test_ac8_old_refusals_unchanged`
и `::test_ac8_usage_tail_refusals` (отказ по числу аргументов раньше
разбора значения, `projects.py:419-425`),
`tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py::test_ac5_format_refusal_names_file_entry_field`
(случай «sandbox не строка», требование 5).

## Оценка объёма и деление
Сработавшие сигналы: файлов зоны ≥ 5 (семь элементов зоны);
`budget_usd` ≥ $30 ($45 — решение Оператора №10, `ANSWER-1.md` п. 4).

Обоснование монолита: правило значения `sandbox` и перевод девяти
существующих функций — одна атомарная смена. Без правила перевод тестов
не нужен; правило без перевода красит пять функций (полный набор `tests/`
ветки не зелёный, гейт мержа задачу не пустит) и снимает мутации ещё у
четырёх. Деление «сначала перевод тестов, потом правило» оставляет между
частями рабочее, но бессмысленное промежуточное состояние и стоит лишнего
прохода гейтов; Оператор выбрал вариант без деления (`ANSWER-1.md`,
вопрос 1 — вариант A). Ядро правки кода — один файл
`orchestrator/targets.py`; остальные элементы зоны — точечные замены
поля в тестах и новый долгоживущий файл задачи.

## Не входит
- Комментарий в `targets.yaml` об отсутствии поля (защищённый путь, правит
  Оператор); правка самого `targets.yaml`.
- Текст поправки 30.11.2026 к ADR-0023 — вносит Оператор отдельно;
  `docs/adr/` в зоны не входит.
- Сама песочница и чтение поля `sandbox` как условия запуска.
- Новая проверка `doctor` (требование 4).
- Правка `orchestrator/projects.py` (требование 5).
- Ограничения значения поля `policy.ref_required`.
- Записи локального слоя главной копии: тесты их не читают, задача их не
  правит. Сверку, что в `.artel/targets.yaml` главной копии нет
  `policy.sandbox` со значением, отличным от `off`, Оператор делает перед
  pin-update (`ANSWER-1.md`, матрица неослабления).
- Правка существующих тестов вне девяти функций раздела «Меняемое
  поведение».
- Зелёный полный набор `tests/` и CI ветки — их держит пульт.

## Материалы
- ТЗ: `tasks/01M8MJWX6DDABGEGDFAAGPMGVY/TZ.md`; ответ Оператора и мандат:
  `tasks/01M8MJWX6DDABGEGDFAAGPMGVY/ANSWER-1.md`.
- `orchestrator/targets.py:605-608` — нынешняя проверка `policy.sandbox`;
  `:522` — `merge_local`; `:930` — `_flatten`; `:976` — `check`;
  `:1027-1031` — проверка `ref_required`.
- `orchestrator/projects.py:419-425`, `:441`, `:446` — порядок проверок
  `target-set` (только чтение).
- `docs/deferred/untrusted-project-isolation.md` — отложенный документ,
  путь которого называет отказ (только чтение).
- Только чтение: `targets.yaml`, `tests/sandbox.py`.
