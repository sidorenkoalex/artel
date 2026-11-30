---
task: 01M70S13QH8BAE8JET84DPZA7B
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac2_executor_runs_request_and_wait_reports_acceptance, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac3_role_suite_run_request_and_executor_report, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac4_wait_reports_queue_position_and_running_without_old_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac8_foreign_task_id_refused_then_own_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac9_plank_file_outside_task_refused_then_plank_file_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac10_extra_key_or_unknown_kind_refused_then_fixed_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac11_request_queued_before_step_refused_after_start_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac12_requests_left_at_step_end_get_step_over_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac14_step_end_interrupts_child_and_child_tears_down, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac16_second_request_starts_after_first_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac18_gate_plank_run_red_despite_green_request_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac21_direct_compose_run_in_role_refused, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac22_fallback_ps_and_down_only_own_child_project, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac25_planted_full_request_refused_for_developer_step, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac26_executor_refuses_request_of_pytest_own_task; в) пути-признаки (тесты): tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py, tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_compose_record_line.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_role_env_compose.py, tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py, tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py, tests/test_01m70s13qh8bae8jet84dpza7b_*.py, tests/test_doctor_compose_stands.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032."
spec_sha: f141d1510e559cb8afe73db1ebe292a07c2e757a
schema_version: 5
---

# SPEC-AUDIT: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

Проверенная редакция SPEC — `f141d151` (sha содержимого сверен `git hash-object`).
Код сверялся по `origin/main` `25f393cb5`, текущему main. Номера строк SPEC
(по `4a90f245`, а на `25f393cb` — со сдвигом +6) сходятся с кодом.

## ТЗ и SPEC
- Требования ТЗ 1–4 и критерии ТЗ AC-1…AC-4 перенесены в SPEC: требования
  1, 2, 3, 4 и критерии AC-1, AC-2, AC-4, AC-5; к ним добавлен критерий
  успеха AC-3. Правка записей песочниц из ТЗ — требование 5.
- ТЗ предписывает сверять литерал `template_rel`. В SPEC это заменено сверкой
  по `realpath` (SPEC.md:37-44). Замену ввело решение гейта №3.2, на нём и
  основание.
- Защита `compose_file` (требования 1–2 и AC-6), проверка ссылок (требования
  6–7, AC-8…AC-10), версия правила (требование 8, AC-7), отслеживаемость
  (требование 9), совпадение с HEAD (требование 10) и седьмой файл
  (требование 5, `zones`) в ТЗ отсутствуют либо стоят в «Не входит». Каждое
  из этих расширений опирается на решения Оператора: эпика №11–№13, гейта
  №1.1–№1.10, №2.1–№2.5, №3.1–№3.2, а также ANSWER-1. Я сверил решения с SPEC
  по одному: каждое внесено, требований сверх ТЗ и решений в SPEC нет.
- Решения между собой не противоречат. Решение №3.1 прямо отменяет
  утверждение №2.2 о закрытии правки без коммита автокоммитом, и в SPEC это
  утверждение не перенесено (SPEC.md:476-484).

## Факты против кода
Подтверждено по `origin/main` `25f393cb5`:
- Нужные строки `orchestrator/acceptance.py`:
  - `_compose_prepare` — :1821; `ls-files` по `compose_env_file` — :1826-1834, `is_file` шаблона — :1835-1839, копия — :1847.
  - Вызов `_compose_prepare` стоит до `try`, а `finally` убирает отчёт и `holder`, но не файл окружения (:1922-2021).
  - `COMPOSE_OVERRIDE_RULE` начинается с «3: » (:1376); `_COMPOSE_KEY_FIELDS` — :1388.
  - `_inside_tree` — :1690: абсолютный путь по `realpath`, относительный — не внутри.
  - `_compose_tree_refusal` — :1767; `report_run = _report_run` — :5119.
  - Правило входит в ключ итога только у `compose`: `_report_suite_result_key`, :4351-4354.
- `find_docker` — это `shutil.which` (:1404-1407), `docker` он не вызывает.
  Значит, проверка, поставленная после `find_docker`, остаётся «до любого
  вызова `docker`».
- `orchestrator/doctor/project_checks.py:768` `compose_record_checks`:
  пропуск в окружении роли — :781-782, затем `find_docker` и `fail` при
  `None` — :783-785. Совпадает с SPEC.
