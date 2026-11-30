---
task: 01M70S13QH8BAE8JET84DPZA7B
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

## Подход
Три функции решения (поверхности AC-1, AC-9, AC-10) в `orchestrator/acceptance.py` — чистые, без
git и без записи файлов: `compose_protection_refusal` (оба поля по `realpath` внутри дерева и
`config.is_protected_path` по пути от `realpath` дерева; перечень `None` или пустое имя проекта —
отказ), `compose_key_refusal` (построчный поиск ключа `include`/`extends` с границей слова по
требованию 6, без `\b`), `compose_env_file_refusal` (форма элемента, переменная, дерево, копия
`compose_env_file`, перечень). Одна функция защищённости — для раннера и для `doctor`.

Сверка с git — класс `_ComposeGit`: `refs/replace` (треб. 11), принадлежность рабочей копии клону
(треб. 12, только когда `realpath(tree) == realpath(workspace.path(task_id, project))`),
отслеживаемость `ls-files -v --error-unmatch` с `--literal-pathspecs` (треб. 9), запись
`ls-tree -z` + `hash-object --no-filters` под `--no-replace-objects` (треб. 10); для рабочей копии
задачи — ветка из базы пульта без отката на HEAD, `symbolic-ref -q HEAD`, `ls-tree --full-tree` и
`hash-object` в клоне (треб. 13). Каждый файл — по исходному пути и по пути после `realpath`:
сначала отслеживаемость обоих, затем содержимое обоих.

Порядок в раннере: прежние отказы без изменений → `_compose_paths_refusal` (защищённость → тип
`compose_file` → чтение UTF-8 и ключи → треб. 11–12 → git `compose_file`) → `_compose_prepare`
(прежние отказы «отслеживается»/«шаблона нет» → тип шаблона → git шаблона → копия). Всё после
копии вынесено в `_compose_stand_run`; вызов обёрнут `try/finally`, который удаляет копию на
любом исходе (треб. 3). Второй вызов `config --no-interpolate --format json` — после отказа «нет
сервиса», до `up`; затем `env_file`: решение → тип (`os.stat` + `S_ISREG`) → git.

`doctor`: `_compose_paths_problems` после пропуска в роли и до `find_docker`; при отсутствии
`docker` прежний `DOCKER_NOT_FOUND` дописывается за отказами путей, при `docker` — отказы путей
идут первыми в строке, прежние проверки компонентов не меняются.

`COMPOSE_OVERRIDE_RULE` — версия «4: …» с частью о защищённых путях и ссылках, комментарий
дополнен. Бюджет SPEC не меняется.

ANSWER-2 (сверка по коду `orchestrator/acceptance.py`):
1. Копия шаблона (`_compose_prepare`) пишется во временный файл рядом (`tempfile.mkstemp`, права
   0644) и встаёт на место `compose_env_file` через `os.replace` — переименование заменяет саму
   символьную ссылку, по ней не идёт; цель ссылки вне дерева не меняется. Не `unlink` + `open("xb")`:
   так параллельные прогоны одного дерева сталкивались (`test_ac9_consecutive_and_concurrent_runs_get_distinct_names`
   краснел). Уборка в `finally` `_compose_report_run` — `Path.unlink()` самого пути, не цели.
   Сторож — `tests/test_compose_env_copy.py` (мутация «`shutil.copyfile` поверх пути» красная).
2. `_ComposeGit.file_refusal`: исходный путь — `os.path.normpath`, путь после `realpath` —
   `os.path.relpath` (нормализован); `_content_problem` сравнивает путь записи `ls-tree -z` с
   запрошенным строкой целиком (вывод `-z` без кавычек, строгий UTF-8 — равенство строк = равенство
   байтов).
3. `_regular_file_problem` (`os.stat` + `S_ISREG`) стоит до чтения `compose_file`
   (`_compose_paths_refusal`), до `git.file_refusal` шаблона (`_compose_prepare`) и `env_file`
   (`_compose_env_files_refusal`) — то есть до любого `hash-object`.

