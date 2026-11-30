---
task: 01M70S13QH8BAE8JET84DPZA7B
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac2_executor_runs_request_and_wait_reports_acceptance, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac3_role_suite_run_request_and_executor_report, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac4_wait_reports_queue_position_and_running_without_old_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac8_foreign_task_id_refused_then_own_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac9_plank_file_outside_task_refused_then_plank_file_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac10_extra_key_or_unknown_kind_refused_then_fixed_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac11_request_queued_before_step_refused_after_start_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac12_requests_left_at_step_end_get_step_over_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac14_step_end_interrupts_child_and_child_tears_down, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac16_second_request_starts_after_first_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac18_gate_plank_run_red_despite_green_request_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac21_direct_compose_run_in_role_refused, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac22_fallback_ps_and_down_only_own_child_project, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac25_planted_full_request_refused_for_developer_step, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac26_executor_refuses_request_of_pytest_own_task; в) пути-признаки (тесты): tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py, tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_compose_record_line.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_role_env_compose.py, tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py, tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py, tests/test_01m70s13qh8bae8jet84dpza7b_*.py, tests/test_doctor_compose_stands.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032."
spec_sha: 7679d2ff5ed0cc72bab04553973fb897a44ab371
schema_version: 5
---

# SPEC-AUDIT: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

Проверена редакция SPEC `7679d2ff`: sha содержимого сверен командой
`git hash-object`. Код сверялся по `origin/main` `30496b05`. Номера строк SPEC
даны по `4a90f245`; на `30496b05` они сдвинуты на +6 и с кодом сходятся.

## ТЗ и SPEC
- Требования ТЗ 1–4 и критерии ТЗ AC-1…AC-4 перенесены в SPEC: это
  требования 1–4 и критерии AC-1, AC-2, AC-4, AC-5. Всё, что сверх ТЗ,
  опирается на решения Оператора: эпика №11–№13, гейта №1.1–№4.3 и ANSWER-1.
- Решения пятого возврата внесены полностью:
  - №5.1 — сверка содержимого через `ls-tree -z` и `hash-object --no-filters`
    с `--no-replace-objects`, проверка режима записи, `normpath`: SPEC.md:168-196;
    случаи (д), (е), (и) — в AC-2 (:283-288), AC-6 (:378-383) и AC-8;
  - №5.2 — `refs/replace`: требование 11, SPEC.md:197-204; случай (ж);
  - №5.3 — принадлежность дерева клону: требование 12, SPEC.md:205-221;
    случай (з).
- Принятый риск окна при прогонах по запросу роли — SPEC.md:595.
  `refs/replace` в общем клоне вынесены за пределы задачи.
- Прежнее неверное утверждение о полноте метки `ls-files -v` из требований
  убрано; его опровержение записано в «Материалах» (SPEC.md:681).
- Противоречий между решениями нет. Требований сверх ТЗ и решений нет.

## Факты против кода
Подтверждено по `origin/main` `30496b05`:
- `orchestrator/workspace.py:250`: `path(task_id, target)` возвращает
  `projects_root()/<target>/worktrees/<id>`.
- `orchestrator/repo_context.py:78`: `clone_path` возвращает
  `projects_root()/<имя>/repo`. Каталог `.git` клона — это `<repo>/.git`
  (`tests/sandbox.py:1256` `make_project_repo` делает `git init` в этом
  каталоге).
- `orchestrator/gitcmd.py:1698` `in_repo`: вызов `git -C <дерево> *args`.
  Глобальные опции (`--no-replace-objects`, `--literal-pathspecs`) встают
  перед подкомандой — форма требований 9–12 исполнима.
- `orchestrator/acceptance.py:2024` `_report_run(…, task_id=None)` ведёт в
  `_compose_report_run` (:1878). Там `task_id` обязателен: без него —
  `COMPOSE_NO_TASK_REFUSAL`, отказ раньше `_compose_prepare`. Сам
  `_compose_prepare` — :1821, `report_run = _report_run` — :5119.
