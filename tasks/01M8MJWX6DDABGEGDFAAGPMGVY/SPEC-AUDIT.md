---
task: 01M8MJWX6DDABGEGDFAAGPMGVY
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "а) раздел «Меняемое поведение» непуст; б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_projects_target_set.py::test_comment_after_block_key_refused, tests/test_projects_target_set.py::test_hash_without_space_is_value, tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py::test_ac3_policy_sandbox_moves_to_top_level, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac3_refusals_leave_file_and_no_copy, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac4_value_read_otherwise_refused, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac9_comment_in_old_text_refused, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac9_hash_inside_quotes_not_comment, tests/test_01m6phs9xqtppz73v80acgszjs_target_set_key.py::test_ac11_old_form_unchanged, tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py::test_ac8_value_key_and_show_forms_unchanged; в) пути-признаки (тесты): tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py, tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py, tests/test_01m6phs9xqtppz73v80acgszjs_target_set_key.py, tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py, tests/test_01m8mjwx6ddabgegdfaagpmgvy_*.py, tests/test_projects_target_set.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0023."
spec_sha: 25a72971b7514c496df854341915cebb0875c5a7
schema_version: 5
---

# SPEC-AUDIT: Запись проекта: поле sandbox принимает только off, пока песочницы нет

Проверено по коду `main` (06613620): между 4a90f245 (база ссылок SPEC и
ANSWER-1) и `main` файлы `orchestrator/targets.py`, `orchestrator/projects.py`
и пять тестовых файлов зоны не менялись (`git diff --stat 4a90f245 main` по
ним пуст). Рабочая копия (7d9b026e) отстаёт от `main`, сверка — через
`git show main:<файл>`.

## ТЗ и SPEC
- Требования ТЗ 1–4 → SPEC требования 1–4 дословно; уточнение «точно, без
  приведения регистра и обрезки» (SPEC треб. 1) — из ANSWER-1 п. 5.5 (AC-1:
  `OFF`, ` off`, `off ` — отказ). Расширения сверх ТЗ нет.
- AC-1–AC-3 ТЗ → AC-2, AC-3, AC-4 SPEC; AC-1 SPEC (публичная функция
  `sandbox_error`) — форма поверхности решения по ADR-0032, не новое
  требование.
- Мандат ТЗ «два случая `tests/test_projects_target_set.py`» расширен
  решением эпика №10 и ANSWER-1 п. 1–2 до девяти функций в пяти файлах;
  SPEC «Меняемое поведение» п. 1–9 совпадает с ANSWER-1 п. 5.2 по составу и
  правкам; «Не меняются» — ANSWER-1 п. 5.3. Поле замены `policy.ref_required`
  (п. 5.1), порядок проверок `target-set` (п. 5.4 → треб. 5), имя файла в
  нижнем регистре (п. 5.6 → треб. 7, AC-5, `zones`), закрытие потерь
  `test_ac3_policy_sandbox_moves_to_top_level` (п. 5.7 → AC-2 (а)–(в)),
  `budget_usd: 45` (п. 4) — отражены.
- Решения Оператора на гейте SPEC №1 (решения 1 и 2) внесены: общий пункт
  перед AC-2 (набор `off`, `required`, слово, `OFF`, ` off` в кавычках;
  вход `sandbox_error({"sandbox": значение})`; случайное имя ≠ `sandbox`;
  форма «поле 'sandbox'»/«поле 'policy.sandbox'»), AC-2 (а), AC-3.
- «Не входит» ТЗ (комментарий в `targets.yaml`, песочница, записи главной
  копии) — в SPEC «Не входит»; добавлено «текст поправки ADR-0023 вносит
  Оператор» — ANSWER-1 п. 3.

Расхождений нет.

