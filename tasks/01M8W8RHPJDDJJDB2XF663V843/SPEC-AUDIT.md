---
task: 01M8W8RHPJDDJJDB2XF663V843
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: в) пути-признаки (тесты): tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py, tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py; д) ТЗ ссылается на ADR: ADR-0035.
spec_sha: 62a27fcff7447f3f7876b800916abd7cdcf08cc1
schema_version: 5
---

# SPEC-AUDIT: команда mutation-run работает у записи проекта с одним компонентом и отчётом

Аудит второй версии SPEC (после возврата с гейта SPEC, решение Оператора №1,
решения 1–3). Глубина — полный разбор.

## ТЗ и SPEC
- Требование ТЗ 1 → SPEC требование 1; уточнение «явное `runner: pult-pytest`
  равносильно незаданному» — решение 3 Оператора. Совпадает.
- Требование ТЗ 2 → SPEC требование 2; добавлены фразы решений 1 и 2 (поля
  читаются из компонента записи; `workdir`/`env` закрывает годность записи).
  Совпадает.
- Требование ТЗ 3 → SPEC требования 3–4. Совпадает.
- AC ТЗ 1–4 → AC-1…AC-4 SPEC; AC-3 вместо случая `workdir` несёт `select` и
  `tools` — решение 1 Оператора; AC-1 добавил случай `runner: pult-pytest` —
  решение 3. «Не входит», зоны, «только чтение», «существующие тесты не
  меняются» перенесены.
- Требований SPEC сверх ТЗ и решений нет. Строки «Поверхность решения» и
  критерий подключения (AC-4) — форма записи (skills/spec-authoring.md:120-122).
- Неоднозначность, унаследованная из ТЗ: «не задано ни одно из полей» не
  говорит, считается ли заданным пустое значение (`install: []`, `select: []`,
  `report_args: []`, `tools: {}`). См. «Факты против кода» и вердикт, п.1.

## Факты против кода
Подтвердилось (рабочий каталог, HEAD 4d336523a):
- `orchestrator/mutation_run.py:380-395` — `_profile_refusal`: `multi` →
  отказ; раннер ≠ `pult-pytest` → отказ; затем `suite_run._profile_command`;
  не список → `PROFILE_REFUSAL` (:394). Текст — `mutation_run.py:80`.
- `mutation_run.py:398-400` — `_command` берёт тот же `_profile_command`;
  вызывается в `_mutate` (:563). Вызов отказа в `cmd_mutation_run` — :926.
- `mutation_run.py:515-519` — ключи pytest и `--junitxml={report}` идут через
  `extra` в `acceptance.run_full_suite`.
- `acceptance.py:4272-4276` — при `_reported(command)` уходит в
  `_run_full_suite_reported`, `extra` туда не передаётся.
- `suite_run.py:333-361` — `_profile_command`: при `report` строится
  `Profile`, при `acceptance.reported(profile)` возвращается профиль; иначе —
  список.
- `project_profile.py:547-557` — `reported`: истинно у `from_components` с
  `report`, у `test_profile` — только при раннере `pytest-own`/`compose`.
  Значит AC-2 (test_profile + junit-xml) сегодня идёт каналом списка — «как
  сейчас» верно.
- `repo_context.py:189-190` — `values` только из `targets.PROFILE_FIELDS`
  (`targets.py:60`); `select`, `tools`, `report_args` туда не входят
  (они в `COMPONENT_FIELDS`, `targets.py:136-153`). Решение 2 верно.
- `targets.py:104` (`PROFILE_RUNNER_DEFAULT = "pult-pytest"`), `:110`
  (`PROFILE_OWN_RUNNER_ONLY`), `:114` (`PROFILE_PROJECT_RUNNERS`),
  `:1681-1688` (`workdir`/`env` у единственного компонента только при
  собственном раннере). Решение 1 верно.
- `targets.yaml:55-70` — запись пульта: компонент `default`, команда
  `[python3, -m, pytest]`, `report: junit-xml`, `full_suite: ci`, `ci_job`,
  `failure_errors`; полей `install`/`select`/`tools`/`report_args` нет.
- `COMPONENT_REPORTS = ("junit-xml", "pult-vitest")` (`targets.py:170`) —
  случай AC-3 «отчёт не junit-xml» строится годной записью (`pult-vitest`).
- Тест `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py:1081` —
  `test_ac15_other_test_profile_refused` (pytest-own); решение 3 ссылается на
  :1080 (пустая строка перед `def`) — несущественно.

Факт, не учтённый SPEC (основа отклонения 1):
- Виды значений: у компонента `install` — вид `command` → `list`, пустой
  список не годен (`targets.py:138`, `:1818-1819`, `:2013-2014`); `select`,
  `report_args` — `list0`, пустой список годен (`targets.py:143-144`,
  `:2009-2015`); `tools: {}` годно (`targets.py:1876-1883`). У записи
  `test_profile` `install` — `list0` (`targets.py:67`), и песочница образца
  ставит `install: []` в КАЖДУЮ запись проекта
  (`tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py:102`).
  `profile_of` отдаёт `install` в `values` (поле из `PROFILE_FIELDS`).

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | `profile_refusal` оставлен как `_profile_refusal` (отказ на `Profile`) — не пусто; `run_command` отдаёт `Profile`/результат `_profile_command` — не список; явное `runner: pult-pytest` трактуется как чужой раннер — отказ. До кода: имени нет → провал утверждения о наличии имени. |
| AC-2 | да | правка ломает канал test_profile (например, отказ всему, что не компонент, или чтение команды только из `components:`) — отказ/пустой список. Не ловит реализацию «ключ `install` есть — отказ», если запись теста без `install: []` (отклонение 1). До кода: имени нет → красный. |
| AC-3 | да | снят любой из случаев отказа: `multi`, раннер, отчёт ≠ junit-xml, команда не pytest, поле `select`/`tools`/`install`/`report_args` (включая чтение только из `profile_of`, решение 2); иной текст отказа. До кода: имени нет → красный. |
| AC-4 | да | команда зовёт `profile_refusal`, но гонит `Profile` (старый `_command`) — `extra` с `--junitxml` теряется (acceptance.py:4272-4276), отчёта мутации нет → исход «неизвестен», не «убита»; команда не подключена к `profile_refusal` — отказ на записи-компоненте. До кода: отказ «профиль проекта не поддержан» → красный; рекурсии/порождения процессов нет — песочница образца с `file://` origin, патч в песочнице, предел из `full_suite_timeout_sec`. |

