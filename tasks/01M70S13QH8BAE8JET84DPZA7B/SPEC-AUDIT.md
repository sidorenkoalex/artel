---
task: 01M70S13QH8BAE8JET84DPZA7B
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac2_executor_runs_request_and_wait_reports_acceptance, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac3_role_suite_run_request_and_executor_report, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac4_wait_reports_queue_position_and_running_without_old_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac8_foreign_task_id_refused_then_own_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac9_plank_file_outside_task_refused_then_plank_file_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac10_extra_key_or_unknown_kind_refused_then_fixed_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac11_request_queued_before_step_refused_after_start_executed, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac12_requests_left_at_step_end_get_step_over_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac14_step_end_interrupts_child_and_child_tears_down, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac16_second_request_starts_after_first_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac18_gate_plank_run_red_despite_green_request_result, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac21_direct_compose_run_in_role_refused, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac22_fallback_ps_and_down_only_own_child_project, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac25_planted_full_request_refused_for_developer_step, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py::test_ac26_executor_refuses_request_of_pytest_own_task; в) пути-признаки (тесты): tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py, tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_compose_record_line.py, tests/test_01m6paj61dp2r2cmm71pj8w0kf_role_env_compose.py, tests/test_01m6qrmyw4jh23mvwf3rdd7vgw_compose_tree_bounds.py, tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py, tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py, tests/test_01m70s13qh8bae8jet84dpza7b_*.py, tests/test_doctor_compose_stands.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032."
spec_sha: 41e4ddbfeb9d01576d9302d47ef8bb1a4165523e
schema_version: 5
---

# SPEC-AUDIT: Раннер compose: шаблон файла окружения — только с защищённого пути, копия удаляется после прогона

Третий круг. Проверена редакция SPEC `41e4ddbf`. Код сверен по main
`4a90f245` (на него ссылается SPEC) и по `origin/main` `b251f901`. В
`b251f901` после `4a90f245` `orchestrator/acceptance.py` сдвинут на +6 строк
после `:90` (`_pytest_env`, `stack.drop_secret_env`). `compose_record_checks`
по-прежнему на `orchestrator/doctor/project_checks.py:768`. Правки не задевают
мест, которые меняет задача.

## ТЗ и SPEC
- Требования ТЗ 1–4 и AC-1…AC-4 ТЗ отражены в SPEC:
  - требование 1 и AC-1/AC-2 SPEC;
  - требование 2 и AC-5;
  - требование 3 и AC-4 — все исходы ТЗ входят в шестнадцать случаев;
  - требование 4.
- ТЗ исключало защиту `compose_file` («Не входит»). Это исключение снято
  решениями эпика №11–№13 и решением гейта №1.2. Требования 6–9 и AC-6…AC-10
  прослеживаются до решений гейта: №1.2, №1.3, №1.5–№1.10 и №2.1–№2.5.
- Мандат ANSWER-1 — седьмой файл в требовании 5 и в `zones`.
- Рамка $45 и строка «монолит принят» (решение №1.4) есть.
- Решения второго возврата перенесены полностью:
  - №2.1 — второй вызов `config`, нечитаемый и не UTF-8 `compose_file`, форма `..` в AC-8/AC-10;
  - №2.2 — требование 9 и случаи AC-2, AC-6, AC-8;
  - №2.3 — сверка до мержа;
  - №2.4 — граница слова в требовании 6 и AC-9;
  - №2.5 — исключение в требовании 4.
- Требований без опоры в ТЗ или решениях не найдено. Противоречий между
  решениями №1.x и №2.x нет.

## Факты против кода
Подтвердилось (main `4a90f245`):
- `orchestrator/acceptance.py:1370` — `COMPOSE_OVERRIDE_RULE` «3: …»;
  `:1382` — `_COMPOSE_KEY_FIELDS`.
- `:1630` — `_compose_config_refusal`: ни `environment`, ни `env_file`, ни
  `include`/`extends` не проверяет.
- `:1684-1693` — `_inside_tree`: `realpath`, относительный путь — не внутри.
- `:1761-1785` — `_compose_tree_refusal`.
- `:1815` — `_compose_prepare`:
  - `:1820-1828` — `ls-files --error-unmatch` по `compose_env_file`;
  - `:1830` — `is_file` шаблона;
  - `:1841` — копия.