## Факты против кода
Подтвердилось (main):
- `orchestrator/targets.py:605-608` — проверка `policy.sandbox` «непустая
  строка» в `_check_local_sections`; `:522` — `merge_local`; `:930` —
  `_flatten` (переносит `sandbox` на верхний уровень, `:936`); `:976` —
  `check`; `:1027-1031` — проверка `ref_required` «непустая строка»;
  `:725`, `:769`, `:786` — `ref_required` лишь условие наличия у шаблонов с
  `{ref}`. `policy.ref_required` есть в `LOCAL_FIELDS["policy"]` (`:419`).
- `check` значение `sandbox` записи пульта не проверяет; `targets.yaml:43`
  несёт `sandbox: off`; `yamlmini.scalar` (`orchestrator/yamlmini.py:49-63`)
  читает `off`/`OFF` строкой (булевы — только `true`/`false`), значение без
  кавычек обрезает (`raw.strip()`, `:49`) — утверждение общего пункта о
  кавычках для ` off` верно.
- `merge_local` вызывает `check(name, flat, source, local=True)` (`:556`) —
  правило в `check` охватывает оба слоя; `load()` → `layers()` →
  `_repo_entries` (`check`) и `_local_entries` (`merge_local`).
- `orchestrator/projects.py:419-425` — отказ по числу аргументов до разбора
  значения; `:441` — `store.db_usable()`; `:446` — `_target_set_mismatches`
  → `_merge_mismatches` (`:1024`, `targets.merge_local`, `:1034`) → отказ
  `_target_set_write` текстом «target-set: сверка не прошла — …; файл не
  записан» до `_backup_copy` (`:556-563`) — «копии файла нет» верно.
- Строки девяти функций и помощника: `tests/test_projects_target_set.py:44`,
  `:58`; `tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py:354`;
  `tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py:231`, `:284`, `:343`
  (варианты `:337-339`), `:450`, `:479`; `…_target_set_key.py:469`;
  `…_target_set_block.py:616`; непокрытые `:423`, `:652`, `:700` — верны.
  Запись образца названа `sandbox` (`tests/test_projects_target_set.py:12`).
- `docs/deferred/untrusted-project-isolation.md` существует.
- Doctor: `targets_local_layer_check` (`orchestrator/doctor/cli.py:57`)
  читает `targets.layers()` и показывает `TargetsError` — требование 4
  выполнимо без новой проверки.
- Прочих тестов `tests/` на `main`, подающих `sandbox` значением ≠ `off`,
  нет (`git grep` по `sandbox`); `profile_project(…, sandbox=True)`
  (`tests/test_01m6xhjh6ej8d0br5prngzay8c_size_gate_paths.py:517`) — про
  файл `tests/sandbox.py`, не поле записи. Записи слоя репозитория в
  песочницах (`tests/sandbox.py:1160`, `_PROJECT_TARGET_ENTRY`) поля
  `sandbox` не несут — «отсутствие поля читается» держит весь набор.

Не подтвердилось:
- Общий пункт перед AC-2 (и решение гейта №1, решение 2): «`target
  '<имя>'` в начале текста отказа `check`, `orchestrator/targets.py:983`» —
  строка `where = …: target '{name}'` на `main` — `:984`; на `:983` —
  конец docstring. Смысл верен, ссылка сдвинута на строку.

