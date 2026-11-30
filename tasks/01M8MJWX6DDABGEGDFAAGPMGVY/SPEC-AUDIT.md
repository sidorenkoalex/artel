---
task: 01M8MJWX6DDABGEGDFAAGPMGVY
type: spec_audit
author_role: spec_auditor
status: ready
verdict: pass
signals: "а) раздел «Меняемое поведение» непуст; б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_projects_target_set.py::test_comment_after_block_key_refused, tests/test_projects_target_set.py::test_hash_without_space_is_value, tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py::test_ac3_policy_sandbox_moves_to_top_level, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac3_refusals_leave_file_and_no_copy, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac4_value_read_otherwise_refused, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac9_comment_in_old_text_refused, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac9_hash_inside_quotes_not_comment, tests/test_01m6phs9xqtppz73v80acgszjs_target_set_key.py::test_ac11_old_form_unchanged, tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py::test_ac8_value_key_and_show_forms_unchanged; в) пути-признаки (тесты): tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py, tests/test_01m6phs9xqtppz73v80acgszjs_target_set_key.py, tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py, tests/test_01m8mjwx6ddabgegdfaagpmgvy_*.py, tests/test_projects_target_set.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0023."
spec_sha: c74e89193a3c6c565367c68eb69c123333c4d591
schema_version: 5
---

# SPEC-AUDIT: Запись проекта: поле sandbox принимает только off, пока песочницы нет

Проверено по коду `main` (1dfa8179). Между 4a90f245 (от него считаны ссылки
SPEC) и `main` изменился только `orchestrator/targets.py`: коммит 5af34f78e
добавил проверку `no_paths` внутри `check` и константу перед ним. Обе вставки
стоят ниже `:984` либо выше `:976` только на уже учтённое смещение. Все ссылки
SPEC по `main` верны (раздел б). Рабочая копия задачи (7d9b026e) отстаёт от
`main`: там `check` на `:971`, а `where` на `:979`. SPEC это оговаривает
(«рабочая копия задачи может отставать от `main`»).

## ТЗ и SPEC
- ТЗ, требования 1–4, отражены в SPEC, требования 1–4. Требование 5 SPEC —
  условие ANSWER-1 п. 5.4 (порядок проверок `target-set`). Последнее его
  предложение — п. 5.3. Требование 6 — пп. 5.1–5.2 и мандат. Требование 7 —
  ТЗ («Тесты — в новом долгоживущем файле…», «Безопасность тестов») и п. 5.6
  (нижний регистр).
- AC-1…AC-3 ТЗ соответствуют AC-2…AC-4 SPEC. В AC-1 ТЗ «три случая»:
  `required`, `off`, без поля. В SPEC это AC-2 (а)–(в), что шире ТЗ. AC-1
  SPEC (`sandbox_error`) — поверхность решения, которой требует ADR-0032.
  Новым требованием она не считается.
- Решения ANSWER-1: зоны (п. 1) совпадают с `zones` SPEC; бюджет 45 (п. 4) —
  frontmatter; п. 5.5 — AC-1 (`OFF`, ` off`, `off `), AC-3 («поле 'sandbox'»)
  и AC-4 (текст «песочница не построена: …»); п. 5.7 (а)–(в) — AC-2 (а)–(в);
  п. 5.8 — `QUESTIONS.md` в каталоге документов нет.
- Решения гейта SPEC №1 (п. 1: сверка «тогда и только тогда» с выводом
  `sandbox_error({"sandbox": v})` на наборе `off`/`required`/слово/`OFF`/` off`;
  п. 2: случайное имя записи и форма «поле '…'») внесены в общий пункт
  AC-2–AC-4 и в AC-2 (а), AC-3.
- Решения гейта SPEC №2: п. 1 (значение не строка → `'policy.sandbox'`) — это
  AC-2 (г); п. 2 (`targets.layers()`) — AC-3; п. 3 (ссылка `:984`) — общий
  пункт. Противоречий между решениями нет.
- Требований SPEC сверх ТЗ, ANSWER и решений гейта нет.
- Наблюдение вне зоны (не отклонение): комментарий записи пульта
  `targets.yaml:40` («отсутствие поля у проекта означает required»)
  расходится с требованием 2 («без поля — без песочницы»). ТЗ явно выводит
  этот комментарий из задачи: путь защищён, его правит Оператор.

## Факты против кода
Подтверждено по `main`:
- `orchestrator/targets.py:605-608` — единственная проверка `policy.sandbox`:
  непустая строка, текст `поле 'policy.sandbox' — …, не непустая строка`.
- `:522` — `merge_local`. Он зовёт `_check_local_sections` (там `:605`),
  затем `_flatten` и затем `check(name, flat, source, local=True)`. Поэтому
  правило внутри `check` покрывает оба слоя. Текст отказа локального слоя
  при этом несёт путь слоя (`where` на `:527` и `:984`).
- `:930` — `_flatten`, `:936` — `sandbox` копируется, только если поле есть в
  `policy`. Подставленного значения нет, ключ отсутствует (требование 2).