- `:1872` — `_compose_report_run`:
  - `:1917` — вызов `_compose_prepare` до `try`;
  - `:1933` — `compose_file` из дерева;
  - `:1935-1962` — первый `config` и его отказы;
  - `try`/`finally` — `:1971`/`:2006-2015`; копию шаблона `finally` не убирает.
- `:2018` — `_report_run`; `:5113` — `report_run = _report_run`.
- `:4344-4347` — правило в ключе итога; константа читается в момент вызова,
  поэтому подмена в AC-7(б) действует.
- `orchestrator/repo_context.py:85` (`resolve`) — `None` при `TargetsError`.
- `repo_context.py:111` (`protected_paths`) — `no_paths` и пути обвязки.
- `orchestrator/config.py:884` (`is_protected_path`) — маски `**/<имя>`,
  `path_mask_matches` для `<каталог>/**`, префикс.
- `orchestrator/project_profile.py:96`: `project: str = field(default="")`.
  `with_tools` (`:458-471`) заполняет поле. Песочницы `stand`
  (`compose_run.py:348-355`, `tree_bounds.py:190-215`) и `compose_docker.py:334`
  строят профиль через `with_tools`. Поэтому ветка «пустое имя проекта» на
  существующих тестах не срабатывает.
- `compose_record_checks` (origin/main `:768`): пропуск в роли, затем
  `find_docker` (`shutil.which`, `acceptance.py:1398-1401` — только `PATH`).
  Состояние (б) AC-5 воспроизводимо подменой `PATH`.
- Утверждения решения №2.2 о коде:
  - `orchestrator/checkpoint.py:933` — запись «шаг завершён с незакоммиченным кодом»;
  - `:1901` — `git add -A`;
  - `orchestrator/advance_gates/acceptance.py:535-540` — рабочая копия у проекта
    не артели без приложений.
- Тексты предпроверок `targets.py:2026-2028`: пути `compose_*` без ведущего `/`,
  без `..` и без пустых сегментов.

Проверено опытом (временный каталог через `tempfile.mkdtemp`, `git` с
`timeout=20`, вне репозиториев пульта): `git ls-files --error-unmatch --`
возвращает:
- отслеживаемый файл — 0;
- файл из `.gitignore`, не добавленный, — 1;
- несуществующий — 1;
- каталог с отслеживаемыми файлами — 0;
- pathspec `deploy/*.env` при отслеживаемом `deploy/t.env` — 0;
- удалённый из дерева, но отслеживаемый — 0;
- вне репозитория — 128.

Коды 0/1/прочее из требования 9 подтверждены. О глобе — отклонение 3.

Не проверено опытом: утверждения о Compose v2.39.4 — форма `env_file` в
`--no-interpolate`, снятие `..`, `ulimits.nofile`. Docker в шаге роли
недоступен, утверждения приняты по опыту Оператора (решения №1.5, №2.1, №2.3).

## Проверяемость критериев
Тесты, запущенные до кода: новый файл импортирует несуществующие
`compose_protection_refusal`, `compose_key_refusal` и `compose_env_file_refusal`
и краснеет на сборе или на отказах. Опасных форм нет:
- `docker` подменён;
- git — в песочнице;
- часы подменяются сдвигом, как `compose_run.py:514-518`;
- рекурсии, порождения процессов и меняющих команд против настоящих
  репозиториев нет.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 (малый, поверхность есть) | да | формула заменена префиксом — маска `**/<имя>` и `<каталог>/**` не защищает; `None`/пустое имя пропущены; отказ не называет второе поле |