- `orchestrator/repo_context.py:85` `resolve` при `TargetsError` возвращает
  `None`. `:111` `protected_paths` отдаёт кортеж: `no_paths` плюс пути
  обвязки. `config.is_protected_path` (:884) раскрывает маски.
- `orchestrator/appendix_tree.py:259-261`: для проекта не артели
  `suite_tree` отдаёт рабочую копию как есть. На гейте мержа приложения
  коммитятся раньше полного прогона (`fsm_merge_gate.py:1231`, затем
  `:1235`). Отсюда: дерево мержа внешнего проекта чистое относительно HEAD, и
  требования 9–10 законный путь не отвергают. Отклонение прошлого визита о
  приложениях без `--index` этим кодом снято.
- `orchestrator/checkpoint.py:1913-1934`: пути вне зон снимаются со стейджа
  командой `reset -q -- <пути>`, файлы остаются на диске. Основание решения
  №3.1 подтверждено.
- Тесты-песочницы пишут шаблон и `compose_file` до коммита:
  `compose_run.py:285-294`, `compose_docker.py:305-310`,
  `role_requests.py:586-593` и `:614-620`. Подтверждено.
- `test_doctor_compose_stands.py` зовёт только `doctor.check_compose_stands`
  и `doctor._fix_compose_stands`, `role_env_compose.py` — только
  `runner.role_env`. Подтверждено.
- Опыт git во временном каталоге вне репозитория пульта (python3, у каждого
  вызова предел 20 с):
  - `ls-files --error-unmatch` и `--literal-pathspecs diff --quiet HEAD`:
    чистый файл — 0/0, правка без коммита — 0/1, игнорируемый файл — 1/0,
    удалённый отслеживаемый — 0/1, путь вне репозитория — `ls-files` 128.
    Утверждения SPEC (SPEC.md:500-505) верны.
  - Сверх того: путь-маска `deploy/*.env` без `--literal-pathspecs` — 0/0.
    Отслеживаемость признана файлу, которого нет (отклонение 2).
- Утверждения о Compose v2.39.4 опытом не проверены: `docker` на этой машине
  нет (`shutil.which("docker")` → `None`). Это утверждения о выводе `config
  --no-interpolate`: форма `env_file`, лексически снятые `..` и
  нераскрытые ссылки. Они опираются на опыт Оператора 30.11 (решения №1.5 и
  №2.1).

## Проверяемость критериев

Тест, запущенный до кода, во всех критериях безопасен. Функции решения ещё
нет, и тест падает на `AttributeError`. Тесты подключения проходят по
подменённому `docker` старой дорогой. Зависание подменённого `config`
обрывается пределом `COMPOSE_CONFIG_TIMEOUT_SEC`, а вызов `config
--no-interpolate` старым кодом не делается вовсе. git работает только в
песочнице, рекурсии и неограниченного порождения процессов нет.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да, малый | Простой префикс вместо `is_protected_path`: проваливаются случаи масок `**/<имя>` и `<каталог>/**`. Литерал без `realpath`: проваливаются случаи символьной ссылки и `..`. Открыто при `None` или пустом имени. В тексте нет защищённого поля. |
| AC-2 | да, средний | Проверка шаблона пропущена или стоит после копии и после `config`. Шаблон проверяется только на `is_file`. Проверяется только отслеживаемость. Литерал без `realpath`. **Не ловит** подмену отслеживаемого шаблона незакоммиченной ссылкой на другой защищённый закоммиченный файл — см. отклонение 1. |
| AC-3 | да, средний | Инверсия решения. Точный путь не признан защищённым (сверка только по каталогу) или наоборот. |
| AC-4 | да, средний | Удаление только внутри `try` или по отдельным веткам возврата с пропуском одной из них: 18 исходов. |
| AC-5 | да, средний | Проверка только в ветке `docker is None`. Проверка раньше `skip`. Текст без проекта или компонента. |
| AC-6 | да, средний | `compose_file` не проверяется вовсе. Только `no_paths`, без отслеживаемости. Отслеживаемость без HEAD. Литерал без `realpath`. Тот же пробел со ссылкой, что у AC-2 (отклонение 1). |
| AC-7 | да, малый | Номер версии не поднят. Строка без `include`, `extends`, `env_file`. Правило выпало из ключа. |
| AC-8 | да, средний | Ключ ищется только на нулевом отступе. `env_file` сверяется по выводу `--format json`. Путь вне дерева или путь с переменной пропускается. Сверка простым префиксом. Сбой второго `config` проглочен. Не UTF-8 не проверяется. Нет отслеживаемости или HEAD. Пробел со ссылкой — отклонение 1. |
| AC-9 | да, малый | Граница слова по `\b` или без границы (`a.extends:`, `x-include:`). Поиск без учёта регистра (`Include:`). Пропуск `? include`. |
| AC-10 | да, малый | Пропуск относительного пути, пути с `..`, `$EFV` или `required: false`. Открыто при `None`. Исключение `compose_env_file` сверяется не по `realpath`. |

