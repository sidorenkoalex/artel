---
task: 01M70S13QH8BAE8JET84DPZA7B
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac2_executor_runs_request_and_wait_reports_acceptance, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac3_role_suite_run_request_and_executor_report, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac4_wait_reports_queue_position_and_running_without_old_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac8_foreign_task_id_refused_then_own_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac9_plank_file_outside_task_refused_then_plank_file_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac10_extra_key_or_unknown_kind_refused_then_fixed_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac11_request_queued_before_step_refused_after_start_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac12_requests_left_at_step_end_get_step_over_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac14_step_end_interrupts_child_and_child_tears_down, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac16_second_request_starts_after_first_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac18_gate_plank_run_red_despite_green_request_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac21_direct_compose_run_in_role_refused, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac22_fallback_ps_and_down_only_own_child_project, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac25_planted_full_request_refused_for_developer_step, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac26_executor_refuses_request_of_pytest_own_task; в) пути-признаки (тесты): tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py, tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_compose_record_line.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_role_env_compose.py, tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py, tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py, tests/test_01m70s13qh8bae8jet84dpza7b_*.py, tests/test_doctor_compose_stands.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032."
spec_sha: b94178e3920a57dd7e38b41fe29c6297007a22c7
schema_version: 5
---

# SPEC-AUDIT: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

Проверялась редакция SPEC `b94178e3` (седьмой круг) против ТЗ, ANSWER-1,
решений гейта SPEC №1–№6 и кода `origin/main` `30496b05` (рабочая копия
стоит на базе `1ab39a6e2`, код читался через `git show origin/main:<путь>`).
Опыты с git и ОС — во временных каталогах вне репозитория пульта, у каждого
вызова предел времени.

## ТЗ и SPEC
- Требования 1–4 ТЗ → требования 1–4 SPEC (SPEC.md:33-73); AC-1…AC-4 ТЗ →
  AC-1, AC-2/AC-3, AC-4, AC-5. Расширения (защита `compose_file`, запрет
  `include`/`extends`, `env_file`, версия правила, отслеживаемость,
  совпадение с HEAD, `refs/replace`, принадлежность клону, ветка задачи) —
  из решений эпика №11–№13 и решений гейта №1.1–№6.2; сверх ТЗ без решения
  ничего не найдено.
- Решения шестого возврата внесены: №6.1 → требование 13 (SPEC.md:201-226),
  оговорка в требованиях 2 (SPEC.md:56-57) и 10 (SPEC.md:196-199), случаи
  (к)(л)(м) в AC-2 (SPEC.md:330-340), AC-6 (SPEC.md:444-454), AC-8
  (SPEC.md:540-550); №6.2 → форма случая (е) во всех трёх критериях.
- Мандат ANSWER-1 (15 функций `…_role_requests.py`) и зона файла — в
  требовании 5 и `zones`. Отклонений по соответствию нет.
- Мелочь: требование 13 стоит в тексте перед 11 и 12 (SPEC.md:201, 227, 235),
  нумерация не по порядку; на смысл не влияет.

## Факты против кода
Подтвердилось (origin/main `30496b05`):
- `orchestrator/acceptance.py:3118-3119` — `store.task_branch(store.db(),
  task_id) if store.db_usable() else ""`; сразу за ним (:3121-3123) образец
  откатывается на ветку под HEAD рабочей копии при пустой ветке (см. вердикт,
  п. 3).
- `orchestrator/workspace.py:494-505` — `on_task_branch` сверяет только
  `rev-parse --abbrev-ref HEAD`; `workspace.py:250` — `path(task_id, target)`
  = `projects_root()/target/worktrees/<id>`.
- `orchestrator/role_git.py:378-381` — отказ только для абсолютного
  `core.worktree`, лежащего вне своей копии.
- `orchestrator/repo_context.py:78/85/111`, `orchestrator/gitcmd.py:1698` —
  верно. `_compose_prepare` :1821, `_compose_report_run` :1878 (порядок:
  роль → id задачи → `DOCKER_HOST` → `find_docker` → … → `_compose_prepare`
  → `_docker_sockets` — первый вызов `docker` после копии, как в AC-4).
- `store.db_usable` (`orchestrator/store.py:343`) — проверка файла и таблицы
  `tasks`; случай (м) выполним выносом `config.DB` в песочнице.
- `tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py:662-671` — задача
  заводится `insert_task` с веткой и `workspace.ensure` (`worktree add -b`,
  `orchestrator/workspace.py:324`): `symbolic-ref -q HEAD` = ветка из БД,
  шаблон и `compose_file` есть в ветке (коммит до `ensure`) — утверждение
  SPEC о неломаемости файла требованием 13 (SPEC.md:809-811) верно.