- Строки «Поверхность решения» у AC-1…AC-3 есть, публичные имена, вход/выход
  простые. AC-4 — критерий подключения исхода «успех»; исход «отказ» держит
  существующий `test_ac15_other_test_profile_refused` (:1081) — решение 3.
- Раздела «Зелёный с рождения» нет — верно: ни один критерий не проходит на
  коде базы (новых имён нет; AC-4 на базе получает отказ).
- Замечание (не отклонение): в AC-3 нет случая `runner: compose`
  (требование 2 его называет). Мутация «отказ только при `pytest-own`»
  компоненту compose не откроет дорогу, если реализация проверяет `workdir`:
  запись compose всегда несёт `workdir` (`targets.py:1389-1392`).

## Зоны
- Зоны SPEC: `orchestrator/mutation_run.py`,
  `tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py` — покрывают
  требования 1–4: всё решение внутри модуля команды (вызовы
  `repo_context.profile_of`, `targets`, `acceptance.is_pytest_command` —
  только чтение).
- Защищённые пути не задеты; песочница ролей не расширяется.
- Карта `docs/codebase-map.md` поменяется (новые публичные `profile_refusal`,
  `run_command`) — регенерация по conventions-core, не зона.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `_profile_refusal` → `profile_refusal` (mutation_run.py:380) | отказ `pytest-own` через команду — tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py:1081 | да | тот же тест + AC-3 | остаётся |
| Отказ записи из нескольких компонентов / не pytest / не junit-xml | mutation_run.py:384-394; тестов на команду нет | да, расширено полями компонента | AC-3 | усиление |
| Канал прогона test_profile + junit-xml (`_command`, :398) | все сценарии tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py (запись :88-106 с `install: []`) | да, при условии, что `install: []` не считается «заданным» | AC-2 + существующий файл | см. отклонение 1 |
| Передача `extra` (ключи pytest, `--junitxml`) mutation_run.py:515-519 | сценарии файла 01m5npk (разбор junit `classify`) | да, без изменений | AC-4 + существующий файл | остаётся |
| Тексты команды | tests/test_01m5pwfgjqnv8ysan5mf0ckhvw_mutation_run_texts.py (не зовёт `_profile_refusal`/`_command`) | да | тот же файл | не трогается |
| `suite_run._profile_command`, канал `_run_full_suite_reported` | tests/test_suite_run.py:245, :453, :500; tests/test_report_outcome_module.py:1654 | да — модули вне зон | те же тесты | не трогается |

Поиск по `tests/`: `_profile_refusal` и `mutation_run._command` не патчит и
не зовёт ни один тест (совпадения `_profile_refusal_exit` — другой модуль,
`fsm_merge_gate`). Существующие тесты ломаются только при реализации по
отклонению 1. Раздела «Меняемое поведение» нет — верно: ожидания тестов не
меняются.

## Пути обхода гейтов
- Буквальное «не задано ни одно из полей» как «ключ есть в записи» и
  применение той же проверки к `test_profile` (поле `install` у него есть
  почти всегда — `install: []`) — отказ всем прежним записям; AC-2 этого не
  ловит, если автор тестов положит запись без `install` (отклонение 1).
  Обратная ловушка: «значение истинно» пропускает `select: []`,
  `report_args: []`, `tools: {}` — SPEC не говорит, верно ли это.
- `run_command` можно реализовать отдельно от `profile_refusal` (например,
  список из `values["command"]` при любом профиле) — AC-3 проверяет только
  `profile_refusal`, но команда сначала отказывает (:926), так что прогон
  чужого профиля невозможен. Обхода нет.
- AC-4 можно было бы пройти, оставив прогон каналом `Profile` и читая исход
  по коду возврата, — нет: `classify` читает только свой junit-отчёт
  (mutation_run.py:413-420), без `extra` его нет → «неизвестен».

## Вердикт
concerns — одно отклонение, решаемое Оператором на гейте:

1. Не определено, «задано» ли поле с пустым значением
   (SPEC требование 1 и 2; ТЗ «Требуется» п.1). Факты:
   `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py:102` — `install: []`
   в каждой записи песочницы образца; `orchestrator/targets.py:67` (`install`
   у test_profile — `list0`), `:143-144`, `:2009-2015` (`select`,
   `report_args` — `list0`, пустое годно), `:1876-1883` (`tools: {}` годно);
   `orchestrator/repo_context.py:189-190` отдаёт `install` в `values`.
   Реализация «ключ есть — отказ», применённая и к `test_profile`, роняет
   все сценарии файла 01m5npk, а AC-2 её ловит, только если запись AC-2
   несёт `install: []`. Предложение: одной фразой в требовании 1 — «пустое
   значение (`[]`, `{}`) равносильно незаданному полю» (либо обратное) и в
   AC-2 — запись test_profile с `install: []`, как в образце.

Замечания без отклонения: нет случая `compose` в AC-3 (закрыт `workdir`,
`targets.py:1389-1392`); решение 3 ссылается на тест :1080 вместо :1081.
