---
task: 01M70S13QH8BAE8JET84DPZA7B
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac2_executor_runs_request_and_wait_reports_acceptance, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac3_role_suite_run_request_and_executor_report, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac4_wait_reports_queue_position_and_running_without_old_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac8_foreign_task_id_refused_then_own_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac9_plank_file_outside_task_refused_then_plank_file_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac10_extra_key_or_unknown_kind_refused_then_fixed_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac11_request_queued_before_step_refused_after_start_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac12_requests_left_at_step_end_get_step_over_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac14_step_end_interrupts_child_and_child_tears_down, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac16_second_request_starts_after_first_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac18_gate_plank_run_red_despite_green_request_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac21_direct_compose_run_in_role_refused, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac22_fallback_ps_and_down_only_own_child_project, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac25_planted_full_request_refused_for_developer_step, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac26_executor_refuses_request_of_pytest_own_task; в) пути-признаки (тесты): tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py, tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_compose_record_line.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_role_env_compose.py, tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py, tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py, tests/test_01m70s13qh8bae8jet84dpza7b_*.py, tests/test_doctor_compose_stands.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032."
spec_sha: 80febfc78c4f875f4fdc2493a713789789069e3a
schema_version: 5
---

# SPEC-AUDIT: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

Код сверен по main `4a90f245` (`git show`/`git grep` по ревизии; рабочая
копия стоит на базе `1ab39a6e2`, строки `acceptance.py` в ней сдвинуты на
две) и по `origin/main` `1dfa8179` (`project_checks.py`: `compose_record_checks`
— `:768`). Опыт с Docker не поставлен: вызов `docker` в шаге роли отклоняется
песочницей (`timeout 20 docker compose version` — «requires approval»), поэтому
утверждения о Compose v2.39.4 приняты по проверке независимого проверяющего
30.11 (решение 5 гейта), а не подтверждены опытом этого аудита.

## ТЗ и SPEC
ТЗ → SPEC:
- Требования ТЗ 1–4 → требования SPEC 1–4; AC-1…AC-4 ТЗ → AC-1…AC-5 SPEC
  (функция решения выделена в AC-1, подключение — в AC-2/AC-3, уборка — AC-4,
  `doctor` — AC-5). Потерь нет.
- «Не входит» ТЗ: строка о защите `compose_file` снята решением 2 гейта —
  в SPEC её нет, верно; строка о масках `no_paths` убрана решением 9 — верно
  (маски уже в `config.is_protected_path`, `orchestrator/config.py` на
  `4a90f245`, ветка `"*" in entry` → `path_mask_matches`).
- Правка записей песочниц: шесть файлов ТЗ + седьмой файл (решение 1, ANSWER-1)
  — в требовании 5 и в `zones`. Верно.

Решения гейта → SPEC:
- Решение 1 → требование 5, `zones`; решение 2 → требования 1, 2, AC-6;
  решение 3 → требование 8, AC-7; решение 4 → `budget_usd: 45`, строка
  «монолит принят Оператором 30.11.2026»; решение 5 → требования 6, 7, AC-8…AC-10,
  строка «Маскировка ключей…» в «Не входит»; решение 6 → требование 2
  (пропуск `skip` первым), AC-5 (три состояния); решение 7 → AC-4
  (16 исходов — пересчитаны, совпадают); решение 8 → AC-1 (маски), AC-2
  (публичный вход `report_run`, `dataclasses.replace`); решения 9, 10 →
  «Не входит». Всё перенесено.

SPEC → ТЗ/решения: требований сверх ТЗ и решений нет. Требование 2 «после
пропуска в окружении роли» — из решения 6; «`doctor` ссылки не проверяет» —
из решения №13 эпика.

## Факты против кода
Подтвердилось (main `4a90f245`):
- `orchestrator/acceptance.py:1370` — `COMPOSE_OVERRIDE_RULE`, строка «3: …»,
  комментарий над ней `:1367-1369`; `:1382` — `_COMPOSE_KEY_FIELDS` (оба поля
  записи в составе).
- `:1630` — `_compose_config_refusal`: проверяет `network_mode`, `volumes_from`,
  `container_name`, сокет в bind, сети, тома, `secrets/configs.file`, затем
  `_compose_tree_refusal`; `environment`, `env_file`, `include`, `extends` не
  проверяет — верно.
- `:1684-1693` — `_inside_tree`: не строка / не абсолютный путь → `False`,
  иначе `os.path.realpath` и граница компонента — верно.
