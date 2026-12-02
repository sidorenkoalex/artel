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
   пульта (поле `runner` не задано; явное `runner: pult-pytest` равносильно
   незаданному полю) и командой запуска pytest, у которого не
   задано ни одно из полей `workdir`, `install`, `env`, `tools`,
   `report_args`, `select`, команда `mutation-run` не отказывает и гонит
   патчи той же командой компонента в виде списка — тем же каналом, что у
   записи `test_profile` прежнего вида. Свои ключи pytest и свой отчёт junit
   команда передаёт как сейчас. Поле с пустым значением (`install: []`,
   `select: []`, `report_args: []`, `tools: {}`) равносильно незаданному
   полю: отказа требования 2 оно не даёт. Какие пустые значения
   представимы, решает проверка записи: у компонента годны `select: []` и
   `report_args: []` (вид `list0`, `targets.py:143-144`), а `install` —
   вид «команда» (`targets.py:138`), пустой список проверку записи не
   проходит, и `profile_of` отдаёт «не прочитан»
   (`repo_context.py:169-172`); `install: []` годно только у записи
   `test_profile` (вид `list0`, `targets.py:67`; записи песочницы образца
   `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py:102`).
2. Отказ с текстом «профиль проекта не поддержан командой mutation-run»
   остаётся у записи из нескольких компонентов, у раннера `pytest-own` и
   `compose`, у отчёта не `junit-xml`, у команды не pytest и у компонента с
   любым из полей требования 1 (`workdir`, `install`, `env`, `tools`,
   `report_args`, `select`) с непустым значением. Проверка полей читает поля компонента записи
   проекта, а не только ответ `repo_context.profile_of`: тот не отдаёт
   `select`, `tools` и `report_args`. Поля `workdir` и `env` у единственного
   компонента допустимы только при раннере `pytest-own` или `compose`
   (`targets.py:1681-1688`), поэтому их случаи закрывают проверка годности
   записи и отказ по раннеру `pytest-own`.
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
`failure_errors`, `full_suite: ci`, `ci_job`, `select: []`,
`report_args: []`), `profile_refusal` возвращает пустую строку, а
`run_command` — список `["python3", "-m", "pytest"]`. Отдельный случай — та
же запись с явным `runner: pult-pytest`: тот же исход (пустая строка и тот же
список). Поля `select: []` и `report_args: []` в записи обязательны: пустое
значение равносильно незаданному полю (требование 1), и реализация «ключ
есть — отказ» на этом критерии краснеет. `install: []` у компонента в записи
нет: такую запись проверка записи отвергает (требование 1).
Поверхность решения: orchestrator.mutation_run.profile_refusal(target: str) -> str; orchestrator.mutation_run.run_command(target: str) -> list[str]

AC-2. На записи прежнего вида `test_profile` с `report: junit-xml` и
`install: []` (как записи песочницы образца,
`tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py:102`)
`profile_refusal` возвращает пустую строку, а `run_command` — тот же список
`["python3", "-m", "pytest"]`, как сейчас.
Поверхность решения: orchestrator.mutation_run.profile_refusal(target: str) -> str; orchestrator.mutation_run.run_command(target: str) -> list[str]

AC-3. `profile_refusal` возвращает отказ с прежним текстом «профиль проекта
не поддержан командой mutation-run» — отдельным случаем на каждую запись:
два компонента; компонент с `runner: pytest-own`; компонент с отчётом не
`junit-xml`; компонент с командой не pytest; компонент с непустым
`select`; компонент с непустым `tools`; компонент с непустым `install`;
компонент с непустым `report_args`.
Случаи `select`, `tools` и `report_args` — поля, которых нет в ответе
`repo_context.profile_of`; каждый из них обязан дать отказ.
Поверхность решения: orchestrator.mutation_run.profile_refusal(target: str) -> str

AC-4. Сценарий на песочнице команды (образец — песочница
`tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py`): проект с записью
вида AC-1 (с `select: []` и `report_args: []`, без `install`), один патч, ломающий модуль под тестом, команда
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
- Решения Оператора на гейте SPEC (возврат по аудиту, отклонения 1–3), все
  проверяются тестами функции `profile_refusal` на записях песочницы, файлов
  не меняют: решение 1 (`workdir` в AC-3 заменён случаями `select` и
  `tools`; правило `workdir`/`env` — требование 2) — AC-3; решение 2 (поля
  читаются из компонента записи, не только из `profile_of`) — AC-3, случаи
  `select`, `tools`, `report_args`; решение 3 (явное `runner: pult-pytest`
  равносильно незаданному) — AC-1, отдельный случай; отказ через команду при
  `runner: pytest-own` держит существующий тест
  (`tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py:1081`), в AC-4
  отдельного случая нет. Решение второго возврата (поле с пустым значением
  равносильно незаданному) — требования 1, 2; AC-1 и AC-2, AC-3 (отказ —
  только на непустых значениях). Решение третьего возврата (уточнение
  решения №2.1: у компонента `install` — вид «команда», пустой список
  проверку записи не проходит) — требование 1; AC-1 и запись AC-4 несут
  `select: []` и `report_args: []` вместо `install: []`, `install: []`
  остаётся только в AC-2 у записи `test_profile`; проверяется тестами
  функции `profile_refusal` на записях песочницы, файлов не меняет.
  Сверено: `targets.py:67` (`install` профиля — `list0`), `targets.py:138`
  (`install` компонента — «команда»), `targets.py:143-144` (`report_args`,
  `select` компонента — `list0`), `repo_context.py:169-172`,
  `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py:102`; существующие
  тесты не меняются. Сверено с кодом: `targets.py:104` (умолчание
  раннера `pult-pytest`), `targets.py:110`, `:1681-1688`,
  `repo_context.py:189-190`.
