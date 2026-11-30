---
task: 01M8MJWX6DDABGEGDFAAGPMGVY
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "а) раздел «Меняемое поведение» непуст; б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_projects_target_set.py::test_comment_after_block_key_refused, tests/test_projects_target_set.py::test_hash_without_space_is_value, tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py::test_ac3_policy_sandbox_moves_to_top_level, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac3_refusals_leave_file_and_no_copy, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac4_value_read_otherwise_refused, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac9_comment_in_old_text_refused, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac9_hash_inside_quotes_not_comment, tests/test_01m6phs9xqtppz73v80acgszjs_target_set_key.py::test_ac11_old_form_unchanged, tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py::test_ac8_value_key_and_show_forms_unchanged; в) пути-признаки (тесты): tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py, tests/test_01m6phs9xqtppz73v80acgszjs_target_set_key.py, tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py, tests/test_01m8mjwx6ddabgegdfaagpmgvy_*.py, tests/test_projects_target_set.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0023."
spec_sha: 6c4ce9114e5735874dfe96bb64f953c4d94c3138
schema_version: 5
---

# SPEC-AUDIT: Запись проекта: поле sandbox принимает только off, пока песочницы нет

## ТЗ и SPEC
Требования ТЗ 1–4 есть в SPEC (требования 1–4, SPEC.md:31-44). Критерии ТЗ
AC-1/AC-2/AC-3 есть в SPEC как AC-2/AC-3/AC-4 (SPEC.md:84, :99, :109).
«Каждый тест — со строкой "Ловит мутацию"» и «настоящие записи главной копии
не читаются» — требование 7 и AC-5 (SPEC.md:120).

Расхождения с ТЗ закрыты ANSWER-1:
- зоны шире ТЗ (четыре файла тестов сверх `tests/test_projects_target_set.py`)
  и девять функций вместо «двух случаев» — решение №10, ANSWER-1 п. 1, строка
  «Мандат»;
- `budget_usd: 45` вместо рамки ТЗ $20 — ANSWER-1 п. 4;
- поле замены `policy.ref_required` (ANSWER-1 п. 5.1), точное сравнение без
  `strip`/`lower` (п. 5.5), нижний регистр имени файла (п. 5.6), порядок
  проверок `target-set` (п. 5.4 → требование 5), что теряет
  `test_ac3_policy_sandbox_moves_to_top_level` (п. 5.7 → AC-2 (а)–(в)).

Сверх ТЗ: публичная функция `sandbox_error` (AC-1, SPEC.md:75-82). Это
поверхность решения по ADR-0032, а не новое поведение; отклонением не считаю.
Строку «монолит принят Оператором» Оператор вписывает на гейте (ANSWER-1 п. 4).

## Факты против кода
Код сверен с `main` 4a90f245. Рабочая копия задачи 7d9b026e отстаёт на один
коммит, который добавляет только правило `no_paths`: в ней `check` стоит на
`targets.py:971`, а `ref_required` — на `:1016-1020`.
- `targets.py:605-608` — проверка `policy.sandbox` «непустая строка»
  (`_check_local_sections`): подтверждено.
- `:522` `merge_local`, `:930` `_flatten`, `:976` `check` (main),
  `:1027-1031` проверка `ref_required` (main): подтверждено.
  `merge_local` вызывает `check(name, flat, source, local=True)`
  (`targets.py:556`), поэтому правило в `check` покрывает оба слоя.
- `_flatten` копирует `sandbox` только при наличии (`targets.py:936-940`):
  требование 2 («ключа нет, умолчание не подставляется») держится и сейчас.
- `targets.yaml:43` `sandbox: off`; `yamlmini.scalar` превращает в булево
  только `true`/`false` (`yamlmini.py:57-58`), так что `off` читается
  строкой: подтверждено.
- `projects.py:419-425`: отказ по числу аргументов; `:441`
  `store.db_usable()`; `:446` `_target_set_mismatches`. `_merge_mismatches`
  (`projects.py:1024-1036`) кладёт `str(TargetsError)` в problems, а
  `_target_set_write` (`:560`) печатает «сверка не прошла — …». Подтверждено.
  Формы `--key` (`:638`) и `--from-file` (`:991`, `:1014`) идут через тот же
  `_merge_mismatches`.
- doctor: `targets_local_layer_check` ловит `TargetsError` из
  `targets.layers()` (`orchestrator/doctor/cli.py:57-58`). Требование 4
  выполняется без новой проверки: подтверждено.