- `:1815` — `_compose_prepare`: `ls-files --error-unmatch` (:1820-1828),
  шаблон `is_file` (:1829-1833), `info/exclude`, `shutil.copyfile` (:1841) —
  верно; `:1917` — вызов из `_compose_report_run`; `:1929-1932` —
  `_docker_sockets` после копии; `:1933` — `compose_file = tree /
  profile.compose_file`; `:1935-1962` — первый `config` и его отказы;
  `try` начинается после создания `holder`, `finally` убирает стенд, отчёт и
  `holder`, но не файл окружения — верно.
- `:2018` — `_report_run`, ветка `compose` → `_compose_report_run`; `:5113`
  `report_run = _report_run`; `report_suite_result_key = _report_suite_result_key`
  (`:5114`); данные ключа `compose` — `:4344-4347` (поля `_COMPOSE_KEY_FIELDS`
  и `rule`, без `no_paths`) — верно. Функция ключа читает глобал модуля —
  подмена константы в AC-7(б) действует.
- `orchestrator/repo_context.py:85` `resolve` (нет записи → `targets.target`
  бросает `TargetsError` (`targets.py:329-343`) → `None`); `:111`
  `protected_paths` (`no_paths` + пути обвязки `AGENT_WRAPPER_MARKERS`) — верно.
- `orchestrator/config.py` `is_protected_path(path, protected=None)`: при
  `protected=None` берётся `PROTECTED_PATHS` артели — поэтому требование
  «перечень `None` → отказ» (AC-1, AC-10) существенно: передача `None` насквозь
  сверила бы путь внешнего проекта с перечнем артели. SPEC это закрывает.
- `orchestrator/project_profile.py:96` — поле `project: str = field(default="",
  compare=False)`; `with_tools` (`:458-471`) и `component_profiles` (`:533`)
  ставят `project=target`; другие места сборки профиля (`acceptance.py:5014`,
  `project_profile.py:217`, `suite_run.py:356`) идут через `with_tools` —
  пустого `project` у профиля `compose` на штатных путях нет.
- `orchestrator/doctor/project_checks.py:748-797` (`4a90f245`): `in_role_environment`
  → `skip DOCKER_ROLE_SKIP`, затем `find_docker()` → `fail DOCKER_NOT_FOUND`,
  затем проверки компонентов и `compose version` — верно.
- Тесты: `tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py:23-24`
  импортирует `stand` из `compose_run.py` — верно; в текстах песочниц семи
  файлов и `compose_init.py` нет `include`/`extends` (`git grep -i` пуст);
  подменённые `docker` (`compose_run.py:144-148`, `tree_bounds.py:106-107`,
  `role_requests.py:243-245`) отвечают на любой `config` одной конфигурацией
  сценария без `env_file` — второй вызов их не ломает; ни один тест не
  требует ровно одного вызова `config` (`compose_run.py:700-702` берёт
  `configs[0]` при `len >= 1`).

Не подтверждено опытом (опыт не поставить — см. шапку):
- Поведение `docker compose config --no-interpolate --format json` (форма
  `env_file`, путь без `realpath`). Отдельно не проверено ни решением 5, ни
  SPEC: успешен ли этот вызов у файла, где переменная стоит в типизированном
  поле (`ports: ["${DB_PORT}:5432"]`, `cpus: ${CPUS}`, `mem_limit`): без
  интерполяции Compose разбирает литерал `${…}` как значение поля и может
  вернуть ошибку разбора — тогда второй вызов по требованию 7 откажет всем
  прогонам такого проекта. Это пункт 3 вердикта.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | формула заменена префиксом (маски `**/<имя>`, `<каталог>/**` краснеют); `None` передан в `is_protected_path` (перечень артели) или принят за пустой; текст называет защищённое поле. Размер малый, поверхность — простые значения. Тест до кода — `AttributeError`/`ImportError`, безопасно |
