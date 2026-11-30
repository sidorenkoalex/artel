---
task: 01M70S13QH8BAE8JET84DPZA7B
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac2_executor_runs_request_and_wait_reports_acceptance, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac3_role_suite_run_request_and_executor_report, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac4_wait_reports_queue_position_and_running_without_old_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac8_foreign_task_id_refused_then_own_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac9_plank_file_outside_task_refused_then_plank_file_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac10_extra_key_or_unknown_kind_refused_then_fixed_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac11_request_queued_before_step_refused_after_start_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac12_requests_left_at_step_end_get_step_over_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac14_step_end_interrupts_child_and_child_tears_down, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac16_second_request_starts_after_first_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac18_gate_plank_run_red_despite_green_request_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac21_direct_compose_run_in_role_refused, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac22_fallback_ps_and_down_only_own_child_project, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac25_planted_full_request_refused_for_developer_step, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac26_executor_refuses_request_of_pytest_own_task; в) пути-признаки (тесты): tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py, tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_compose_record_line.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_role_env_compose.py, tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py, tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py, tests/test_01m70s13qh8bae8jet84dpza7b_*.py, tests/test_doctor_compose_stands.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032."
spec_sha: 42d58e7eb7665f574f762c66442a7f1397a68db6
schema_version: 5
---

# SPEC-AUDIT: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

Проверенная редакция SPEC — `42d58e7e`: sha содержимого сверен командой
`git hash-object`. Код сверялся по `origin/main` `30496b05`. От `25f393cb`
он отличается только `orchestrator/targets.py`: добавлены `sandbox_error` и
проверка поля `sandbox`, записи compose это не затрагивает. Поэтому номера
строк SPEC (по `4a90f245`, сдвиг +6) сходятся с кодом.

## ТЗ и SPEC
- ТЗ и прежние решения — как в прошлом визите. Требования ТЗ 1–4 и критерии
  ТЗ AC-1…AC-4 перенесены в SPEC: это требования 1–4 и критерии AC-1, AC-2,
  AC-4, AC-5. Расширения сверх ТЗ опираются на решения Оператора: эпика
  №11–№13, гейта №1.1–№3.2 и ANSWER-1.
- Решения четвёртого возврата внесены полностью:
  - №4.1 — две проверки по двум путям, `--literal-pathspecs`, метка
    `ls-files -v`: SPEC.md:136-165 и :166-180, случаи (а)–(г) в AC-2, AC-6 и
    AC-8;
  - №4.2 — форма элемента `env_file` с набором ключей {`path`, `required`,
    `format`}: SPEC.md:106-127 и AC-10;
  - №4.3 — `compose_file` как ссылка на файл вне дерева: AC-6.
- Противоречий между решениями нет. Требований сверх ТЗ и решений в SPEC нет.

## Факты против кода
Всё ниже подтверждено по `origin/main` `30496b05`.

`orchestrator/acceptance.py`:
- `COMPOSE_OVERRIDE_RULE` — :1376, начинается с «3: »; `_COMPOSE_KEY_FIELDS` — :1388.
- `_inside_tree` — :1690.
- `_compose_prepare` — :1821: `ls-files` по `compose_env_file` — :1826, `is_file` шаблона — :1835, копия — :1847.
- Вызов `_compose_prepare` стоит до проверки сокетов `_docker_sockets`. Значит, отказ по сокету идёт после копии, как и перечислено в AC-4.
- `project_dir` — это `compose_file.parent`.
- `finally` убирает отчёт и `holder`, но не файл окружения.

Прочий код:
- `orchestrator/gitcmd.py:1698` `in_repo`: вызов `git -C <дерево> *args`. Поэтому `--literal-pathspecs` встаёт глобальной опцией перед подкомандой — форма требований 9–10 исполнима.
- `orchestrator/doctor/project_checks.py:768` `compose_record_checks`: пропуск в окружении роли — :781, `find_docker` — :783.
- `orchestrator/fsm_advance.py`: в `in_dev` гейт зон (:852) стоит раньше прогона приёмки (:909). Закоммиченная правка защищённого пути отсекается до прогона гейта.
- `orchestrator/role_git.py:56-69`: `update-index` входит в `BUILTINS`. Обёртка git роли в своей рабочей копии отказывает только в `clean` и в вызовах git из значений pager, fsmonitor и псевдонимов (:312-323, :337-388). Утверждение решения №4.1 верно.

Опыт git во временном каталоге вне репозитория пульта (python3, предел 20 с на вызов) подтверждает утверждения SPEC.md:146-158 и :560-580:

| Случай | `ls-files -v` | `diff --quiet HEAD` |
|---|---|---|
| чистый файл | 0, `H` | 0 |
| `--assume-unchanged` и правка | 0, `h` | 0 |
| `--skip-worktree` и правка | 0, `S` | 0 |
| `deploy/[e]nv.template` с `--literal-pathspecs` | 1 | — |
| `deploy/[e]nv.template` без `--literal-pathspecs` | 0, `H deploy/env.template` | — |
| ссылка без коммита, исходный путь | `H` | 1 |
| ссылка без коммита, путь после `realpath` | `H` | 0 |
| путь через незакоммиченную ссылку на каталог | 1 | — |
| `chmod` | — | 1 |

