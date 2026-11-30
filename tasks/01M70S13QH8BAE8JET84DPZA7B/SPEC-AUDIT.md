---
task: 01M70S13QH8BAE8JET84DPZA7B
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac2_executor_runs_request_and_wait_reports_acceptance, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac3_role_suite_run_request_and_executor_report, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac4_wait_reports_queue_position_and_running_without_old_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac8_foreign_task_id_refused_then_own_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac9_plank_file_outside_task_refused_then_plank_file_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac10_extra_key_or_unknown_kind_refused_then_fixed_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac11_request_queued_before_step_refused_after_start_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac12_requests_left_at_step_end_get_step_over_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac14_step_end_interrupts_child_and_child_tears_down, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac16_second_request_starts_after_first_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac18_gate_plank_run_red_despite_green_request_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac21_direct_compose_run_in_role_refused, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac22_fallback_ps_and_down_only_own_child_project, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac25_planted_full_request_refused_for_developer_step, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac26_executor_refuses_request_of_pytest_own_task; в) пути-признаки (тесты): tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py, tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_compose_record_line.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_role_env_compose.py, tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py, tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py, tests/test_01m70s13qh8bae8jet84dpza7b_*.py, tests/test_doctor_compose_stands.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032."
spec_sha: 19bc001727859edffe21b69a8f4b5239bc5063bf
schema_version: 5
---

# SPEC-AUDIT: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

Восьмой круг. Проверены: SPEC `19bc0017`, ТЗ, ANSWER-1, решения гейта №1–№7, код `origin/main` `30496b05`
(рабочая копия стоит на базе `1ab39a6e2`, поэтому код сверялся командой `git show origin/main:<путь>`).
Опыт с git ставился во временном каталоге вне репозиториев пульта, у каждого вызова был предел времени.

## ТЗ и SPEC
- Требования ТЗ 1–4 и критерии ТЗ AC-1…AC-4 перенесены в SPEC: требования 1–4, AC-1/AC-2 (отказ, журнал `docker` пуст, файла окружения нет), AC-3 (каталог-префикс и точный путь), AC-4 (уборка во всех выходах), AC-5 (`doctor`, в том числе без `docker`). Расширение задачи (`compose_file`, ссылки, версия правила, проверки git, требования 9–14) опирается на решения эпика №11–№13 и решения гейта №1–№7. Сверх ТЗ и решений в SPEC ничего нет.
- Решение №7.1 внесено: строки мутации «содержимое сверяется с HEAD рабочей копии, а не с веткой задачи в клоне» в AC-2, AC-6 и AC-8 нет. Эта фраза осталась только в «Материалах» (SPEC.md:849), где описано само снятие.
- Решение №7.2 внесено: требование 14 (SPEC.md:256-268), случай именованного канала в AC-6 (SPEC.md:476-481), исключение в требовании 4, расширение принятого риска в «Не входит» (SPEC.md:716). Но в «Чем проверяется» решения №7.2 назван только случай `compose_file`, а SPEC распространил требование 14 и на `env_file`, не добавив для него критерия. Это отклонение 1 ниже.
- Решение №7.3 внесено: случай (м) в AC-2, AC-6 и AC-8 разбит на три подслучая; запрет отката на HEAD рабочей копии записан в требовании 13.
- Мандат ANSWER-1 (15 функций седьмого файла) совпадает с требованием 5 и с `zones`: правится только строка `no_paths` константы `PROJECT_HEAD`.

## Факты против кода
Подтвердилось на `30496b05`:
- `orchestrator/acceptance.py:1821` — `_compose_prepare`. Проверка `ls-files --error-unmatch` по `compose_env_file` — на :1826, `is_file` шаблона — на :1836 (в SPEC :1829-1833 по `4a90f245`, сдвиг на +6 там же оговорён). Копия `shutil.copyfile` стоит до `try`.
- `orchestrator/acceptance.py:1878` — `_compose_report_run`. Порядок отказов: окружение роли → `task_id` → `DOCKER_HOST` → `find_docker` → `_own_cwd` → workdir → argv → `_compose_prepare` → сокеты → `config`. `finally` убирает отчёт и `holder`, файл окружения не убирает. Утверждение требования 3 о коде верно.
- `orchestrator/acceptance.py:1376-1386` — `COMPOSE_OVERRIDE_RULE` «3: …». `:1388` — `_COMPOSE_KEY_FIELDS`. `:1690` — `_inside_tree`. `:2024` — `_report_run`.
- `orchestrator/acceptance.py:3118-3123` — образец чтения ветки: при пустом ответе базы он откатывается на `current_branch(code_dir)`. Значит, запрет отката в требовании 13 по существу нужен.
- `orchestrator/workspace.py:250` (`path(task_id, target)`), `:494` (`on_task_branch`). `orchestrator/repo_context.py:78/85/111`. `orchestrator/config.py:884` (`is_protected_path`).
- `orchestrator/store.py:343` — `db_usable` смотрит наличие `config.DB` и таблицы `tasks`. `:1197` — `task_branch` возвращает «» для отсутствующей строки. Три подслучая (м) различимы и в песочнице достижимы (подменой `config.DB`).
- `orchestrator/doctor/project_checks.py:768-785` — в `compose_record_checks` сначала пропуск в окружении роли, затем `find_docker`, затем `DOCKER_NOT_FOUND`. Требование 2 и AC-5 этому соответствуют.
- `orchestrator/gitcmd.py:1698` — `in_repo` = `git("-C", repo, …)`. `:1490` — `subprocess.run` **без `timeout`**, `text=True`. Этот факт важен для отклонения 1.