Утверждений о поведении внешних инструментов (git, ОС) SPEC не несёт —
опыт не требуется.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да; размер малый, поверхность `orchestrator.targets.sandbox_error(entry: dict) -> str` — простые вход/выход | `strip`/`lower` в правиле (`' off'`, `'OFF'` дали бы пустую строку); проверка только `== 'required'` (`'box'` прошёл бы); отказ на записи без ключа; текст без значения или без пути отложенного документа. До кода — `AttributeError`, красный, безопасно |
| AC-2 | да; малый | правило не подключено к сведению слоя; своя проверка, расходящаяся с `sandbox_error` (iff по набору из пяти значений); `_flatten` теряет/подменяет значение до проверки (отказ на `required` не назовёт `required`); `off` → не строка; подстановка умолчания при отсутствии поля; текст не называет поле (имя записи случайное ≠ `sandbox`). До кода — (а) красный (нет `sandbox_error`), (б)/(в) зелёные как страж прежнего поведения |
| AC-3 | да; малый | правило не подключено к записи пульта; своя проверка, расходящаяся с `sandbox_error`; текст без «поле 'sandbox'». **Не ловит**: правило в `load()` после `layers()` вместо `check` — см. «Пути обхода» п. 2 |
| AC-4 | да; средний (команда через `artel.main()` в `initialized_tmp_root`) | `target-set` пишет файл при недопустимом значении; копия создаётся до сверки; отказ по посторонней причине (утверждается текст «песочница не построена: …»); `off` не записывается. До кода: `required` записывается во временный слой — тест красный, процессов и git против настоящих репозиториев нет |
| AC-5 | да; форма | файл задачи вне `tests/test_01m8mjwx6ddabgegdfaagpmgvy_*.py`, верхний регистр (guard `is_long_lived_test_path`), тест без «Ловит мутацию», чтение записей главной копии. Строки поверхности нет — причина названа |

Отсутствие поля в записи пульта (состояние решения «нет ключа») AC-3 не
перебирает; мутацию «запись пульта без `sandbox` — отказ» ловит весь
набор `tests/` (песочницы пишут запись артели без поля) — не отклонение.

Отклонение 1: требование 5 («значение-не-строка или пустое значение
`policy.sandbox` по-прежнему отказывает текстом, который называет
`policy.sandbox`», SPEC.md, требование 5, последнее предложение) не
утверждается ни одним AC. Единственный страж —
`tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py:484` (случай «sandbox
не строка», `:469-472`) — проверяет только подстроку `sandbox`
(`fields == ["sandbox"]`, `:507`). Мутация «проверка `:605-608` снята,
не-строку отвергает `sandbox_error` в `check` текстом «поле 'sandbox'»»
нарушает требование 5 и проходит все тесты.

## Зоны
- `zones` SPEC: `orchestrator/targets.py`, пять тестовых файлов и маска
  `tests/test_01m8mjwx6ddabgegdfaagpmgvy_*.py` — покрывают всё, что
  заставят менять требования (ядро — один `targets.py`; `projects.py` не
  меняется по требованию 5, и правка не нужна: `target-set` доходит до
  правила через `merge_local`).
- Защищённых путей среди зон нет (`targets.yaml`, `docs/adr/` — вне зон,
  «Не входит»). Песочница ролей не расширяется.
- Карта `docs/codebase-map.md` — правка `*.py` в `orchestrator/`/`tests/`
  требует регенерации (conventions-core); путь в `zones` не назван, но
  карту на merge чинит оркестратор — не отклонение.

## Матрица неослабления
Матрица ANSWER-1 (на неё ссылается SPEC «Меняемое поведение») — по строке
на каждую из девяти функций, на непокрытые мандатом
`test_ac7_role_environment_refused`, `test_ac8_old_refusals_unchanged`,
`test_ac8_usage_tail_refusals`, `test_ac5_format_refusal_names_file_entry_field`,
на запись без поля, на чтение записей главной копии и на храповик. Сверка:

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| девять функций — перевод на `policy.ref_required`, у `test_ac3_policy_sandbox_moves_to_top_level` перебор → `off` | правила комментария/значения/`#`/журнала `target-set`, перенос `policy.sandbox` (строки — раздел «Факты») | да; перенос `required`/слова заменён отказом | те же функции после правки; AC-2 (а)–(в) | ок — мандат ANSWER-1 |
| четыре функции вне мандата | отказ раньше разбора значения / формат не-строки | да — отказ наступает раньше правила или прежней проверкой | те же тесты без правки (`…_target_set.py:423`, `…_block.py:652`, `:700`, `…_local_layer.py:484`) | ок |
| текст отказа на не-строку `policy.sandbox` (требование 5) | `targets.py:605-608`, утверждается лишь подстрокой (`…_local_layer.py:507`) | зависит от реализации | не покрыто по форме «policy.sandbox» | отклонение 1 |
| правило в `check` записи пульта (требование 5) | — | новое | AC-3 только через `load()` | отклонение 2 |
| чтение записей главной копии после мержа | отказ записи останавливает команды пульта | да при отсутствии `policy.sandbox` ≠ `off` | не покрыто тестом — условие Оператора перед pin-update (ANSWER-1) | ок при условии |