- `:976` — `check`, `:984` — `where = f"…: target '{name}'"`. В `FIELDS`
  (`:41`) поля `sandbox` нет. `:1027-1031` — проверка `ref_required`
  (только непустая строка).
- `:302` — `layers()`: `_repo_entries` (`:279`, там `check`) и
  `_local_entries` (`:289`, там `merge_local`). `:309` — `load()` поверх
  `layers()`. Ключа `sandbox` он не добавляет: только `_with_compose_command`
  и `_with_long_lived_pairs`.
- `orchestrator/projects.py:419-425` — отказы по числу аргументов; `:441` —
  `store.db_usable()`; `:446` — `_target_set_mismatches`; `:468` —
  `targets.layers()` в `_local_layer_for`; `:1024-1047` — `_merge_mismatches`
  зовёт `targets.merge_local` и кладёт `str(exc)` в problems; `:560` — текст
  «target-set: сверка не прошла — …».
- `orchestrator/doctor/cli.py:57` — `doctor.targets.layers()`.
- `targets.yaml:43` — `sandbox: off`. Есть `docs/deferred/untrusted-project-isolation.md`.
- `tests/test_projects_target_set.py:12` — запись песочницы называется `sandbox`.
- Строки девяти функций мандата и четырёх функций, которые не меняются, по
  `git grep` на `main` совпадают с SPEC: 44, 58; 354, 484; 231, 284, 343, 423,
  450, 479; 469; 616, 652, 700.
- `tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py:469-472` и `:507`:
  значения `""`, `1`, `true`, `[a, b]`; утверждение
  `any(field in text …)` с полем `sandbox`. SPEC (AC-2 г) описывает это верно.

Поведение подмножества YAML `yamlmini` проверено опытом на рабочей копии
(`yamlmini.py` в ней совпадает с `main`, чтение без записи):
`off`→`'off'`, `OFF`→`'OFF'`, `" off"`→`' off'`, ` off` без кавычек→`'off'`
(обрезка), `""`→`''`, `5`→`5`, `true`→`True`, `required`→`'required'`.
Это подтверждает требование кавычек для ` off` в общем пункте AC-2–AC-4 и
типы значений AC-2 (г) (пустая строка, число, булево).

Тесты `tests/` на `main`, которые подают `sandbox`/`policy.sandbox` значением,
отличным от `off` (`git grep`): ровно девять функций мандата и четыре
названные функции, которые не меняются. Других нет.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да, малый | `== 'required'` вместо `!= 'off'` (ловят `box`/слово); `strip`/`lower` (ловят `OFF`, ` off`, `off `); текст без значения или без пути отложенного документа; запись без ключа даёт отказ (подставлено умолчание). Поверхность — публичное имя, вход dict, выход str. До кода: `AttributeError` на `targets.sandbox_error`, красный без побочных эффектов. |
| AC-2 | да, малый | Своя проверка в сведении слоя, расходящаяся с `sandbox_error` (сверка «тогда и только тогда» на пяти значениях); правило только для записи пульта (`required` в слое читается); `_flatten` теряет или подменяет значение (`off` не строка, `required` не назван); умолчание `sandbox` в сведённой записи (в); снята или ослаблена прежняя проверка не-строки либо её текст без префикса `policy.` (г). Совпадение по имени записи исключено случайным именем. До кода: (а) красный на `required` (отказа нет), (б)–(в) зелёные (характеризуют прежнее поведение), (г) зелёный по `:605-608`. Сеть, git и подпроцессы не задействованы. |
| AC-3 | да, малый | Правило не подключено к `check` записи пульта; правило в `load()` вместо `check` (ловит `layers()`); своя проверка, расходящаяся с `sandbox_error`; текст без формы «поле 'sandbox'». До кода: красный на `required` у обоих входов. |
| AC-4 | да, средний | Отказ `target-set` по посторонней причине (утверждается текст отложенного документа); файл меняется или копия пишется до сверки; `off` не записывается. До кода: команда на `required` успешна, красный. Внутрипроцессный `artel.main()` в `initialized_tmp_root`, без git и сети. «Средний» — не «большой», обоснование по ADR-0032 не обязательно. |
| AC-5 | да, малый | Файл с верхним регистром (чужой по `guard.is_long_lived_test_path`); тест без «Ловит мутацию»; чтение настоящего `config.TARGETS`. Это форма, строки поверхности нет, причина названа. |

Критерии подключения AC-2 и AC-3 перечисляют состояния решения (успех и отказ
на пяти значениях, отсутствие поля). Утверждение у них — совпадение исхода с
выводом функции на том же входе. AC-4 сверяет исход с фиксированной подстрокой,
а не с выводом `sandbox_error`. Расхождения это не открывает: требование 5
держит `projects.py` неизменным, отказ `target-set` идёт из того же
`merge_local`, а его AC-2 сверяет с функцией. Отклонением это не считаю.