Проверено опытом (git, временный каталог):
- Случай (л): `core.worktree=../..` записан в общую конфигурацию клона из рабочей копии. На рабочей копии это не сказывается: `ls-files -v` даёт `H deploy/env.template`, `ls-tree HEAD` отдаёт настоящую запись, `symbolic-ref -q HEAD` = `refs/heads/task/x`, `--git-common-dir` указывает на `.git` клона, `refs/replace` пуст. Значит, проверки требований 9, 11 и 12 случай не отсекают, и он доходит до требования 13. В клоне `ls-tree` без `--full-tree` читает запись с префиксом `repo/` (id = правленому файлу, проверка проходит), а с `--full-tree` — настоящую (id расходится, отказ). Строку «Ловит мутацию: `ls-tree` в клоне без `--full-tree`» случай (л) ловит.
- `hash-object --no-filters` в клоне по абсолютному пути файла рабочей копии вне клона работает.
- `git hash-object --no-filters -- <именованный канал>` висит: прервано пределом в 3 с.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да, малый; поверхность `compose_protection_refusal` — простые значения | простой префикс вместо `is_protected_path` (маски `**/<имя>`, `<каталог>/**`); литерал без `realpath` (ссылка под перечнем на файл вне перечня или вне дерева); `None`/пустое имя пропускаются |
| AC-2 | да, средний | нет проверки шаблона; отслеживаемость вместо HEAD; доверие флагам индекса; нет `--literal-pathspecs`/`--no-replace-objects`; `diff` вместо сравнения id; нет проверки режима; нет проверки `refs/replace` или принадлежности клону; `rev-parse --abbrev-ref` вместо `symbolic-ref` (к); нет `--full-tree` (л, подтверждено опытом); откат на HEAD при пустой ветке (м). Красная фаза: отказа нет, тест красный, зависаний нет |
| AC-3 | да, средний | лишний отказ при защищённых путях (каталог-префикс, точный путь) |
| AC-4 | да, средний | уборка только в `try` или по веткам. Список исходов неполон — отклонение 1 |
| AC-5 | да, средний | проверка только в ветке `docker is None` (ловит (в)); проверка раньше пропуска в окружении роли (ловит (а)) |
| AC-6 | да; средний, случай канала — большой, с обоснованием | то же, что AC-2, для `compose_file`, плюс «тип файла не проверяется до чтения». Красная фаза случая канала: на коде main подменённый `docker` канал не читает, прогон доходит до итога — тест красный без зависания; с кодом без требования 14 зависание обрывает предел дочернего процесса (30 с) |
| AC-7 | да, малый | версия не поднята; новые слова не названы; ключ итога не меняется |
| AC-8 | да, средний | поиск ключа только на нулевом отступе; `env_file` по выводу без `--no-interpolate`; путь вне дерева или с переменной пропускается; простой префикс; сбой второго `config` проглочен; проверки git для `env_file` — как в AC-2. **Требование 14 для `env_file` случаем не задано** — отклонение 1 |
| AC-9 | да, малый; поверхность — простые значения | граница слова (`x-include:`, `a.extends:`, `\b`); ключ только в блочной форме |
| AC-10 | да, малый; поверхность — простые значения | лишний ключ элемента; `$EFV`; `..`; `required: false`; `format: raw` |

Состояния, в которых команда принимает решение, у критериев подключения перечислены: AC-2 — рабочая копия и дерево мержа; AC-5 — роль, нет `docker`, есть `docker`. Утверждения сформулированы как «текст содержит вывод функции решения на том же входе». Строка «Размер проверки» есть у всех десяти критериев. Строки поверхности нет у AC-4 и AC-7, и у обоих написано почему.

Следствие требования 14 для шаблона (SPEC.md:263-265): прежний отказ «шаблона нет» (`is_file`, acceptance.py:1836) сам ложен для канала, каталога, устройства и при `OSError`. Поэтому проверка требования 14 для шаблона вне гонки недостижима, и тестом её мутацию не поймать. Это не отклонение — проверка безвредна и закрывает окно гонки; заметка для ревью.