Опыт (git 2.50.1, временный клон с рабочей копией `worktree add -b task/x`):
- при `git config core.worktree ../..`, поставленном из рабочей копии в
  общую конфигурацию клона, `ls-tree --full-tree -z refs/heads/task/x --
  deploy/env.template` в клоне читает настоящую запись, без `--full-tree` —
  запись `repo/deploy/env.template`; `hash-object --no-filters -- <абс. путь
  файла рабочей копии>` в клоне исполняется и даёт id файла на диске;
  `symbolic-ref -q HEAD`, `rev-parse --path-format=absolute
  --git-common-dir`, `ls-files -v`, `for-each-ref refs/replace/` в рабочей
  копии — как в SPEC. Утверждения требования 13 подтверждены.
- `core.worktree` общей конфигурации и `config --worktree core.worktree
  ../..` при `extensions.worktreeConfig` на `ls-tree HEAD` в самой рабочей
  копии не влияют: она отдаёт настоящую запись (значимо для п. 1 вердикта).
- FIFO (`mkfifo`) на месте файла: `os.path.isfile` — False,
  `open(путь, 'rb').read()` блокируется (дочерний процесс не вернулся за 3 с)
  (п. 2 вердикта).

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | простой префикс вместо `is_protected_path` (маски `**/<имя>`, `<каталог>/**`); литерал поля без `realpath` (ссылки под перечнем); `None`/пустое имя пропускаются |
| AC-2 | да, кроме одной строки мутации | шаблон не проверяется / только `is_file`; отслеживаемость вместо HEAD; флаги индекса; без `--literal-pathspecs`; `diff` вместо сравнения содержимого ((д),(е)); режим записи ((и)); `refs/replace` ((ж)); принадлежность клону ((з), по тексту «оба каталога»); `rev-parse --abbrev-ref` ((к)); `ls-tree` без `--full-tree` ((л)); недоступная БД ((м)). **Не ловится:** «содержимое сверяется с HEAD рабочей копии, а не с веткой задачи в клоне» — п. 1 вердикта |
| AC-3 | да | проверка отказывает защищённому пути (каталог-префикс, точный путь) |
| AC-4 | да | уборка только внутри `try` или пропущена у одной ветки возврата (18 исходов) |
| AC-5 | да | проверка только в ветке `docker is None`; проверка до пропуска роли |
| AC-6 | да, кроме той же строки мутации | то же, что AC-2, для `compose_file`; плюс `environment` в незащищённом `compose_file` |
| AC-7 | да | версия не поднята; ключ не меняется |
| AC-8 | да, кроме той же строки мутации | ключ на нулевом отступе/блочной форме; `env_file` по `config --format json`; вне дерева; переменная; сбой второго `config`; не UTF-8; и случаи git, как AC-2 |
| AC-9 | да | граница слова, `\b` |
| AC-10 | да | лишний ключ элемента; `..`; относительный путь; `required: false` |

Красная фаза: все случаи — песочница с подменённым `docker`, временный git,
фильтр `cat <файл вне дерева>` без вызова git, `core.worktree=../..` в
клоне песочницы (родитель клона — каталог песочницы), вынос БД песочницы;
рекурсии, неограниченного порождения процессов и меняющих команд против
настоящего репозитория нет. «Размер проверки» есть у всех десяти критериев
(больших нет); поверхность — у AC-1, AC-9, AC-10, у AC-4 и AC-7 — фраза,
почему её нет; критерии подключения (AC-2, AC-5, AC-6, AC-8) утверждают
равенство с выводом функции решения на том же входе и перечисляют состояния.

## Зоны
`zones` (SPEC.md:7) покрывают `orchestrator/acceptance.py`,
`orchestrator/doctor/project_checks.py`, файл задачи и семь файлов записей
песочниц. Требование 13 зовёт `store`, `workspace`, `repo_context.clone_path`
— уже импортируемые модули, правки вне зон не нужны. Защищённых путей и
расширения песочницы ролей нет. Отклонений нет.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `no_paths` записи `PROJECT_HEAD` (`tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py:84`) | записи вымышленных проектов, утверждения 15 функций мандата | да | те же функции файла, мандат ANSWER-1 | ок |
| `no_paths` в помощниках записей (`…_compose_run.py:331` `Stand.write_record`, `…_compose_tree_bounds.py:203`, `…_compose_record_line.py:235` `write_record`, `…_compose_docker.py:323`, `test_doctor_compose_stands.py:105`, `…_role_env_compose.py:81`) | записи песочниц, утверждения тестов файлов | да | те же тесты; `…_compose_init.py` берёт `stand` (фикстура не меняется) | ок при условии решения эпика №3/№12 (правится только строка `no_paths`) |
| требование 13: сверка рабочей копии с веткой в клоне | `role_requests.py` прогоняет `compose` в рабочей копии задачи | да — ветка из БД = ветка рабочей копии, файлы в ветке | 15 функций мандата и прочие функции файла | ок |
| `COMPOSE_OVERRIDE_RULE` «3: …» → «4: …» | `tests/test_01m70s01r1h22m9eeyc2atxsng_override_rule.py`, `…_tree_bounds.py::test_ac10_override_rule_new_version`, `…_compose_run.py::test_ac15_key_changes_with_compose_field` | да (`+init` первым, слова сохраняются) | те же тесты, AC-7 | ок |
| текст отказа отсутствующего `compose_file` (требование 4, исключение) | не закреплён тестами (решение №2.5) | да | AC-8 | ок |