| AC-2 | да | проверка пропущена или стоит после `_docker_sockets`/`config` (журнал `docker` не пуст); неразрешённый контекст пропущен fail-open (прогон доходит до `docker`). Не ловит «`None` → пустой перечень» (исход тот же отказ) — закрыто AC-1. Тест до кода: прогон идёт до подменённого `docker` — красен, ограничен пределами песочницы `stand` |
| AC-3 | да | проверка отказывает при защищённых путях (каталог-префикс, точный путь) |
| AC-4 | да | уборка вписана в часть веток или только внутри `try` (исходы до `try`: сокет, `config` ×3, собранная конфигурация, нет сервиса). Не ловит: исключение внутри `try` (оговорено, сверяет ревью). Тест до кода: файл остаётся — красен; зависание подменённого `config` ограничено подменённым `COMPOSE_CONFIG_TIMEOUT_SEC` |
| AC-5 | да | проверка только в ветке `docker is None` (случай (в)); проверка раньше пропуска роли (случай (а)); отказ о путях при защищённых путях (б)/(в) |
| AC-6 | да | защищается только шаблон, `compose_file` не сверяется (раннер и `doctor`) |
| AC-7 | да | версия не поднята / не названы поля и ссылки; константа не входит в ключ. Малый, без поверхности — обосновано |
| AC-8 | частично | ловит: поиск ключа только на нулевом отступе/в блочной форме; `env_file` по выводу `--format json`; путь вне дерева/через `..`; путь с переменной; префикс вместо `is_protected_path`. **Не ловит** (отклонение 1): сбой второго вызова `config --no-interpolate` (предел, код ≠ 0, не JSON) проглочен и прогон идёт дальше — эти исходы есть только в AC-4, где утверждается одно отсутствие копии, а она убирается и после зелёного прогона; `compose_file` не прочитан или не UTF-8 (требование 6) — ни один критерий, мутация «при `UnicodeDecodeError`/`OSError` проверка ключей пропущена» проходит |
| AC-9 | да | поиск только по `^include:`; регистр не учтён; `includes:` принят за ключ. Граница «слова» (`x-include:`, `a.extends:`) не задана ни требованием 6, ни случаями — две реализации (`\b` и «начало строки/пробел/кавычка/`{`/`-`») расходятся; ложный отказ виден, поэтому пункт 4 — мелкий |
| AC-10 | да | `required: false` снимает проверку; относительный путь принят; `$EFV` без скобок пропущен; строка-элемент принята; `None` → перечень артели; исключение `compose_env_file` сверено без `realpath` |

## Зоны
- Требования 1–8 меняют `orchestrator/acceptance.py` и
  `orchestrator/doctor/project_checks.py` — оба в `zones`. `doctor` достаёт
  функцию через `doctor.acceptance` — правка `orchestrator/doctor/__init__.py`
  не нужна.
- Тесты: новый файл по маске и семь файлов записей — в `zones`;
  `tests/` и `docs/codebase-map.md` к тому же в `config.COMMON_ZONES`
  (`orchestrator/config.py:983`) — регенерация карты зону не нарушает.
- Защищённые пути (`config.PROTECTED_PATHS`) задача не трогает; песочница
  ролей не расширяется.
- Ветка задачи стоит на `1ab39a6e2`: `compose_init.py` и `override_rule.py`
  (критерии решения 3) есть только в main — разработчику нужна подтяжка main
  (с регенерацией карты по conventions-core).

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `_compose_prepare`/`_compose_report_run` — новая проверка путей до копии | порядок отказов: роль, id, `DOCKER_HOST`, `docker`, `workdir`, имя, argv, отслеживаемый файл, шаблон (`tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py:912-926`, `:1580-1628`) | да — проверка вставляется, относительный порядок прежних не меняется (требование 4) | те же тесты при записи с путями в `no_paths` | ок |
| запись песочниц семи файлов (`no_paths`) | `compose_run.py:331` (метод `Stand.write_record`), `tree_bounds.py:203`, `compose_record_line.py:235` (помощник `write_record`), `role_requests.py:84` (`PROJECT_HEAD`), `compose_docker.py:323` (тело `test_ac17_real_docker_compose_run`) | да — меняется перечень вымышленной записи, утверждения не меняются | те же тесты; у `compose_docker.py` правка внутри тела теста — без смены утверждений, гейт неослабления считает утверждения (`advance_gates/test_integrity.py:1018`) | ок при условии: дифф — только строка `no_paths` (ревью) |
| `finally` — уборка `compose_env_file` | файл окружения сохраняется после прогона: ни один тест этого не утверждает; отслеживаемый файл не трогается (`compose_run.py:1593`, `:1628`) | да — удаляется только копия этого прогона | AC-4; `compose_run.py:1593`, `:1628` | ок |
| второй вызов `config --no-interpolate` | ни один тест не требует единственного `config` (`compose_run.py:700-702`, `tree_bounds.py:321`, `:329`) | да | те же тесты; отказы второго вызова — **не покрыты** утверждением отказа (только AC-4, уборка) | отклонение 1 |
| `compose_record_checks` — проверка путей до `find_docker` | `DOCKER_NOT_FOUND` без `docker` (`compose_record_line.py:486`), `--services` у каждого `config` (`:363-365`) | да — новых вызовов `docker` нет | те же тесты + AC-5 | ок |
| `COMPOSE_OVERRIDE_RULE` «4: …» | номер > 2 и `+init` до `;` (`test_01m70s01r1h22m9eeyc2atxsng_override_rule.py`), номер > 1 и «вне дерева/privileged/ssh» (`tree_bounds.py:731-747`), ключ по полям (`compose_run.py:1674`) | да при тексте требования 8 | те же + AC-7 | ок |