- `docs/deferred/untrusted-project-isolation.md` существует (строки 4-5 о
  `sandbox: off`).
- Записи песочницы `tests/sandbox.py` (`_PROJECT_TARGET_ENTRY`, :1119-1127;
  `ARTEL_TEST_PROFILE`) поля `sandbox` не несут, поэтому остальные тесты
  правило не задевает.
- Строки девяти функций (44, 58, 354, 231/284, 343 с вариантами 337-339,
  450, 479, 469, 616) и трёх неменяемых (423, 652, 700; случай :468-472
  функции :484) совпадают с рабочей копией. Эти тесты между копией и main не
  менялись.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да, малый; поверхность — публичное имя, вход dict, выход str | `strip`/`lower` перед сравнением (`' off'`, `'OFF'`); `in ('off', …)` вместо `==`; отказ только на `'required'` (ловит `'box'`); отказ на записи без ключа; текст без значения или без пути документа. Красная фаза: `AttributeError` на импорте имени, без процессов и без побочных эффектов |
| AC-2 | да, малый | правило не подключено к `merge_local`; сведение теряет или подменяет значение (б); подставляется умолчание (в). **Не ловит:** отдельную проверку в чтении слоя, которая расходится с `sandbox_error` на значениях кроме `required`, и (при записи с именем `sandbox`) потерю имени поля в тексте — отклонения 1 и 2 |
| AC-3 | да, малый | правило только в `merge_local`/`_check_local_sections`, без `check`; `off` в записи пульта отвергается. Не ловит то же, что AC-2 (отклонения 1, 2) |
| AC-4 | да, средний (`artel.main()` в `initialized_tmp_root`) | `target-set` пишет файл до сверки; пишет копию при отказе; отказ по посторонней причине (утверждение по тексту отказа); `off` отвергается. Красная фаза: команда проходит, тест красный, всё во временном корне — безопасно |
| AC-5 | да, форма (guard, `test_functions_without_mutation_claim`) | имя файла в верхнем регистре; нет строки «Ловит мутацию»; чтение `config.TARGETS` главной копии |

Средний размер AC-4 обоснован: подключение команды держится только вызовом
команды. Строка поверхности стоит у AC-1. У AC-5 есть фраза, почему её нет.

**Отклонение 1 (SPEC.md:95-97, :105-107).** AC-2 и AC-3 названы критериями
подключения правила AC-1, но утверждают отказ только на `required` и успех на
`off`. Равенства исхода выводу `sandbox_error` на том же входе нет, другие
состояния не перечислены. Пример мутации: в `check` своя проверка
`entry.get("sandbox") == "required"` (или `.strip().lower() != "off"`), а
`sandbox_error` написана верно и проверена в AC-1 отдельно. Все AC-1–AC-5
зелёные, хотя `sandbox: box` или `sandbox: OFF` в записи пульта или слоя
читаются — требование 1 нарушено. Исправление: в AC-2 (а) и AC-3 текст
отказа содержит `sandbox_error(<та же запись>)` (или отказ на случайном
значении кроме `off`, в том числе `'OFF'`).

**Отклонение 2 (SPEC.md:87-88, :102-103).** Имя поля проверяется подстрокой
`'sandbox'` в кавычках. Это защищает от пути временного каталога, но не от
имени записи `sandbox`. Текст `check` начинается с `…: target '<имя>':`
(`targets.py:979`), а образец, который SPEC велит повторить
(`tests/test_projects_target_set.py:12`, `RECORD = "targets:\n  sandbox:…"`),
называет запись именно `sandbox`. С такой записью утверждение выполняется на
`target 'sandbox'`, и мутация «текст отказа не называет поле» проходит. Для
AC-3 то же при записи пульта с именем `sandbox`. Исправление: имя записи
случайное и отличное от `sandbox`, либо утверждение формы `поле 'sandbox'` /
`поле 'policy.sandbox'`.

## Зоны
Зоны (`orchestrator/targets.py`, пять файлов тестов, маска долгоживущего
файла задачи) покрывают всё, что требуют требования 1–7. `docs/codebase-map.md`
(новое публичное имя `sandbox_error`) и `tests/` входят в
`config.COMMON_ZONES` (`orchestrator/config.py:938-939`). Среди зон нет
`config.PROTECTED_PATHS` (`config.py:860-866`). `targets.yaml` и `docs/adr/`
защищены и в «Не входит» вынесены верно. `orchestrator/projects.py` и
`tests/sandbox.py` в зоны не входят и меняться не должны, это подтверждено
кодом выше. Песочница ролей не расширяется.

