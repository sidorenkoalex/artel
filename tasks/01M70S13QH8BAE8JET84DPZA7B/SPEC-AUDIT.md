---
task: 01M70S13QH8BAE8JET84DPZA7B
type: spec_audit
author_role: spec_auditor
status: ready
verdict: pass
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac2_executor_runs_request_and_wait_reports_acceptance, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac3_role_suite_run_request_and_executor_report, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac4_wait_reports_queue_position_and_running_without_old_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac8_foreign_task_id_refused_then_own_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac9_plank_file_outside_task_refused_then_plank_file_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac10_extra_key_or_unknown_kind_refused_then_fixed_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac11_request_queued_before_step_refused_after_start_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac12_requests_left_at_step_end_get_step_over_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac14_step_end_interrupts_child_and_child_tears_down, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac16_second_request_starts_after_first_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac18_gate_plank_run_red_despite_green_request_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac21_direct_compose_run_in_role_refused, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac22_fallback_ps_and_down_only_own_child_project, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac25_planted_full_request_refused_for_developer_step, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac26_executor_refuses_request_of_pytest_own_task; в) пути-признаки (тесты): tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py, tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_compose_record_line.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_role_env_compose.py, tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py, tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py, tests/test_01m70s13qh8bae8jet84dpza7b_*.py, tests/test_doctor_compose_stands.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032."
spec_sha: 75e24f0014e9d3ff45c0bc322c0cc6012d6057d4
schema_version: 5
---

# SPEC-AUDIT: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

Проверена редакция SPEC `75e24f00` (десятый визит аудита, после решения
Оператора на гейте SPEC №9). Код сверен с `origin/main` `30496b05` (не
сдвинулся; база рабочей копии `1ab39a6e2` старше; номера строк ниже — по
`30496b05`). Дифф SPEC `8c4c68c6` → `75e24f00` (`git diff` двух объектов) —
ровно два места: утверждение о журнале `docker` в случае FIFO `env_file` AC-8
(SPEC:585-592) и «Материалы» о решениях №8 и №9 (SPEC:881-896). Остальной
текст не менялся; выводы прошлого визита по нему перенесены, изменённые места
сверены заново.

## ТЗ и SPEC
- ТЗ п. 1 (защищённость шаблона, контекст `repo_context.resolve`, формула
  `is_protected_path`, закрыто по умолчанию, `docker` не вызывается) —
  требование 1 SPEC; расширено на `compose_file` решениями №1.2 и №3.2
  (правило `realpath`). Соответствует.
- ТЗ п. 2 (`doctor` до поиска `docker`) — требование 2 и AC-5 (три состояния:
  роль, нет `docker`, есть `docker`) по решению №1.6. Соответствует.
- ТЗ п. 3 (уборка копии на любом исходе) — требование 3 и AC-4 (перечень
  выходов по решениям №1.7, №3.1 и №8.1, в том числе новый исход «отказ по
  типу `env_file`», SPEC:390). Соответствует.
- ТЗ п. 4 (прочие отказы без изменений) — требование 4 с единственным
  исключением по решению №2.5 / №7.2. Соответствует.
- ТЗ «Не входит: защита `compose_file`» — снята решением №1.2 (вариант B
  эпика №11), отражено. Требования 6–14 (ключи, `env_file`, версия правила,
  отслеживаемость, HEAD, `refs/replace`, клон, ветка задачи, тип файла)
  в ТЗ нет — все внесены решениями гейта №1.3, №1.5, №2.2, №3.1, №4.1, №5.1–5.3,
  №6.1, №7.2, №8.1, по ним требование SPEC без основания не найдено.
- Мандат ANSWER-1 (15 функций `role_requests.py`, только строка `no_paths`
  `PROJECT_HEAD`) — требование 5 и `zones`. Соответствует.
- Решение №8.1 внесено полностью: случай FIFO для `env_file` в AC-8
  (SPEC:585-592, размер «большой» с обоснованием), исход «каталог на месте
  `env_file`» в AC-4 (SPEC:390-392), строка мутации (SPEC:616-617),
  «Материалы» (SPEC:879-886). Расхождений по решениям №1–№8 не найдено.