| AC-2 (средний) | да | проверка шаблона пропущена или стоит после `config`; неразрешённый контекст принят; отслеживаемость шаблона не проверена (только `is_file`). Равенство исхода выводу функции на том же входе задано. Состояние «дерево с приложениями PLAN» не названо — отклонение 1 |
| AC-3 (средний) | да | проверка ложно отказывает защищённому пути (каталог-префикс, точный путь); второй вызов `config` ломает прогон |
| AC-4 (средний, без поверхности — с объяснением) | да | уборка вписана в ветки по отдельности и пропущена у одной; удаление только внутри `try`. Безусловное удаление в обход «записан копией этого прогона» ловит существующий `compose_run.py:1593` и `:1628` (содержимое отслеживаемого файла сохранено) |
| AC-5 (средний) | да | проверка только в ветке `docker is None`; проверка раньше пропуска в роли; текст не называет проект или компонент |
| AC-6 (средний) | да | `compose_file` не сверяется; сверяется без отслеживаемости (`.gitignore`); `doctor` проверяет только шаблон |
| AC-7 (малый, без поверхности — с объяснением) | да | версия не поднята; правило не входит в ключ |
| AC-8 (средний) | да | ключ ищется только на нулевом отступе; `env_file` по выводу `--format json`; вне дерева пропущен; переменная как обычный путь; префикс вместо `is_protected_path`; сбой второго `config` проглочен; не UTF-8 не проверен; `env_file` без отслеживаемости; `x-include:` принят за ключ |
| AC-9 (малый, поверхность есть) | да | граница слова не проверена или проверена по `\b` (`a.extends:`); регистр не учтён (`Include:`); `? include` без `:` пропущен |
| AC-10 (малый, поверхность есть) | да | `..` без `realpath`; относительный путь принят; `$EFV` без фигурных скобок пропущен; строка-элемент принята; `required: false` снимает проверку; `None` принят |

Строки «Размер проверки» есть у всех десяти критериев. Больших нет. У
критериев-правил AC-1, AC-9 и AC-10 поверхность — публичное имя с простыми
входом и выходом. У AC-4 и AC-7 есть фраза, почему поверхности нет.

## Зоны
- `zones` покрывают оба модуля, новый файл задачи и все семь файлов записей
  песочниц, в том числе `role_requests.py` по ANSWER-1.
- `docs/codebase-map.md` и `tests/` входят в `config.COMMON_ZONES`
  (`config.py:983`). Регенерация карты после новых публичных функций зон не
  требует.
- Защищённых путей задача не трогает. `repo_context.py`, `config.py`,
  `project_profile.py` и `tests/sandbox.py` — только чтение.
- Перечень тестов полон. Записи `runner: compose` есть ещё в двух файлах:
  `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_record.py` и
  `tests/test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py`. Ни раннера, ни
  `doctor` они не зовут: поиск `report_run|run_plank|compose_record_checks|doctor`
  на `origin/main` пуст. Песочницу `compose_run` импортирует только
  `compose_init.py`.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| запись песочниц `no_paths` в шести файлах (`compose_run.py:331`, `tree_bounds.py:203`, `compose_record_line.py:235`, `role_env_compose.py:81`, `doctor_compose_stands.py:105`, `compose_docker.py:323`) | вымышленные записи; ни один тест не утверждает пустой `no_paths` | да | те же тесты с прежними утверждениями | ок. Литералы лежат в методах-помощниках или в функциях модуля, не в фикстурах (`guard._FixtureScope` берёт литералы фикстуры и её помощников первого уровня, `scripts/guard.py:2251-2300`). Находок гейта не ожидается, мандат по ТЗ — решение эпика №3 |
| `PROJECT_HEAD` `role_requests.py:84` | 15 функций мандата ANSWER-1 | да | те же функции, дифф — одна строка | ок по ANSWER-1 |
| `_compose_prepare`: отказы «отслеживается» и «шаблона нет» (`acceptance.py:1820-1833`) | `compose_run.py:1579-1593`, `:1604-1608`, `:1615-1628` | да — остаются раньше новой проверки отслеживаемости (требование 9) | те же тесты | ок |
| первый `config` (`acceptance.py:1935-1962`) | `compose_run.py:672-712` (`configs[0]`, копия в момент вызова), `:885-910` (предел, код, не JSON) | да — второй вызов идёт после всех проверок первого, `configs[0]` — прежний вызов; подменённые `docker` (`compose_run.py:144`, `tree_bounds.py:106`, `role_requests.py:243`) отвечают на любой `config` | те же тесты | ок |
| копия шаблона после прогона | ни один тест не утверждает наличие копии после возврата (поиск `env_rel` — только `not … exists()` и содержимое отслеживаемого файла) | свойство «копия есть после прогона» снимается намеренно (требование 3) | AC-4 | ок |
| `COMPOSE_OVERRIDE_RULE` | `tree_bounds.py:741-744` (номер > 1, «вне дерева», «privileged», «ssh»), `override_rule.py:41-44` (номер > 2, `+init` до первой `;`) | да при условиях требования 8 | те же тесты и AC-7 | ок |
| строка `doctor` `project-compose-<имя>` | `compose_record_line.py` (`--services` у каждого вызова), `doctor_compose_stands.py` | да — новых вызовов `docker` нет, пропуск в роли первым | те же тесты и AC-5 | ок |
| предел места и часы | `compose_run.py:514-518` — сдвиг часов, не счётчик вызовов | да — лишний `left_sec()` второго вызова сдвиг не ломает | те же тесты | ок |

