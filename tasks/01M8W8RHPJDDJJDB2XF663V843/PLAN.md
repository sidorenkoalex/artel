---
task: 01M8W8RHPJDDJJDB2XF663V843
type: plan
author_role: developer
status: escalate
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

## Эскалация

**Вопросы** (по блокирующести):

1. Как снять красный AC-4 на гейте приёмки, если причина — среда гейта, а не
   код зоны? Варианты:
   а) Оператор чинит среду пульта: ставит `pytest-timeout` и `pytest-xdist`
      в интерпретатор, которым пульт гоняет гейт (pyenv 3.13.12), либо
      запускает пульт из `.artel/venv`; затем `advance` без правки кода;
   б) отдельная задача на `orchestrator/stack.py::pytest_python_executable`
      / `_main_copy_root` (venv пульта для worktree проекта) — эта задача
      ждёт её мержа (`Зависимости мержа: <id новой задачи>`);
   в) расширение зон задачи на `orchestrator/stack.py` и правка поиска venv
      здесь (требует решения Оператора: SPEC «Не входит» запрещает правку
      модулей вне `mutation_run`).
   Дефолт при молчании: (а) — код зоны не меняется, шаг сдаётся заново как
   `ready` после ответа.
2. Нужна ли правка теста `amend-tests` (например, подмена
   `stack.pytest_python_executable` в AC-4 на интерпретатор с плагинами)?
   Варианты: нет / да. Дефолт: нет — тест проверяет поведение верно, в среде
   с плагинами зелен; подмена спрятала бы дефект среды.

**Контекст**:
- Код задачи — коммит 95a6aeead (`orchestrator/mutation_run.py`:
  `profile_refusal`, `run_command`, `_reported_component`); в среде роли
  `tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py` — 12/12 зелёные
  (AC-4 — 6.6 с).
- Отказ гейта: `test_ac4_command_kills_mutation_on_component_entry` —
  «отказ — тесты красные без мутаций: контрольный прогон — итог неизвестен»;
  вывод гейта начинается с `[stack] venv не найден…` и несёт
  `PytestConfigWarning: Unknown config option: timeout` — интерпретатор гейта
  (pyenv 3.13.12) без `pytest-timeout`.
- Механизм: в песочнице `config.VENV_DIR` временный → `_main_copy_root()`
  даёт `/Users/al.sidorenko/projects/artel/.artel/projects/artel/repo` (общий
  `.git` worktree; venv там нет) → `sys.executable` (pyenv) →
  `acceptance._pytest_command` добавляет `-p timeout` (`acceptance.py:68-70`)
  и `-p xdist` (`acceptance.py:4283-4284`) → pytest не стартует → отчёта
  junit нет → `mutation_run.classify` отдаёт «итог неизвестен».
- Воспроизведено в шаге: подмена `stack.pytest_python_executable` на
  `/usr/bin/python3` (без плагинов) даёт ровно тот же текст провала AC-4;
  без подмены — зелено.
- Тот же канал у записи `test_profile` (образец
  `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py`) — он краснел бы на
  гейте так же; дефект не в развилке «компонент/профиль».

**Блокирует**: переход `in_dev -> verifying` (гейт приёмочных/долгоживущих
тестов); в зоне задачи (`mutation_run.py`) правки, снимающей отказ без
нарушения AC-1 (`run_command` == `["python3", "-m", "pytest"]`) и
требования 4, нет.