- Решение №9.1 внесено дословно: AC-8 (SPEC:588-591) — «вызовов `up` и `run`
  нет, вызовов `config` ровно два…; прочие служебные вызовы `docker` (в том
  числе `context inspect`) утверждением не ограничиваются»; «Материалы»
  (SPEC:884-896). Отклонение 1 прошлого визита снято.

## Факты против кода
Подтверждено на `origin/main` `30496b05`:
- `orchestrator/acceptance.py:1821` `_compose_prepare`; `:1878`
  `_compose_report_run`; вызов `_compose_prepare` — `:1917`; `try` — `:1971`;
  `finally` уборкой копии шаблона не занимается (`:2006-2015`); `:2024`
  `_report_run`; `:1690` `_inside_tree`; `:1376` `COMPOSE_OVERRIDE_RULE`,
  `:1388` `_COMPOSE_KEY_FIELDS`; `:1636` `_compose_config_refusal`;
  `:3118-3123` образец ветки задачи с откатом на HEAD. (SPEC даёт номера по
  `4a90f245` с оговоркой о сдвиге +6 в «Материалах» — оговорка верна.)
- Первый `config` и его отказы, `up`, `rest <= 0`, `run`, итог по отчёту —
  в коде в том порядке, что перечислен в AC-4.
- `_docker_sockets` (`orchestrator/acceptance.py:1566-1591`): при не заданном
  `DOCKER_HOST` вызывает `docker context inspect` раньше первого `config`
  (`:1576-1578`) — утверждение решения №9 верно.
- «Вызовов `config` ровно два» на верной реализации держится: в раннере сейчас
  один вызов `compose … config` (`orchestrator/acceptance.py:1936` в рабочей
  копии; других `"config"`-аргументов `docker` в модуле нет), требование 7
  добавляет ровно второй; FIFO `env_file` отказывается после второго и до `up`.
- `gitcmd.git` без предела времени (`orchestrator/gitcmd.py:1490`), `hash-object
  --no-filters` на именованном канале висит (опыт прошлого визита) —
  основание «большого» размера случаев FIFO верно.
- Утверждения о поведении git (`symbolic-ref`/`--abbrev-ref` при теге,
  `core.worktree=../..` и `--full-tree`, `ls-tree -z` и `normpath`,
  `for-each-ref refs/replace/`, `rev-parse --git-common-dir`) сверены опытом
  во временных каталогах на прошлых визитах; в редакции `8c4c68c6` они не
  менялись.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да, малый, поверхность `compose_protection_refusal` | формула заменена префиксом; литерал без `realpath`; `None`/пустое имя — пропуск |
| AC-2 | да, средний | проверка шаблона пропущена; только `is_file`; отслеживаемость без HEAD; флаги индекса; без `--literal-pathspecs`; `diff` вместо `hash-object`; без `--no-replace-objects`; `refs/replace`; чужой `.git`; `--abbrev-ref`; без `--full-tree`; откат ветки |
| AC-3 | да, средний | новая проверка ложно отказывает защищённой записи (каталог-префикс/точный путь) |
| AC-4 | да, средний | уборка только в ветках возврата или только внутри `try`; пропуск исхода «тип `env_file`» |
| AC-5 | да, средний | проверка только в ветке `docker is None`; проверка раньше `skip` роли |
| AC-6 | да, средний; FIFO — большой (обоснован) | `compose_file` не защищён; тип файла не проверен до чтения; прочие — как AC-2 |
| AC-7 | да, малый | версия не поднята; правило не попало в ключ |
| AC-8 | да, средний; FIFO — большой (обоснован) | ключ только на нулевом отступе; `env_file` по выводу без `--no-interpolate`; вне дерева/переменная/префикс; сбой второго `config` проглочен; тип `env_file` не проверен до сверки |
| AC-9 | да, малый, поверхность `compose_key_refusal` | граница слова не проверяется / по `\b` |
| AC-10 | да, малый, поверхность `compose_env_file_refusal` | лишний ключ элемента; `..`; `required: false`; `format` |

Красная фаза: тесты на подменённом `docker` и песочнице с настоящим git;
случаи FIFO — в дочернем процессе с отдельной группой и пределом 30 с; фильтр
случая (е) — `cat` без вызова git, вызовы git теста с пределом. Рекурсии,
неограниченного порождения процессов и меняющих команд против настоящего
репозитория критерии не задают. Новая форма утверждения AC-8 (случай FIFO
`env_file`) на верной реализации зелёная, а мутацию «тип `env_file` не
проверяется до сверки» по-прежнему ловит: зависание `hash-object` на канале
даёт провал по пределу 30 с, пропуск отказа — `up` в журнале.

