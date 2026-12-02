---
task: 01M8W8RHPJDDJJDB2XF663V843
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: команда mutation-run работает у записи проекта с одним компонентом и отчётом

## Подход
Правка — только `orchestrator/mutation_run.py`. Закрытые `_profile_refusal`
и `_command` заменяются публичными `profile_refusal(target) -> str` и
`run_command(target) -> list[str]`; `_profile_refusal` остаётся синонимом.

Запись из одного компонента с `report` (у такой записи
`suite_run._profile_command` отдаёт объект профиля, а не список) решается в
самом модуле команды, по полям компонента из `targets.target` (а не только
по ответу `repo_context.profile_of`, который не отдаёт `select`, `tools`,
`report_args`):
- непустое любое из `workdir`, `install`, `env`, `tools`, `report_args`,
  `select` — отказ `PROFILE_REFUSAL` (пустое значение = поле не задано);
- `report` не `junit-xml` — отказ;
- команда не pytest (`acceptance.is_pytest_command`) — отказ;
- иначе команда — список строк `command` компонента.
Мультикомпонентная запись и раннер не `pult-pytest` отказывают, как прежде
(проверки по `profile_of` остаются первыми). Прочие записи (`test_profile`,
компонент без `report`) идут прежним путём `suite_run._profile_command`.
Ключи pytest и отчёт junit команда передаёт через `extra` как прежде —
`_mutate` получает команду из `run_command`.

## Шаги
1. `mutation_run.py`: помощник `_reported_component(target)` (поля
   единственного компонента с `report` либо `None`), `profile_refusal`,
   `run_command`; `cmd_mutation_run` и `_mutate` зовут публичные имена;
   `_profile_refusal` — синоним. Регенерация `docs/codebase-map.md`.
2. Прогон долгоживущих тестов задачи
   `tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py` и существующих
   тестов модуля (`tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py`
   и др. по `grep mutation_run tests/`).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1, 2 (AC-1, AC-4) |
| 2 | 1, 2 (AC-3) |
| 3 | 1 |
| 4 | 1 (suite_run не трогается) |

## Влияние на систему
Затрагивается только допуск записи к команде `mutation-run`: запись-компонент
с отчётом, ранее отвергнутая, теперь гонится каналом списка-команды pytest —
тем же, что у `test_profile`. Остальные отказы (мульти, чужой раннер, не
pytest, отчёт не junit, поля компонента) сохраняются; `suite_run`,
`project_profile`, `acceptance`, `repo_context` не меняются. Гейты и тесты не
ослабляются; существующий тест отказа `pytest-own` остаётся. Откат — revert
коммита задачи.

## Риски
- Поля компонента читаются вторым вызовом `targets.target` — та же проверка
  записи, что у `profile_of`; при ошибке чтения отказ приходит прежним
  текстом «не прочитан» из `_profile_command`.
- Запись годна для `targets.target`, но `profile_of` её профиль не читает
  (у компонента нет `weakening_scope`/`mutation_claim_scope`) — ветка
  компонента такую запись не берёт: `_reported_component` отдаёт `None`
  при исходе `profile_of` не `PROFILE_PRESENT`, и отказ «не прочитан»
  приходит из `_profile_command`, как на базе (REVIEW итерации 1, R1-F1).

## Итерация 2 (REVIEW, R1-F1)
- `orchestrator/mutation_run.py::_reported_component` — первой строкой
  проверка `repo_context.profile_of(target).outcome == PROFILE_PRESENT`;
  так согласованы и `profile_refusal`, и `run_command`.
- Тест `tests/test_mutation_run_profile.py` (файл задачи в `tests/`
  залочен): компонент без `weakening_scope` — без `runner` и с
  `runner: pytest-own` — отказ «не прочитан»; прочитанный профиль с
  `pytest-own` — «не поддержан». Мутация (условие снято) — 2 из 3 красные.
- Прогон: `tests/test_mutation_run_profile.py`,
  `tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py` — 15 passed;
  карта регенерирована.

## Предложения системе
- `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py` в среде роли
  разработчика: 17 из 17 тестов висят по таймауту (включая
  `RegistrationTest::test_ac14…`, не связанный с правкой) — тесты команды
  модуля роль локально проверить не может; нужен либо прогон без обёртки git
  роли, либо пометка о зависимости от среды (то же видел test_author).
- Гейт приёмки гоняет долгоживущие файлы интерпретатором пульта по PATH
  (запись пульта — компонент с `report`, `acceptance._run_full_suite_reported`
  берёт `python3` как есть, мимо `stack.pytest_python_executable`), а
  `stack._main_copy_root()` из worktree проекта
  (`.artel/projects/artel/worktrees/<id>`) указывает на
  `.artel/projects/artel/repo`, где `.artel/venv` нет: любой тест, чей
  внутренний прогон идёт через `acceptance._pytest_command` (`-p timeout`,
  `-p xdist`), на гейте краснеет «итог неизвестен», хотя в среде роли зелен.
  Класс «окружение гейта ≠ окружение роли» — завести задачу на
  `stack.pytest_python_executable` (искать venv в `config.ROOT` пульта, а не
  в общем `.git` worktree) или на интерпретатор внешнего прогона гейта.

## Ответ на эскалацию (ANSWER-1)
- Вопрос 1 — вариант (а): Оператор поставил pytest-timeout 2.4.0,
  pytest-xdist 3.8.0 и execnet 2.1.2 в интерпретатор pyenv 3.13.12 пульта.
  Код зоны (orchestrator/mutation_run.py, коммит 95a6aeead) не меняется.
- Вопрос 2 — нет: AC-4 не правится.
- В этом шаге: после подтяжки main (c6a643db4) регенерирована карта
  docs/codebase-map.md (built_at_sha); повторный прогон
  tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py — 12 passed за 4.2 с.