## Матрица неослабления
Матрица ANSWER-1 (14 строк) покрывает девять функций мандата, четыре
неменяемых функции, чтение записей пультом после мержа и храповик. Проверил
опытом: правило «`sandbox` только `off`» подключено поверх `targets.check`
плагином pytest из каталога документов, код не тронут, плагин убран
`task-rm`. На пяти файлах зоны результат 5 failed / 148 passed. Красные:
`test_hash_without_space_is_value`,
`test_ac3_policy_sandbox_moves_to_top_level` (вариант со случайным
значением), `test_ac9_hash_inside_quotes_not_comment`,
`test_ac11_old_form_unchanged`,
`test_ac8_value_key_and_show_forms_unchanged`. Все пять в мандате. Четыре
неменяемых функции (`test_ac7_role_environment_refused`,
`test_ac8_old_refusals_unchanged`, `test_ac8_usage_tail_refusals`,
`test_ac5_format_refusal_names_file_entry_field`) зелёные.

По коду оставшиеся четыре функции мандата (`test_comment_after_block_key_refused`,
`test_ac3_refusals_leave_file_and_no_copy` через помощник `refusal_case`,
вызываемый только из :309, `test_ac4_value_read_otherwise_refused`,
`test_ac9_comment_in_old_text_refused`) зелёные, но теряют свою мутацию. Под
ней отказ дало бы новое правило. Строки матрицы это верно описывают. Других
тестов с `policy.sandbox` или `sandbox:` в записях в `tests/` нет (поиск
`policy\.sandbox|"sandbox":|sandbox:`).

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| девять функций мандата — перевод на `policy.ref_required` / сужение до `off` | см. матрицу ANSWER-1, строки 1–9 | да; перенос `required`/слова уходит вместе с допустимостью | те же функции после правки + AC-2 (а)–(в) | ок (мандат ANSWER-1) |
| правило `sandbox` в `check` — значения кроме `off`/`required` в чтении записи | сейчас ничем (новое свойство) | — | AC-1 только на функции; подключение — только `required`/`off` | отклонение 1 |
| текст отказа называет поле | `test_ac5_format_refusal_names_file_entry_field` (подстрока `sandbox`, :507) для не-строки | да | AC-2 (а), AC-3 — при записи `sandbox` вакуумно | отклонение 2 |
| неменяемые функции с `policy.sandbox` | tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py:423; tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py:652, :700; tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py:484 | да (опыт: зелёные) | те же тесты без правки | ок |

Раздел «Меняемое поведение» — свободный текст без строк «- », литеральных
пар «было/стало» нет. Это сужение перебора и смена поля, то есть
«смягчение», и его прямо решил Оператор строкой мандата ANSWER-1. Отдельным
отклонением не поднимаю.

## Пути обхода гейтов
- Отклонение 1: правило дублируется в `check` своей логикой. AC-1 проверяет
  правильную функцию, которой чтение записей не пользуется, и гейт приёмки
  пропускает `sandbox: OFF`/`box`.
- Отклонение 2: тесты на записи с именем `sandbox` проходят и без имени поля
  в тексте.
- Через `target-set --key`/`--from-file` правило не обходится: обе формы
  идут через `_merge_mismatches` (`projects.py:638`, `:991`, `:1014`).

## Вердикт
concerns. Факты SPEC о коде верны. Мандат точен и подтверждён опытом: пять
красных функций, все в мандате. Зоны полны. Оператор может закрыть оба
отклонения на гейте уточнением формулировок AC:
1. SPEC.md:95-97, :105-107 (AC-2, AC-3). Критерии подключения проверяют
   только `required`/`off`. Нет равенства исходу `sandbox_error` на том же
   входе или хотя бы отказа на произвольном значении кроме `off`, поэтому
   своя проверка в `check`, расходящаяся с `sandbox_error`, проходит все AC
   (`targets.py:976`).
2. SPEC.md:87-88, :102-103 (AC-2 (а), AC-3). Форма `'sandbox'` в кавычках
   совпадает с `target 'sandbox'`, если запись названа `sandbox`, как в
   образце `tests/test_projects_target_set.py:12`. Нужны случайное имя записи,
   отличное от `sandbox`, или утверждение `поле 'sandbox'`/`поле 'policy.sandbox'`.