## Пути обхода гейтов
1. **Символьная ссылка на защищённом пути записи.** Поля `compose_file` и
   `compose_env_template` сверяются литералом пути записи (требование 1).
   `env_file` сверяется по `realpath` (требование 7). Пусть проект хранит
   `deploy/compose.yaml` (под `no_paths`, отслеживается) как символьную ссылку
   на незащищённый `docker-compose.yml` в корне. Тогда роль правит цель ссылки,
   и окружение прогона гейта меняется, хотя все проверки зелёные. Роль ссылку
   не создаёт: путь защищён. Но это частая раскладка проектов, и её не называют
   ни требования, ни сверка Оператора до мержа в «Не входит». Отклонение 2.
2. Других путей обхода в рамках требований не найдено. Принятые риски — `build`
   и Dockerfile, маскировка ключей, переиспользование итога после снятия пути из
   `no_paths` — названы в «Не входит» с основанием.

## Вердикт
concerns — четыре отклонения, решить их может Оператор на гейте.

1. **Не названо состояние «дерево с приложениями PLAN»** (требование 9,
   AC-2; SPEC «Требования» п. 9, «Критерии» AC-2 — «состояния, где раннер
   принимает решение»).
   - Прогон с приложениями PLAN идёт во временном дереве
     `appendix_tree._checked_out` (`orchestrator/appendix_tree.py:185`).
   - Приложение накладывается `git apply` без `--index`
     (`appendix_tree.py:65`, `advance_gates/plan_appendix.py:73-99`).
   - Неотслеживаемые файлы рабочей копии переносятся копией
     (`appendix_tree.py:133-145`).
   - Следствие: законное приложение PLAN, которое добавляет новый защищённый
     файл (`env_file` под `no_paths` вместе с правкой `compose_file`), даёт в
     этом дереве неотслеживаемый файл. Требование 9 откажет, хотя сам канал
     приложений и предназначен для защищённых путей.
   - Исход закрытый (не обход), но SPEC это состояние не называет, и критерий
     подключения его не перечисляет.
   - Нужно решение: принять как ограничение (строка в «Не входит») либо считать
     отслеживаемым файл, который положило приложение PLAN.
2. **Символьная ссылка** (раздел «Пути обхода», п. 1; требование 1 против
   требования 7). Варианты решения:
   - сверять `compose_file` и шаблон по `realpath` относительно `realpath`
     дерева, как `env_file`;
   - либо внести в сверку Оператора до мержа пункт «шаблон и `compose_file` —
     не символьные ссылки на незащищённые пути».
3. **Pathspec в `ls-files`** (требование 9; опыт выше): `git ls-files
   --error-unmatch -- 'deploy/*.env'` вернул 0 при неотслеживаемом файле с таким
   литеральным именем рядом с отслеживаемым `deploy/t.env`. Глоб в пути из
   записи или из `env_file` даёт ложное «отслеживается».
   - Риск узкий: путь пишет проект.
   - Закрытая форма — `--literal-pathspecs` или `:(literal)`; SPEC её не
     требует.
   - Тот же вызов у `compose_env_file` (`acceptance.py:1820`) — прежний.
4. **Форма элемента `env_file`** (требование 7, AC-10). Сказано «формы
   `{"path": …, "required": …}`, иная форма — отказ», а AC-10 говорит
   «словарь с `path`».
   - Compose v2 допускает в длинной форме ключ `format` (`raw`).
   - Отказывать ли элементу с лишним ключом, не определено. Две реализации
     разойдутся, а тест этот случай не задаёт.
   - Дефолт без решения — читать AC-10: словарь с `path` принимается, прочие
     ключи не влияют.

Замечание без отклонения: в раздел «Не входит» можно вписать, что `shutil.copyfile`
(`acceptance.py:1841`) идёт по символьной ссылке, которую роль может оставить
неотслеживаемой на месте `compose_env_file`. Поведение прежнее, задача его не
меняет — кандидат в копилку.