## Зоны
`zones` SPEC: `orchestrator/acceptance.py`, `orchestrator/doctor/project_checks.py`,
`tests/test_01m70s13qh8bae8jet84dpza7b_*.py` и семь файлов записей песочниц —
покрывают требования 1–14 (вся логика в `acceptance.py` и `project_checks.py`;
`repo_context`, `config`, `project_profile`, `workspace`, `store`, `gitcmd`
только вызываются). Защищённых путей (`skills/`, `templates/`, `gates.yaml`,
`roles.yaml`, `.github/`) требования не трогают; песочница ролей не
расширяется. `tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py` вне зон
и правки не требует (берёт песочницу `stand`). Отклонений нет.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `no_paths` записей песочниц в `compose_run.py`, `compose_tree_bounds.py`, `compose_record_line.py`, `compose_docker.py` (+ разрешено в `doctor_compose_stands.py`, `role_env_compose.py`) | прогоны и строки `doctor` этих тестов на прежней записи | да — утверждения не меняются | те же тесты | ок по мандату эпика №3/№12 (требование 5) |
| `PROJECT_HEAD` `tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py:84` | 15 функций мандата ANSWER-1 | да | те же функции | ок по мандату ANSWER-1 |
| `_compose_prepare`/`_compose_report_run` (`orchestrator/acceptance.py:1821`, `:1878`): новые отказы до `docker` | прежние отказы и их порядок (`compose_run.py`, `tree_bounds.py`) | да, кроме отсутствующего `compose_file` (требование 4, текст не закреплён) | прежние тесты + AC-2, AC-6, AC-8 | ок |
| `compose_record_checks` (`orchestrator/doctor/project_checks.py:768`) | `skip` роли первым, `DOCKER_NOT_FOUND`, проверки профилей (`compose_record_line.py`) | да | AC-5 + прежние | ок |
| `COMPOSE_OVERRIDE_RULE` (`orchestrator/acceptance.py:1376`) | `test_01m70s01r1h22m9eeyc2atxsng_override_rule.py` (номер > 2, `+init`), `compose_tree_bounds.py::test_ac10_override_rule_new_version` | да при условиях требования 8 | AC-7 + прежние | ок |
| копия шаблона после прогона | не удаляется (`orchestrator/acceptance.py:2006-2015`) | свойство усиливается | AC-4 | ок |

Существующие тесты, вызывающие изменяемые функции (`report_run`, `run_plank`,
`compose_record_checks`), — в перечне требования 5 и решений №1–№8; песочницы
закоммичены, без фильтров, `refs/replace`, флагов индекса и `env_file`;
дерево — корень песочницы, кроме `role_requests.py` (рабочая копия клона на
ветке задачи, строка задачи с веткой). Сломанного теста вне мандата не найдено.
Раздела «Меняемое поведение» в SPEC нет — смен ожидания задача не объявляет.

## Пути обхода гейтов
Новых путей обхода в редакции `75e24f00` не найдено: правка №9 сужает только
утверждение о журнале в одном случае, сохраняя признаки отказа (`up`/`run`
нет, `config` ровно два). Остаются принятыми
Оператором и записанными в «Не входит»: `build`/Dockerfile (решение эпика
№13), окно между проверкой и чтением при прогонах по запросу роли (решения
№5, №7.2), `refs/replace` общего клона для дерева мержа (копилка),
маскировка ключей в защищённом `compose_file`, переиспользование итога после
снятия пути из `no_paths`. Требование 14 для шаблона после `is_file`
поведенчески недостижимо (канал/каталог/`OSError` отвергает прежний отказ
«шаблона нет»), это оговорено в «Материалах» и безвредно.

## Вердикт
pass — отклонений нет.

Единственное отклонение прошлого визита (AC-8, журнал `docker` в случае FIFO
`env_file`) снято решением Оператора №9.1, которое внесено дословно
(SPEC:588-591, SPEC:884-896). Утверждение решения сверено по коду
(`orchestrator/acceptance.py:1566-1582`, `:1936`;
`tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py:386`). Остальной текст
SPEC с прошлой проверенной редакции `8c4c68c6` не менялся; разделы ТЗ и SPEC,
факты, зоны, матрица и обходы отклонений не дали.