Разделов «Матрица неослабления» и «Меняемое поведение» в самом SPEC нет;
матрица — в ANSWER-1, смен вида утверждений задача не несёт.

## Пути обхода гейтов
1. **Зависание гейта через FIFO** (новое, следствие требования 6). Роль в
   рабочей копии заменяет `compose_file` (под `no_paths`) именованным каналом
   (`mkfifo`). Требование 1 его пропускает (путь в дереве и защищён), а
   требование 6 велит пульту читать текст `compose_file` раньше любых
   проверок git (порядок — SPEC.md:157-160) и без предела времени: чтение
   блокируется навсегда (опыт выше), процесс гейта приёмки или исполнителя
   запросов зависает. Раньше файл читал только `docker compose config` под
   `COMPOSE_CONFIG_TIMEOUT_SEC`. Шаблон закрыт прежним `is_file`
   (`acceptance.py` `_compose_prepare`), `env_file` читает `hash-object` в
   git под пределом `gitcmd`. Требование 6 не задаёт «читать только обычный
   файл» (`os.path.isfile` по `realpath`/`S_ISREG`, иначе отказ), AC-8 такого
   случая не имеет.
2. Обход через сборку образа, окно между проверкой и чтением `docker` при
   запросах роли, `refs/replace` общего клона — принятые риски решений
   Оператора (SPEC.md «Не входит»), не поднимаются.
3. Прочие пути (ссылка/флаги индекса/маска/подмена объектов/фильтр/чужой
   `.git`/тег вместо ветки/`core.worktree`) закрыты требованиями 9–13 и
   случаями (а)–(м). Опора на ветку в клоне подтверждена опытом.

## Вердикт
`concerns` — три отклонения, решаемые Оператором на гейте:

1. **Строка мутации, которую не ловит ни один случай** (SPEC.md:342-343,
   456-457, 571-572: «Ловит мутацию: содержимое сверяется с HEAD рабочей
   копии, а не с веткой задачи в клоне»). При действующей проверке
   `symbolic-ref -q HEAD` = `refs/heads/<ветка>` (требование 13) и
   общего каталога git (требование 12) HEAD рабочей копии и
   `refs/heads/<ветка>` клона — один коммит, мутация поведенчески нейтральна:
   в (к) отказ даёт `symbolic-ref`, в (л) `ls-tree HEAD` в рабочей копии
   читает настоящую запись (опыт) — тот же отказ. Автор тестов обязан будет
   написать строку, которую тест не подтверждает. Варианты: снять строку
   из трёх критериев или назвать случай, где HEAD рабочей копии и ветка в
   клоне различаются при прошедших проверках 11–13 (такого случая аудит не
   нашёл).
2. **Требование 6 (SPEC.md:95-107) читает `compose_file` без условия
   «обычный файл»**: FIFO под `no_paths` в рабочей копии вешает процесс
   пульта (Пути обхода, п. 1). Предлагаемая правка: до чтения — отказ, если
   `os.path.realpath(<дерево>/<compose_file>)` не обычный файл; случай AC-8
   «`compose_file` — именованный канал: отказ запуска, журнал `docker`
   пуст» (тест создаёт FIFO во временном дереве; отказ приходит до чтения,
   зависания в красной фазе нет только если тест ставит предел — его форму
   критерий тоже должен назвать, например прогон в дочернем процессе с
   пределом времени).
3. **Требование 13 «ветка пуста» без случая** (SPEC.md:207-209): случай (м)
   проверяет только недоступную БД; БД доступна, а строки задачи нет или
   `branch` пуст — не проверяется. Образец, на который ссылается требование
   (`orchestrator/acceptance.py:3118-3123`), в этом месте откатывается на
   ветку под HEAD рабочей копии — правдоподобная мутация пройдёт тесты.
   Предлагаемая правка: добавить в (м) случай «задача без строки в БД».