## Шаги
1. Функции решения, `_ComposeGit`, встраивание в `_compose_report_run`/`_compose_prepare`,
   второй `config`, уборка копии, версия правила — `orchestrator/acceptance.py`.
2. Проверка путей в строке `doctor` — `orchestrator/doctor/project_checks.py`.
3. Записи песочниц по мандату (только `no_paths`: путь `compose_file` и шаблона записи):
   `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py`,
   `tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py`,
   `tests/test_01m6paj61dp2r2cmm71pj8w0kf_compose_record_line.py`,
   `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py`,
   `tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py` (строка `no_paths` `PROJECT_HEAD`).
   `…_role_env_compose.py` и `test_doctor_compose_stands.py` не тронуты — зелёные без правки.
4. ANSWER-2 п. 1: копия шаблона через временный файл и `os.replace`; сторож
   `tests/test_compose_env_copy.py`.
5. Карта кода `python3 scripts/codebase_map.py`; прогоны затронутых файлов.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 2 |
| 3 | 1 |
| 4 | 1 |
| 5 | 3 |
| 6 | 1 |
| 7 | 1 |
| 8 | 1 |
| 9 | 1 |
| 10 | 1 |
| 11 | 1 |
| 12 | 1 |
| 13 | 1 |
| 14 | 1 |

Прогоны шага (последовательно, `-p no:cacheprovider -p timeout`):
`…dpza7b_protection_rules.py` 48 passed; `…dpza7b_compose_paths.py` 145 passed;
`…dpza7b_compose_fifo.py` 2 passed; compose_run + tree_bounds + record_line + role_env_compose +
doctor_compose_stands + compose_docker + `…_compose_init.py` — 172 passed, 1 skipped (настоящий
Docker); role_requests 32 passed; override_rule + compose_full_suite 23 passed; compose_record +
target_set_block 94 passed. Временные мутации: `ls-tree` в клоне без `--full-tree` — 3 случая (л)
красные; уборка копии снята — 19 случаев AC-4 красные; код возвращён.
После ANSWER-2: `test_compose_env_copy.py` 2 passed; compose_run 72 passed; compose_paths +
compose_fifo + protection_rules + tree_bounds + compose_docker + compose_init + role_requests —
297 passed, 1 skipped.

## Влияние на систему
- Затронут только раннер `compose` и строка `doctor` записи `compose`; прочие раннеры не трогаются.
- Прежние отказы и их порядок не меняются (треб. 4): новые проверки стоят после `_compose_pytest_argv`
  и до прежних отказов `_compose_prepare` о файле окружения не вклиниваются; единственное
  исключение SPEC — отсутствующий `compose_file` теперь отказ требования 14.
- Новая версия правила меняет ключ итога полного набора `compose`: сохранённые до мержа итоги не
  переиспользуются — так и задумано (треб. 8).
- Подключённые проекты на `compose` без защищённых шаблона/`compose_file`/`env_file`, с
  `include`/`extends` или с незакоммиченными файлами начнут получать отказ — сверку до мержа
  делает Оператор («Не входит» SPEC).
- Гейты, лимиты и тесты не ослаблены: в семи файлах песочниц правлена только строка `no_paths`
  записи (мандат ANSWER-1 и решения эпика №3, №11, №12), утверждения не менялись.
- Откат — revert одного merge-коммита.

## Риски
- Окно между проверками и чтением файлов `docker` при прогонах по запросу роли — принятый риск SPEC.
- `gitcmd.git` без предела времени: проверка типа файла (`stat`) стоит до `hash-object`, канал до
  git не доходит.

## Предложения системе
- `pytest -n` в шаге разработчика: воркеры xdist падают «node down» — нигде в скилах не сказано,
  что набор затронутых модулей гонится только последовательно (skills/coding-standards.md, раздел «Тесты»).