Последние два случая закрыты по умолчанию: отказ.

**Новое, опровергает полноту требования 10.** В git есть два механизма,
которые скрывают правку от `diff --quiet HEAD`. Метка `ls-files -v` их не
видит.
- **`git replace`** (без коммита): `hash-object -w` правленого файла, затем
  `git replace <blob из HEAD> <blob правки>`. Результат: `ls-files -v` →
  `H`, `--literal-pathspecs diff --quiet HEAD` → 0, а `status` показывает
  `M`. С глобальной опцией `--no-replace-objects` тот же `diff` → 1.
  Подкоманду `replace` обёртка роли не отклоняет (`role_git.py:65`,
  `main()`).
- **Чистящий фильтр.** Роль кладёт в рабочую копию неотслеживаемый
  `.gitattributes` вида `e.env filter=x` и ставит `git config
  filter.x.clean "/bin/cat <копия исходного файла>"`. Значение не вызывает
  git, поэтому `_command_refusal` его пропускает. Результат: `diff --quiet
  HEAD` → 0 при `status` `M`. В опыте `attributes` лежал в
  `.git/info/attributes`; неотслеживаемый `.gitattributes` рабочей копии
  git читает так же.

**Вне зоны задачи.** Ссылка `refs/replace`, созданная в рабочей копии
задачи, лежит в общем каталоге git клона. Её подхватывает любая новая
выкладка из этого клона. Опыт: `worktree add --detach … HEAD` после
`replace` выложил правленое содержимое `c.yaml`.

Утверждения о выводе Compose v2.39.4 опытом не проверены: `docker` на
машине нет. Они держатся на опыте Оператора 30.11 (решения №1.5, №2.1).

## Проверяемость критериев
Тест, запущенный до кода, безопасен:
- функции решения ещё нет — `AttributeError`;
- подключение идёт подменённым `docker` по старой дороге;
- git работает только в песочнице;
- `update-index` и символьные ссылки — только во временном репозитории;
- рекурсии и неограниченного порождения процессов нет.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да, малый | префикс вместо `is_protected_path` (маски); литерал без `realpath` (ссылка, `..`); открыто при `None` или пустом имени; защищённое поле названо в тексте |
| AC-2 | да, средний | проверка шаблона пропущена или стоит после копии; только `is_file`; только отслеживаемость; git только по пути после `realpath` (а); `diff` доверяет флагам (б, в); `ls-files` без `--literal-pathspecs` (г). **Не ловит** `git replace` и чистящий фильтр — отклонение 1 |
| AC-3 | да, средний | инверсия решения; точный путь или каталог-префикс не признан |
| AC-4 | да, средний | уборка только в `try` или в отдельных ветках возврата: 18 исходов |
| AC-5 | да, средний | проверка только в ветке `docker is None`; проверка раньше `skip`; в тексте нет проекта или компонента |
| AC-6 | да, средний | те же мутации, что у AC-2, для `compose_file`, и ссылка вне дерева; тот же пробел — отклонение 1 |
| AC-7 | да, малый | номер не поднят; нет слов `include`, `extends`, `env_file`; правило выпало из ключа |
| AC-8 | да, средний | ключ ищется только на нулевом отступе; `env_file` сверяется по `--format json`; пропущены путь вне дерева, путь с переменной, сбой второго `config`, проверка UTF-8; нет отслеживаемости или HEAD; мутации (а)–(г). Тот же пробел — отклонение 1 |
| AC-9 | да, малый | граница слова по `\b` или без границы; без учёта регистра; пропуск `? include` |
| AC-10 | да, малый | лишний ключ, `path` не строка, относительный путь, `..`, `$EFV`, `required: false`, `format: raw` вне перечня; открыто при `None` |

Строки «Размер проверки» стоят у всех критериев. «Поверхность решения»
стоит у AC-1, AC-9 и AC-10. У AC-4 и AC-7 есть фраза, почему её нет.

Критерии подключения:
- AC-2, AC-5, AC-6 и AC-8 утверждают «текст содержит вывод функции на том же входе»;
- AC-5 перечисляет три состояния `doctor`;
- AC-2 называет рабочую копию и дерево мержа.

## Зоны
- В `zones` входят `orchestrator/acceptance.py`,
  `orchestrator/doctor/project_checks.py`, файлы задачи и семь файлов
  песочниц.
- `docs/codebase-map.md` и `tests/` покрыты `config.COMMON_ZONES`.
- Защищённые пути задача не трогает, песочница ролей не расширяется.
- Закрыть отклонение 1 можно в тех же зонах: правка вызовов git в
  `orchestrator/acceptance.py`.
- Отклонение 3 касается `orchestrator/role_git.py` — это вне зон задачи.

