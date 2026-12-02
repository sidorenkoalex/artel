---
task: 01M8W8RHPJDDJJDB2XF663V843
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/mutation_run.py, tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py
budget_usd: 25
---

# SPEC: команда mutation-run работает у записи проекта с одним компонентом и отчётом

## Контекст
Решение Оператора — черновик ADR-0035, п.7в («Предпосылка», «Порядок задач»,
ТА2-0). С коммита a9909ccc запись пульта в `targets.yaml` — один компонент
`default` с командой pytest и отчётом junit-xml. Для такой записи
`suite_run._profile_command` отдаёт сам профиль, а не список, и
`orchestrator/mutation_run.py::_profile_refusal` (строки 380-395) отказывает
текстом «профиль проекта не поддержан командой mutation-run». Доказательство
мутацией у задач пульта поэтому неисполнимо. Просто пропустить профиль дальше
нельзя: прогон мутации передаёт свои ключи pytest и путь своего отчёта junit
через `extra` (`mutation_run.py:515-519`), а канал набора с итогом из отчёта
(`acceptance._run_full_suite_reported`) `extra` не передаёт. Тесты команды
построены на записи прежнего вида `test_profile`; случая записи-компонента с
отчётом в них нет.

## Требования

1. У записи проекта из одного компонента с отчётом `junit-xml`, раннером
   пульта (поле `runner` не задано) и командой запуска pytest, у которого не
   задано ни одно из полей `workdir`, `install`, `env`, `tools`,
   `report_args`, `select`, команда `mutation-run` не отказывает и гонит
   патчи той же командой компонента в виде списка — тем же каналом, что у
   записи `test_profile` прежнего вида. Свои ключи pytest и свой отчёт junit
   команда передаёт как сейчас.
2. Отказ с текстом «профиль проекта не поддержан командой mutation-run»
   остаётся у записи из нескольких компонентов, у раннера `pytest-own` и
   `compose`, у отчёта не `junit-xml`, у команды не pytest и у компонента с
   любым из полей требования 1 (`workdir`, `install`, `env`, `tools`,
   `report_args`, `select`).
3. Решение — публичными функциями модуля `orchestrator/mutation_run.py`:
   `profile_refusal(target: str) -> str` (пусто — команда работает; закрытое
   имя `_profile_refusal` остаётся только синонимом либо уходит) и
   `run_command(target: str) -> list[str]` (команда прогона мутаций).
4. Правка — только в модуле команды мутаций; команда `suite-run` и её выбор
   канала не меняются.

## Критерии приёмки

Записи проектов во всех тестах — в песочнице (`targets.yaml` песочницы);
настоящая запись пульта не читается. На коде базы новых имён нет: тест падает
провалом проверки (утверждение о наличии имени), а не ошибкой импорта или
атрибута. Каждый тест несёт строку «Ловит мутацию: …»; долгоживущий
сценарий — один (AC-4).

AC-1. На записи того же вида, что запись пульта (один компонент `default`,
команда `[python3, -m, pytest]`, `report: junit-xml`, `long_lived_dir`,
`failure_errors`, `full_suite: ci`, `ci_job`), `profile_refusal` возвращает
пустую строку, а `run_command` — список `["python3", "-m", "pytest"]`.
Поверхность решения: orchestrator.mutation_run.profile_refusal(target: str) -> str; orchestrator.mutation_run.run_command(target: str) -> list[str]

AC-2. На записи прежнего вида `test_profile` с `report: junit-xml`
`profile_refusal` возвращает пустую строку, а `run_command` — тот же список
`["python3", "-m", "pytest"]`, как сейчас.
Поверхность решения: orchestrator.mutation_run.profile_refusal(target: str) -> str; orchestrator.mutation_run.run_command(target: str) -> list[str]

AC-3. `profile_refusal` возвращает отказ с прежним текстом «профиль проекта
не поддержан командой mutation-run» — отдельным случаем на каждую запись:
два компонента; компонент с `runner: pytest-own`; компонент с отчётом не
`junit-xml`; компонент с командой не pytest; компонент с `workdir`;
компонент с `install`; компонент с `report_args`.
Поверхность решения: orchestrator.mutation_run.profile_refusal(target: str) -> str

AC-4. Сценарий на песочнице команды (образец — песочница
`tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py`): проект с записью
вида AC-1, один патч, ломающий модуль под тестом, команда
`mutation-run <id> --ref head --tests <файл> --wait` — контрольный прогон
зелёный, в таблице исхода строка «убита» с узлом теста. Критерий подключения
команды к решению AC-1 (исход «успех»); команда не зависит от состояния
задачи в FSM, поэтому состояния не перечисляются — проверяется сам исход
команды на этом входе.

## Не входит

- Запись журнала о прогоне, отметка запуска под ролью, вид падения, подача
  патча из файла — задачи «б» ADR-0035 п.7в.
- Канал прогона набора с профилем итога из отчёта
  (`acceptance._run_full_suite_reported`) и команда `suite-run` (модуль
  прогонов набора `suite_run` вне зон).
- Запись пульта в `targets.yaml`.
- Изменение существующих тестов: отказ для `runner: pytest-own`
  (`tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py:1081`) остаётся
  как есть.
- Правка модулей `suite_run`, `project_profile`, `acceptance`,
  `repo_context` пакета оркестратора — только чтение; вызывающие функций из
  фактов ТЗ (`advance_gates.acceptance`, `advance_gates.tests_writing`,
  `advance_gates.two_sided`, `advance_gates.test_integrity`, `notes`,
  `stack`, `suite_lock`) к задаче не относятся.
- Полный зелёный набор `tests/` и CI ветки — их держит пульт.

## Материалы

- ТЗ: факты 1-5 (`targets.yaml:55-70`; `suite_run._profile_command`,
  строки 333, 351-361; `project_profile.reported`, строки 547-557;
  `orchestrator/mutation_run.py:380-395`, `:515-519`;
  `acceptance._run_full_suite_reported`, строки 4272-4276).
- Рамка Оператора в ТЗ: $30; набор моделей — по умолчанию.