- `orchestrator/role_git.py:56-69`: в `BUILTINS` входят `replace`, `tag`,
  `symbolic-ref`, `update-ref`, `config`. В `orchestrator/` нет ни одного
  `--no-replace-objects`.
- `orchestrator/workspace.py:494-505` `on_task_branch` сравнивает
  `rev-parse --abbrev-ref HEAD` с именем ветки.
  `orchestrator/advance_gates/acceptance.py:589` отказывает, только когда
  результат `False`.
- Песочница `Stand` (`tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py:261`,
  :285-294): дерево прогона — корень песочницы с настоящим git, шаблон и
  `compose_file` закоммичены. Требование 12 к этому дереву не применяется.

Опыт git 2.50.1 во временном каталоге вне репозитория пульта (python3,
предел 20 с на вызов):
- `--no-replace-objects --literal-pathspecs ls-tree -z HEAD --
  deploy/env.template` — код 0, одна запись `100644 blob <id>\tdeploy/env.template\0`.
  Путь в подкаталоге отдаётся без `-r`.
- `ls-tree HEAD -- 'deploy/[e]nv.template'` с `--literal-pathspecs` и без
  него выдаёт пустой вывод. Проверка «ровно одна запись» даёт отказ.
- `ls-tree HEAD -- deploy/../deploy/env.template` отдаёт путь
  `deploy/env.template`. Это подтверждает, зачем нужен `normpath`.
- `rev-parse --path-format=absolute --git-common-dir` в рабочей копии
  отдаёт абсолютный `<клон>/.git`.
- **Новое — обход требований 9–12**, подробно в «Путях обхода», п. 1.
  Последовательность команд:
  1. `git checkout --detach`;
  2. коммит правки шаблона;
  3. `git tag <ветка задачи>`;
  4. `git config core.warnAmbiguousRefs false`;
  5. `git symbolic-ref HEAD refs/tags/<ветка задачи>`.

  Что получается:
  - `rev-parse --abbrev-ref HEAD` отдаёт `<ветка задачи>`, значит
    `on_task_branch` = True;
  - `HEAD:deploy/env.template` — правленое содержимое;
  - `refs/heads/<ветка>` не тронута, `diff main refs/heads/<ветка>` пуст;
  - `status` пуст, `ls-files -v` — `H`, `refs/replace` пусты, общий каталог
    git — клон.

  Без `warnAmbiguousRefs=false` `abbrev-ref` отдаёт `tags/<ветка>`, и тогда
  гейт отказывает.

Утверждения о выводе Compose v2.39.4 опытом не проверены: Docker на машине
нет. Они держатся на опыте Оператора 30.11.

## Проверяемость критериев
Тест, запущенный до кода, безопасен:
- функций решения ещё нет — тест падает с `AttributeError`;
- подключение идёт подменённым `docker` по старой дороге;
- `git replace`, `update-index`, символьные ссылки и чужой `.git` создаются
  только во временных репозиториях песочницы.