Раздела «Меняемое поведение» в SPEC нет — смен литералов утверждений задача
не объявляет; по коду их и не нужно.

## Пути обхода гейтов
1. **Неотслеживаемый файл под `no_paths`.** Требования 1 и 7 проверяют, что
   путь лежит под `no_paths`, но не что файл отслеживается git в дереве
   прогона. Частый вид `env_file: [{path: .env.local, required: false}]` с
   `.env.local` в `.gitignore`: чтобы пройти требование 7, Оператор вносит
   путь в `no_paths` (так требует сверка до мержа в «Не входит»), а роль кладёт
   игнорируемый файл с `PYTEST_ADDOPTS=…` в рабочую копию. Гейт зон
   (`orchestrator/fsm_advance.py:852`) видит только коммиты, автокоммит пульта
   игнорируемые файлы не берёт, а прогон гейта внешнего проекта идёт на рабочей
   копии (`orchestrator/advance_gates/acceptance.py:535-540`: «проект не артели
   — рабочая копия, как прежде»). Тот же обход — у шаблона, если проект его не
   отслеживает (`_compose_prepare` проверяет только `is_file`, `:1829`). Нужна
   проверка «отслеживается git» (`ls-files --error-unmatch`, как у
   `compose_env_file` в `:1820`) для шаблона и каждого `env_file`, кроме
   `compose_env_file`, — либо строка принятого риска и пункт сверки Оператора.
2. **Тихий пропуск сбоя второго `config` / чтения `compose_file`** — см.
   AC-8 в таблице: SPEC требует отказ, но тест его не держит; исполнитель,
   сделавший «сбой → пустой `env_file`», пройдёт все критерии.

## Вердикт
`concerns` — SPEC можно вести, отклонения решаются на гейте:

1. **AC-8 не держит отказы второго вызова и чтения `compose_file`**
   (`SPEC.md`, требование 6 «не прочитан или не UTF-8 — отказ», требование 7
   «ошибка вызова … — отказ»; AC-4 утверждает только отсутствие копии).
   Мутации fail-open «сбой `config --no-interpolate` проглочен» и «нечитаемый /
   не UTF-8 `compose_file` не проверяется» не ловит ни один критерий. Дополнить
   AC-8 случаями: предел, код ≠ 0, не JSON второго вызова — отказ с argv, `up`
   и `run` не вызваны; `compose_file` с байтами не UTF-8 и отсутствующий —
   отказ, журнал `docker` пуст.
2. **Обход через неотслеживаемый файл под `no_paths`** (раздел «Пути обхода»,
   п. 1; `orchestrator/advance_gates/acceptance.py:535-540`,
   `orchestrator/fsm_advance.py:852`, `orchestrator/acceptance.py:1829`). Решить:
   требовать отслеживаемость шаблона и `env_file` или записать принятый риск и
   пункт сверки Оператора до мержа («`env_file` и шаблон — отслеживаемые git
   файлы»).
3. **Не проверено, что `config --no-interpolate` проходит на файлах с
   переменными в типизированных полях** (SPEC «Материалы», последняя строка;
   решение 5 проверяло только форму `env_file`). Если Compose отказывает — все
   прогоны таких подключённых проектов после мержа откажут вторым вызовом.
   Дополнить сверку Оператора до мержа («Не входит», строка о записях
   подключённых проектов): `docker compose -f <compose_file> --env-file
   <шаблон> config --no-interpolate --format json` у каждого подключённого
   проекта на `compose` завершается с кодом 0. Опытом этот аудит проверить не
   мог (вызов `docker` отклонён песочницей шага).
4. Мелкое: граница «слова» `include`/`extends` в требовании 6 и AC-9 не задана
   (`x-include:`, `a.extends:`); ложный отказ виден проекту, но две реализации
   разойдутся — назвать правило границы или случай.
5. Мелкое, к сведению: отсутствующий `compose_file` раньше давал отказ «config
   вернул код …», теперь — новый отказ чтения (требование 6); это смена текста
   для одного состояния при требовании 4 «тексты без изменений». Тестами не
   закреплено, ломки нет — достаточно, чтобы ревью не сочло это нарушением.