Состав мандата сверен по коду: пять функций краснеют от правила (подают
слово/`a#b`/`required` и ждут успеха), четыре теряют свою мутацию (отказ
дало бы правило `sandbox`); прежние визиты аудита и независимая проверка
ANSWER-1 подтвердили то же прогоном. Прочих затронутых тестов нет
(раздел «Факты»). Раздел «Меняемое поведение» — свободный текст без строк
«- » по ANSWER-1 п. 2 (функции модуля форму `путь::Класс::метод` не
выражают); смены литералов утверждений в нём нет — только аргументы и
ключи; сужение перебора в `test_ac3_policy_sandbox_moves_to_top_level` —
по мандату.

## Пути обхода гейтов
1. Снять прежнюю проверку `targets.py:605-608` и отдать не-строку правилу в
   `check` — текст «поле 'sandbox'» вместо «policy.sandbox»; зелено
   (отклонение 1).
2. Для локального слоя правило должно жить в `merge_local`/`check`: иначе
   краснеет AC-4 (`target-set` сводит слой `merge_local` напрямую,
   `orchestrator/projects.py:1034`). Для записи пульта такого стража нет:
   правило в `targets.load()` после `layers()` проходит AC-3 (он читает
   только `load()`), но `targets.layers()` (`projects._local_layer_for`,
   `orchestrator/projects.py:468`; `targets_local_layer_check`,
   `orchestrator/doctor/cli.py:57`) запись пульта с `sandbox: required`
   примет. Место правила требование 5 называет (`check`, `targets.py:976`),
   а AC-3 его не утверждает. Закрыть можно так: в AC-3 к `load()`
   добавить `targets.layers()` или `targets.check(<имя>, <запись>)`
   (отклонение 2).
3. Иных путей (правка `projects.py`, тестов вне перечня, `targets.yaml`)
   гейт зон и гейт неослабления не пропустят: `projects.py` вне `zones`,
   мандат перечисляет функции поимённо.

## Вердикт
concerns — SPEC можно вести дальше; два отклонения критериев и одна
неточная ссылка решаются Оператором на гейте (уточнением AC) или
принимаются как есть:

1. SPEC.md, требование 5 (последнее предложение) — свойство «отказ на
   не-строку/пустое значение называет `policy.sandbox`» без AC; страж
   `tests/test_01m5scgsqn0at0b07h7m9803ra_local_layer.py:507` проверяет
   только подстроку `sandbox`. Предложение: в AC-2 случай «`policy.sandbox`
   — пустая строка/число/булево» с утверждением подстроки «'policy.sandbox'»
   либо снять это предложение требования.
2. SPEC.md, AC-3 — подключение к записи пульта утверждается только через
   `targets.load()`; правило в `load()` вместо `check`
   (`orchestrator/targets.py:976`, требование 5) проходит, хотя
   `targets.layers()` (`orchestrator/projects.py:468`,
   `orchestrator/doctor/cli.py:57`) запись не отвергнет. Предложение:
   AC-3 сверяет и `targets.layers()` (или `targets.check`).
3. SPEC.md, общий пункт перед AC-2 (и решение гейта №1, решение 2) —
   ссылка `orchestrator/targets.py:983` на `target '<имя>'`; на `main` —
   `:984`. Косметика.