Исключение — случай (е): форма команды фильтра `clean` в AC-2, AC-6 и AC-8
не задана (отклонение 2). Команда `git …` в фильтре исполняется любым
вызовом git пульта, который читает рабочую копию через фильтры.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да, малый | префикс вместо `is_protected_path` (маски); литерал без `realpath` (ссылка, `..`); открыто при `None` или пустом имени; защищённое поле названо в тексте |
| AC-2 | да, средний | только `is_file`; только отслеживаемость; git только по пути после `realpath`; доверие флагам индекса; без `--literal-pathspecs`; `diff` вместо сверки содержимого (д, е); без `--no-replace-objects`; режим не проверяется (и); `refs/replace` (ж); чужой `.git` (з). **Не ловит** HEAD, переведённый на тег с именем ветки, — отклонение 1 |
| AC-3 | да, средний | инверсия решения; точный путь или каталог-префикс не признан |
| AC-4 | да, средний | уборка только в `try` или в отдельных ветках возврата: 18 исходов |
| AC-5 | да, средний | проверка только в ветке `docker is None`; проверка раньше `skip`; в тексте нет проекта или компонента |
| AC-6 | да, средний | мутации AC-2 для `compose_file` и ссылка вне дерева; тот же пробел — отклонение 1 |
| AC-7 | да, малый | номер не поднят; нет слов `include`, `extends`, `env_file`; правило выпало из ключа |
| AC-8 | да, средний | мутации ключей, второго `config`, UTF-8, `env_file`, (а)–(з); тот же пробел — отклонение 1 |
| AC-9 | да, малый | граница слова по `\b` или без границы; без учёта регистра; пропуск `? include` |
| AC-10 | да, малый | лишний ключ, `path` не строка, относительный путь, `..`, `$EFV`, `required: false`, `format: raw` вне перечня; открыто при `None` |

Строки «Размер проверки» стоят у всех критериев. «Поверхность решения»
стоит у AC-1, AC-9 и AC-10. У AC-4 и AC-7 есть фраза, почему её нет.
Критерии подключения AC-2, AC-5, AC-6 и AC-8 утверждают «текст содержит
вывод функции на том же входе». AC-5 перечисляет три состояния `doctor`.

## Зоны
- В `zones` входят `orchestrator/acceptance.py`,
  `orchestrator/doctor/project_checks.py`, файлы задачи и семь файлов
  песочниц. `docs/codebase-map.md` покрыт `config.COMMON_ZONES`.
- Требования 10–12 правят только `orchestrator/acceptance.py`. Чтение
  `workspace.path` и `repo_context.clone_path` в зонах не нуждается.
- Защищённые пути задача не трогает, песочница ролей не расширяется.
- Отклонение 1 закрывается в тех же зонах, правкой
  `orchestrator/acceptance.py`. Правка `workspace.on_task_branch` лежит вне
  зон.

## Матрица неослабления
Против прошлого визита изменений нет. Требования 10–12 существующих тестов
не задевают:
- в песочницах `compose_run`, `tree_bounds`, `compose_docker` и
  `compose_init` дерево — корень песочницы, а не `workspace.path`, поэтому
  требование 12 к нему не применяется;
- в `role_requests` рабочая копия заведена `workspace.ensure` от клона
  `make_project_repo` (`role_requests.py:627`, `:670`), её общий каталог
  git — клон;
- шаблон и `compose_file` закоммичены до прогона, фильтров и `refs/replace`
  в песочницах нет.

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Записи песочниц семи файлов (`no_paths`) | прогоны `compose` подменённым `docker`, строка `doctor`, запросы роли | да | те же тесты; 15 функций `role_requests` — мандат ANSWER-1 | ок по мандату эпика №3/№12 |
| Новые отказы до `_compose_prepare` и в нём | `compose_run.py:1578-1625` (`test_ac13_*`) | да — прежние отказы стоят раньше | те же тесты | ок |
| Второй вызов `config --no-interpolate` | `compose_run.py:700-708`, `:882-911` | да — подменённый `docker` отвечает на любой `config` | те же тесты; AC-8 | ок |
| Уборка `compose_env_file` в `finally` | ни один тест не ждёт файла после прогона | да | AC-4 | ок |
| `COMPOSE_OVERRIDE_RULE` → «4: …» | `override_rule.py:29`, `tree_bounds.py:731`, `compose_run.py:1674` | да при условиях требования 8 | те же тесты и AC-7 | ок |
| Новые правила: защищённость, ключи, `env_file`, отслеживаемость, совпадение с HEAD, `refs/replace`, принадлежность клону | правил нет (`acceptance.py:1821-1853`) | появляются | AC-1…AC-10; **не покрыто**: HEAD рабочей копии, указывающий не на `refs/heads/<ветка задачи>` (отклонение 1) | concerns |