## Зоны
- Зоны SPEC: `orchestrator/targets.py`, пять существующих файлов тестов и
  маска `tests/test_01m8mjwx6ddabgegdfaagpmgvy_*.py`. Они покрывают всё, что
  заставляют менять требования: правило в `targets.py`, перевод девяти функций,
  новый файл. `orchestrator/projects.py`, `targets.yaml`, `tests/sandbox.py`
  и `orchestrator/doctor/cli.py` объявлены только для чтения, менять их не
  требуется.
- Защищённых путей (`config.PROTECTED_PATHS`) в зонах нет. Песочница ролей
  не расширяется.
- Требование 6 разрешает в трёх файлах только перечисленные функции. Гейт
  зон сверяет на уровне файлов, ограничение функций держит гейт неослабления
  (раздел д).

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| девять функций мандата: `policy.sandbox` → `policy.ref_required` (в `test_ac3_policy_sandbox_moves_to_top_level` перебор сужен до `off`) | свойства по строкам матрицы ANSWER-1 (tests/test_projects_target_set.py:44, :58; tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py:354; tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py:284, :343, :450, :479; tests/test_01m6phs9xqtppz73v80acgszjs_target_set_key.py:469; tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py:616) | да: `ref_required` проверяется только как непустая строка (targets.py:1027-1031), мутации функций возвращаются | те же функции после правки; перенос `required` и слова — AC-2 (а)–(в) | ок, мандат ANSWER-1 |
| прежняя проверка `policy.sandbox` — не непустая строка (targets.py:605-608) | отказ с `'policy.sandbox'`, файлом и записью (tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py:484, держит только подстроку `sandbox`) | да | тот же тест без правки и AC-2 (г) (точная форма `'policy.sandbox'`) | ок |
| `check` записи пульта получает правило `sandbox` | запись пульта `sandbox: off` читается (targets.yaml:43) | да | AC-3 (`off` через `load()` и `layers()`) | ок |
| то же: чтение записей командами пульта и `doctor` через `layers()` | отказ записи виден `doctor` прежним путём (doctor/cli.py:57, строка `targets-yaml`) | да | AC-3 через `layers()`; отдельного теста `doctor` нет, требование 4 запрещает новую проверку | ок |
| порядок проверок `target-set` | «журнал недоступен» → `projects.NO_JOURNAL` (tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py:284, случай в `refusal_case` :231) | да: `projects.py` не меняется (требование 5) | тот же тест после перевода | ок |
| четыре функции, которые не меняются, хотя подают `policy.sandbox` | отказы раньше нового правила (tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py:423; tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py:652, :700; projects.py:419-425); не строка (:484) | да | те же тесты без правки | ок |
| записи главной копии | команды пульта читают `.artel/targets.yaml` | да, если в нём нет `policy.sandbox` ≠ `off` | не покрыто тестом (ТЗ запрещает читать главную копию); замена — сверка Оператора перед pin-update (ANSWER-1, матрица) | ок при условии ANSWER-1 |
| храповик гейта неослабления | число функций и утверждений не убывает (`test_integrity._ratchet_decline`) | да: переводы ничего не удаляют | гейт на `in_dev -> verifying` | ок |

Раздел «Меняемое поведение» — свободный текст. Строк, начинающихся с «- », в
нём нет, поэтому `guard.behavior_change_lines` пунктов не видит. Литералов
«было/стало» раздел не объявляет. Мандат с точностью до функции — ANSWER-1
п. 2. `python3 scripts/guard.py …/SPEC.md` — «GUARD: ок».

## Пути обхода гейтов
- Правило в `load()` вместо `check`: отказ прятался бы от `target-set` и
  `doctor`. Закрыто AC-3 через `layers()`.
- Своя проверка (`== 'required'`, `strip`, `lower`), формально проходящая
  отдельные случаи: закрыто сверкой «тогда и только тогда» с `sandbox_error`
  в AC-2 и AC-3 и набором AC-1.
- Совпадение формы поля с именем записи: закрыто случайным именем ≠ `sandbox`.
- Замена проверки `:605` новым правилом с текстом `'sandbox'` без префикса:
  закрыто AC-2 (г).
- Правка существующих тестов сверх мандата ради зелёного прогона: требование
  6 предписывает эскалацию; гейт неослабления сверяет находки с девятью
  элементами мандата.
- Обхода, который SPEC оставляет открытым, не нашёл.

## Вердикт
pass — отклонений нет.

Остаточные пробелы третьего визита закрыты решениями гейта №2 и внесены в
SPEC: (1) требование 5 о тексте на значение не строку — AC-2 (г);
(2) подключение к `check`, а не к `load()` — AC-3 через `targets.layers()`;
ссылка `where` — `orchestrator/targets.py:984`. Факты SPEC сверены с `main`
1dfa8179. Поведение `yamlmini` проверено опытом.

Наблюдения (не отклонения):
- `targets.yaml:40`: комментарий о `required` при отсутствии поля
  расходится с требованием 2. По ТЗ он вне задачи, правит Оператор.
- AC-4 сверяет отказ с фиксированной подстрокой, а не с выводом
  `sandbox_error`. Подключение `target-set` к функции держит неизменный
  `projects.py` (требование 5) и AC-2.