## Зоны
`zones` покрывают `orchestrator/acceptance.py`, `orchestrator/doctor/project_checks.py`, новый файл задачи и семь файлов записей песочниц. Требования ничего вне зон менять не заставляют: `repo_context`, `config`, `project_profile`, `store`, `workspace`, `gitcmd` нужны только для чтения. Защищённые пути (`skills/`, `templates/`, `gates.yaml` и т. п.) не затронуты, песочница ролей не расширяется. Есть ещё два файла с записями `compose_env_template`: `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_record.py` и `tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py`. Ни `report_run`/`run_plank`, ни `doctor` они не зовут (проверено поиском по `origin/main`), правки не требуют.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `no_paths` записей песочниц в семи файлах требования 5 | записи вымышленных проектов; ни один тест не утверждает пустой `no_paths` | да | те же тесты с прежними утверждениями | ок, мандат ANSWER-1 и решения №1.1, №1.2 |
| 15 функций `role_requests.py` (мандат) | исполнитель доходит до `docker run` | да | те же функции | ок при условии: дифф — только строка `no_paths` (`PROJECT_HEAD`) |
| `_compose_prepare` и `_compose_report_run` — новые отказы до `docker` | прежние отказы и их порядок (acceptance.py:1878-1924) | да, требование 4 (одно исключение — отсутствующий `compose_file`) | существующие тесты `compose_run.py`, `tree_bounds.py`, `compose_docker.py`, `compose_init.py`, `role_requests.py`: шаблон и `compose_file` закоммичены, обычные файлы, без `env_file`, `refs/replace` пуст; дерево прогона — корень песочницы, кроме `role_requests.py` (рабочая копия на ветке, задача в БД с веткой) | ок |
| `compose_record_checks` | `skip` в роли первым, `DOCKER_NOT_FOUND` (project_checks.py:781-785) | да | `compose_record_line.py` и AC-5 | ок |
| `COMPOSE_OVERRIDE_RULE` 3 → 4 | `test_01m70s01r1h22m9eeyc2atxsng_override_rule.py` (номер > 2, `+init`), `tree_bounds.py::test_ac10_override_rule_new_version` | да, при условиях требования 8 | те же тесты и AC-7 | ок |
| `finally` `_compose_report_run` — уборка файла окружения | уборки нет | появляется | AC-4 (без исхода по требованию 14 для `env_file` — отклонение 1) | ок при условии отклонения 1 |
| проверка типа файла `env_file` (требование 14) | нет | появляется | **не покрыто** тестом | отклонение 1 |

Раздела «Меняемое поведение» в SPEC нет. Смен ожидания существующих тестов нет, есть только правка записей по мандату.

## Пути обхода гейтов
1. Исполнитель может выполнить требование 14 только для `compose_file` (единственный случай с тестом) и пропустить его для `env_file`. Тогда `env_file`, отслеживаемый как обычный файл и подменённый в рабочей копии именованным каналом, проходит `ls-files -v` (метка `H`) и `ls-tree`. После этого `hash-object --no-filters` требований 10 и 13 висит: `gitcmd.git` вызывает git без предела, `orchestrator/gitcmd.py:1490`. Повисает процесс пульта — при прогоне по запросу роли это исполнитель запросов, при прогоне гейта приёмки — переход задачи. Ни AC-8, ни AC-4 эту мутацию не ловят. Принятый риск в «Не входит» (SPEC.md:714-719) касается только окна гонки после проверки, а не отсутствия самой проверки.
2. Новых способов скрыть правку через git рабочей копии не нашлось. Случаи (а)–(м) и решения №5–№7 закрывают известные; опыт подтвердил случай (л).

## Вердикт
`concerns` — одно отклонение. Оператор может решить его на гейте без возврата аналитику.

1. **Требование 14 для `env_file` без критерия** (SPEC.md:266-268). В AC-8 (SPEC.md:533-540, случаи `env_file`) нет случая «элемент `env_file` под `no_paths` указывает не на обычный файл». В AC-4 (SPEC.md:383-399) нет исхода «отказ по типу файла `env_file`», хотя AC-4 заявляет «каждый выход». Мутация «тип `env_file` не проверяется» тестами не ловится. Последствие опасное: `hash-object --no-filters` на канале висит (подтверждено опытом), а у `gitcmd.git` нет предела (`orchestrator/gitcmd.py:1490`). Варианты:
   - (а) добавить в AC-8 случай «`env_file` — именованный канал в дереве», в той же форме, что канал в AC-6: дочерний процесс, предел 30 с, убийство группы, размер «большой» с тем же обоснованием. В AC-4 добавить исход «отказ по типу `env_file`»;
   - (б) признать требование 14 для `env_file` принятым без теста (ревью сверяет код) и записать это в SPEC.

   Дефолт аудита — (а).