## Пути обхода гейтов
1. **HEAD рабочей копии переведён на тег с именем ветки задачи.** Опыт выше.
   - Роль коммитит правку шаблона, `compose_file` или `env_file` мимо ветки:
     сначала отсоединяет HEAD, затем коммитит.
   - Создаёт тег с именем ветки и ставит `core.warnAmbiguousRefs=false` в
     конфигурации клона.
   - Выполняет `git symbolic-ref HEAD refs/tags/<ветка>`. Все нужные
     подкоманды есть в `BUILTINS` обёртки (`role_git.py:56-69`).
   - Гейт `in_dev`:
     - гейт зон (`fsm_advance.py:852`) сверяет `refs/heads/<ветка>` —
       правки там нет;
     - `on_task_branch` = True (`advance_gates/acceptance.py:589`);
     - прогон приёмки идёт на рабочей копии (`appendix_tree.py:259-261`).
   - Требования 9–10 сверяют диск с HEAD, а HEAD — правленый коммит, поэтому
     совпадение есть. Требование 11 видит пустые `refs/replace`, требование 12
     — общий каталог клона. Прогон гейта идёт с окружением роли.
   - Тот же класс, что (ж) и (з): прогон видит не то дерево, что гейт зон.
   - Закрыть можно в зонах задачи двумя способами:
     - сверять запись не с `HEAD`, а с `refs/heads/<ветка задачи>` (ветка —
       из записи задачи по `task_id`);
     - либо требовать `git symbolic-ref -q HEAD` == `refs/heads/<ветка
       задачи>` и, вместе с этим, совпадение `rev-parse HEAD` с этой ссылкой.
     Нужен случай в AC-2, AC-6 и AC-8.
2. **Команда фильтра `clean` в тестах (е) не задана.** Это не обход гейта, а
   безопасность красной фазы, см. отклонение 2.

## Вердикт
`concerns` — отклонения решаемы Оператором на гейте.

1. **Требования 9–12 обходятся HEAD, указывающим на тег с именем ветки
   задачи** — SPEC.md:168-196 (требование 10 сверяет с `HEAD`), :205-221
   (требование 12 проверяет только общий каталог git); AC-2 (SPEC.md:255-307),
   AC-6 (:348-404), AC-8 (:416-491).
   - Опыт (git 2.50.1): `symbolic-ref HEAD refs/tags/<ветка>` при
     `core.warnAmbiguousRefs=false` даёт `rev-parse --abbrev-ref HEAD` =
     `<ветка>`, `on_task_branch` = True (`orchestrator/workspace.py:494-505`).
     HEAD несёт закоммиченную правку, `refs/heads/<ветка>` и гейт зон
     (`orchestrator/fsm_advance.py:852`) её не видят.
   - Предложение: в требовании 10 (или новом требовании рядом с 12) для
     рабочей копии задачи сверять запись с `refs/heads/<ветка задачи>`, либо
     требовать, чтобы `symbolic-ref HEAD` был ровно `refs/heads/<ветка
     задачи>`. В AC-2, AC-6 и AC-8 добавить случай с отказом запуска и
     зеркальный случай.
2. **Случай (е) не задаёт безопасную форму команды фильтра `clean`** —
   SPEC.md:285-286 (AC-2), :380 (AC-6) и тот же случай в AC-8.
   - Тесты пишутся раньше кода. Фильтр, заданный в конфигурации клона,
     исполняется любым вызовом git, который читает рабочую копию через
     фильтры: `status`, `diff`, `add` пульта и песочницы.
   - Рекурсии сейчас не видно. Но если автор теста выберет команду
     `git show HEAD:…`, фильтр запустит git внутри git, а это класс,
     который скил требует ограничивать формой.
   - Предложение: зафиксировать в критерии команду фильтра без git, с
     ограниченным временем, например `cat <файл с прежним содержимым>`.

Утверждения о выводе Compose v2.39.4 опытом не проверены: Docker на машине
нет.