Строки «Размер проверки» стоят у всех критериев. Строки «Поверхность
решения» стоят у AC-1, AC-9 и AC-10, а у AC-4 и AC-7 есть фраза, почему её
нет. Критерии подключения (AC-2, AC-5, AC-6, AC-8) утверждают, что текст
содержит вывод функции на том же входе. AC-5 перечисляет все три состояния
`doctor`, а AC-2 — рабочую копию и дерево мержа.

## Зоны
- `zones` покрывают `orchestrator/acceptance.py`,
  `orchestrator/doctor/project_checks.py`, файлы задачи и семь файлов
  песочниц.
- `docs/codebase-map.md` (там появятся новые публичные функции) и `tests/`
  входят в `config.COMMON_ZONES` (`config.py:983`).
- Строка `project_checks` обращается через `doctor.repo_context`,
  `doctor.acceptance` и `doctor.config`: эти модули уже импортированы пакетом
  `doctor`, правка `doctor/__init__.py` не нужна.
- Защищённые пути (`skills/`, `templates/`, `gates.yaml`) задача не трогает.
  Песочница ролей не расширяется.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Запись песочницы `Stand.write_record` (`no_paths: []`, `compose_run.py:331`) | Прогоны `compose` подменённым `docker`: тесты файла | да — меняется только перечень защищённых путей песочницы | те же тесты; `compose_init.py` берёт `stand` по импорту (:23) | ок по мандату эпика №3/№12 (требование 5) |
| `write_record` (`compose_record_line.py:235`), модульная функция с изменённым литералом | Строка `doctor` `project-compose-<имя>` | да | те же тесты. `guard.weakened_helpers` отметит функцию, но у вызывающих вне диффа (`record_fields`, `delivery_policy`, `template_field` — однофамильцы) текст не меняется, находок `_assertion_observation(text, text)` нет — по коду, прогоном не сверено | ок |
| Запись `tree_bounds.py:203`, `compose_docker.py:323`, `role_requests.py:84` | Отказы «вне дерева», реальный Docker (`ac17`), запросы роли | да | те же тесты; 15 функций `role_requests` — мандат ANSWER-1 | ок |
| Новые отказы до `_compose_prepare` и в нём | `test_ac13_*` (`compose_run.py:1578-1625`): отслеживаемый файл окружения, нет шаблона — отказ без `docker` | да — прежние отказы стоят раньше новой проверки отслеживаемости (требование 9); защищённость проходит после правки записи | `compose_run.py:1578`, `:1597`, `:1612` | ок |
| Второй вызов `config --no-interpolate` | `test_ac4` (`compose_run.py:700-708`: берёт `configs[0]`, `len >= 1`); `test_ac5_config_failure` (`:882-911`) | да — подменённый `docker` отвечает на любой `config` той же конфигурацией без `env_file` (`compose_run.py:144-148`), счётчиков `config` в тестах нет (поиск `subs() ==`, `count("config")` — пусто) | те же тесты; новые — AC-8 | ок |
| Уборка `compose_env_file` в `finally` | Ни один тест не требует файла окружения после прогона: `test_ac4` читает снимок в момент вызова (`call["files"]`, :708) | да | AC-4 | ок |
| `COMPOSE_OVERRIDE_RULE` → «4: …» | `override_rule.py:29` (номер > 2, `+init` до первой `;`); `tree_bounds.py:731` (номер > 1, «вне дерева», «privileged», «ssh») | да при условиях требования 8 | те же тесты и AC-7 | ок |
| Ключ итога `compose` | `compose_run.py:1674` (`test_ac15`, смена поля меняет ключ) | да — состав `_COMPOSE_KEY_FIELDS` не меняется | тот же тест | ок |
| Новые правила: защищённость, ключи, `env_file`, отслеживаемость, HEAD | правил нет (`acceptance.py:1821-1853`, `:1636`) | появляются | AC-1…AC-10; **не покрыто**: подмена файла незакоммиченной символьной ссылкой (отклонение 1) | concerns |