## Матрица неослабления
Против прошлого визита изменений нет: решения №4.1–№4.3 существующих
тестов не задевают. Флаги индекса, символьные ссылки, `replace` и фильтры
в песочницах не ставятся, `env_file` нет. Проверка `compose_env_file`
(`acceptance.py:1826`) не меняется.

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Записи песочниц семи файлов (`no_paths`) | прогоны `compose` подменённым `docker`, строка `doctor`, запросы роли | да | те же тесты; 15 функций `role_requests` — мандат ANSWER-1 | ок по мандату эпика №3/№12 |
| Новые отказы до `_compose_prepare` и в нём | `compose_run.py:1578-1625` (`test_ac13_*`) | да — прежние отказы стоят раньше | те же тесты | ок |
| Второй вызов `config --no-interpolate` | `compose_run.py:700-708`, `:882-911` | да — подменённый `docker` отвечает на любой `config` | те же тесты; AC-8 | ок |
| Уборка `compose_env_file` в `finally` | ни один тест не ждёт файла после прогона | да | AC-4 | ок |
| `COMPOSE_OVERRIDE_RULE` → «4: …» | `override_rule.py:29`, `tree_bounds.py:731`, `compose_run.py:1674` | да при условиях требования 8 | те же тесты и AC-7 | ок |
| Новые правила: защищённость, ключи, `env_file`, отслеживаемость, совпадение с HEAD | правил нет (`acceptance.py:1821-1853`) | появляются | AC-1…AC-10; **не покрыто**: правка, скрытая `git replace` или чистящим фильтром (отклонение 1) | concerns |

## Пути обхода гейтов
1. **`git replace` без коммита.**
   - Роль правит `deploy/env.template` (или `compose_file`, или `env_file`)
     в рабочей копии и выполняет `git hash-object -w deploy/env.template`,
     затем `git replace <blob HEAD:deploy/env.template> <новый blob>`.
   - Все проверки требований 1, 9 и 10 проходят по обоим путям: метка `H`,
     `diff` 0.
   - Гейт приёмки проекта не артели идёт на рабочей копии
     (`appendix_tree.py:259-261`) — и идёт с правленым окружением. Гейт зон
     ничего не видит: коммитов нет.
   - Закрывается вызовом `git --no-replace-objects …` во всех вызовах
     требований 9–10.
2. **Чистящий фильтр.** Неотслеживаемый `.gitattributes` и `git config
   filter.<имя>.clean <команда>`, которая выдаёт содержимое HEAD.
   - `diff --quiet HEAD` → 0, `ls-files -v` → `H`.
   - Попутно `diff` пульта исполняет команду, заданную ролью.
   - Закрывается сверкой без фильтров. Например, сравнить байты файла с
     `git --no-replace-objects cat-file blob HEAD:<путь>`; либо сравнить
     `git hash-object --no-filters <путь>` с `rev-parse HEAD:<путь>`. И вид
     файла (ссылка или нет) — с режимом в HEAD.
3. **Вне зоны, к сведению Оператора.** `refs/replace` в общем каталоге git
   клона действуют и на выкладки пульта из этого клона: дерево мержа,
   прогоны по запросам. Опыт выше. Это обход защищённых путей вообще, не
   только этой задачи. Предлагаю строку копилки или отдельную задачу:
   отказ `replace` в обёртке git роли и/или `GIT_NO_REPLACE_OBJECTS=1` в
   окружении git пульта.

## Вердикт
`concerns` — отклонения решаемы Оператором на гейте.

1. **Совпадение с HEAD обходится `git replace` и чистящим фильтром** —
   SPEC.md:166-180 (требование 10), :146-158 (требование 9); AC-2
   (SPEC.md:217-253), AC-6 (:294-333), AC-8 (:345-404).
   - `diff --quiet HEAD` с `--literal-pathspecs` доверяет ссылкам
     `refs/replace` и чистящим фильтрам `.gitattributes`. Метка `ls-files
     -v` ни то, ни другое не видит (опыт выше).
   - Обёртка git роли `replace` и `config filter.*` не отклоняет
     (`orchestrator/role_git.py:65`, `:312-323`).
   - Предложение: в требовании 10 вызывать git с `--no-replace-objects`, а
     содержимое сверять без фильтров (`hash-object --no-filters` против
     `rev-parse HEAD:<путь>`, или байты против `cat-file blob`). В AC-2,
     AC-6 и AC-8 добавить случаи (д) `git replace` и (е) чистящий фильтр с
     отказом запуска.
2. **Строка «флаги индекса … их ловит метка `ls-files -v`»** — SPEC.md:171-173.
   - Как довод о полноте строка неверна: кроме флагов индекса правку от
     `diff` скрывают ещё два механизма (пункт 1).
   - Это вопрос формулировки, правится вместе с пунктом 1.
3. **Вне зоны задачи: `refs/replace` в общем клоне**
   (`orchestrator/role_git.py:56-69`, `:337-388`).
   - Роль может подменить содержимое любого blob для выкладок пульта из
     клона её проекта, в том числе дерева мержа (опыт выше).
   - Решение — за Оператором: отдельная задача или строка копилки. Вердикт
     по этой SPEC оно не блокирует.

Утверждения о выводе Compose v2.39.4 опытом не проверены: Docker на машине
нет.