## Пути обхода гейтов
1. **Подмена ссылкой без коммита.** Требования 9 и 10 сверяют отслеживаемость
   и совпадение с HEAD по пути, приведённому `realpath` (SPEC.md:136-139,
   :157-158; решение №3.2), а литеральный путь поля не сверяют.
   - Как это работает: роль в рабочей копии без коммита заменяет
     отслеживаемый `deploy/compose.yaml` символьной ссылкой на другой
     защищённый закоммиченный файл того же каталога, например
     `deploy/compose.dev.yaml`. Это обычный случай для записи с `no_paths:
     [deploy/]` или маской `deploy/**`.
   - Что проходит: защищённость по `realpath` — да; `ls-files` по `realpath`
     — 0; `diff HEAD` по `realpath` — 0. Гейт приёмки, работающий на
     рабочей копии (`appendix_tree.py:259-261`), прогоняется с другой
     конфигурацией проекта.
   - Где не отсекается: автокоммит снимает путь вне зон со стейджа и
     оставляет его на диске (`checkpoint.py:1913-1934`).
   - Опыт (временный каталог): путь по `realpath` — `ls-files` 0, `diff` 0;
     литеральный путь — `diff` 1 (смена типа).
   - То же для шаблона и для `env_file`: Compose отдаёт путь `env_file` без
     раскрытия ссылок, а SPEC.md:151-152 сверяет его тоже по `realpath`.
   - AC-2, AC-6 и AC-8 этот случай не задают. Закрыть можно второй
     проверкой `diff --quiet HEAD` по литеральному пути поля или элемента.
2. **Маска в пути.** Требование 9 вызывает `ls-files --error-unmatch` без
   `--literal-pathspecs` (SPEC.md:136), а требование 10 — с ним.
   - Путь поля или `env_file` с символами маски (`*`, `?`, `[`) признаётся
     отслеживаемым, когда маске отвечает другой отслеживаемый файл. Опыт:
     `deploy/*.env` — 0/0, хотя файла с таким именем нет.
   - Риск узкий: путь задаёт запись или защищённый `compose_file`, а не
     роль. Но форма двух соседних вызовов расходится без основания.
3. Не отклонение, к сведению. Уборка копии в `finally` впервые удаляет
   общий файл `compose_env_file` дерева. Два одновременных прогона `compose`
   одного дерева теперь могут срезать друг другу файл перед вторым вызовом
   `config`. Тогда второй прогон получает отказ — закрыто, а не
   открыто, — так что гейт это не ослабляет.

## Вердикт
`concerns` — отклонения решаемы Оператором на гейте:

1. **Подмена ссылкой без коммита** — SPEC.md:136-139, :151-152, :157-158;
   решение гейта №3.2.
   - Проверки отслеживаемости и совпадения с HEAD идут только по пути,
     приведённому `realpath`. Отслеживаемый шаблон, `compose_file` или
     `env_file`, подменённый незакоммиченной символьной ссылкой на другой
     защищённый закоммиченный файл, проходит все проверки (опыт выше).
   - Критерии AC-2, AC-6 и AC-8 этот случай не задают.
   - Предложение: добавить в требование 10 проверку `--literal-pathspecs diff
     --quiet HEAD` и по литеральному пути поля или элемента, а в AC-2, AC-6 и
     AC-8 — случай «отслеживаемый файл заменён незакоммиченной ссылкой на
     защищённый закоммиченный файл — отказ».
2. **Маска в пути** — SPEC.md:136.
   - `ls-files --error-unmatch` требования 9 идёт без `--literal-pathspecs`,
     в отличие от требования 10 (SPEC.md:156). Путь с символами маски
     получает ложное «отслеживается».
   - Риск узкий: путь задают запись и защищённый `compose_file`.
3. **Форма элемента `env_file`** — SPEC.md:111-119 против AC-10
   (SPEC.md:376-378).
   - Требование 7 называет форму `{"path": …, "required": …}`, а «иную
     форму» — отказом. AC-10 требует лишь «словарь с `path`».
   - Неясно, отказ ли элемент с дополнительным ключом. Пример — ключ
     `format`, который допускает спецификация Compose. Опытом не проверено:
     Docker на машине нет. Ревью сочтёт верной любую из двух реализаций.
     Нужна одна формулировка.

Утверждения о выводе Compose v2.39.4 опытом не проверены: Docker на машине
нет. Они держатся на опыте Оператора 30.11.
