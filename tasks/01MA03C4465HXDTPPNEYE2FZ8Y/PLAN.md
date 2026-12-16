---
task: 01MA03C4465HXDTPPNEYE2FZ8Y
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Прогноз режима приёмки именованного набора при создании задачи

## Подход

Добавить чистую `models.acceptance_forecast(task, policy, trial_reason, diagnostic_error)`: ручная политика имеет приоритет, автоматическая различает пробную причину, условный прогноз и недоступные сведения. Текущий состав разбирается штатной `task_set_members`; история и порог остаются только в `set_trial_reason`. Все сообщения ограничены моментом создания и сохраняют ручные решения по SPEC и слиянию.

В `catalog.cmd_new` заменить безусловную ручную приёмку получением снимка созданной строки, штатной политики и пробной причины. Исключения перехватываются только при чтении диагностики после успешного создания; доступные имя и состав сохраняются даже при сбое чтения строки. Путь без набора не получает новой диагностики.

## Возврат из merge_gate: пустая ошибка диагностики

Причина подтверждена чтением кода: `catalog.cmd_new` передаёт `str(exc)`,
а `models.acceptance_forecast` проверяет истинность строки. Поэтому
`sqlite3.OperationalError()` теряется и даёт обычный прогноз.

План исправления требования 4 / AC-4/8:
1. В существующем диагностическом перехвате сохранить текст ошибки после
   удаления краевых пробелов либо имя класса, если текста нет.
2. В чистой функции отличать `diagnostic_error is not None` от отсутствия
   ошибки; для переданной пустой/пробельной строки дать непустое объяснение.
3. Добавить малый тест этого различия в `tests/test_models.py`, не меняя
   закреплённых функций и кода уровня модуля; проверить его красноту.
4. Настоящим `cmd_new` в изолированном стенде проверить ошибку без текста,
   пробельный текст и нормальный исход при двух завершениях. Повторить
   прежние AC, регенерировать карту и пройти guard.

Границы перехвата, гейт, допуск и создание не меняются. Нового постоянного
сценария команды нет; опыт возврата фиксируется в этом документе.

## Шаги

1. Реализовать чистую функцию прогноза в `orchestrator/models.py` и подключить её после создания в `orchestrator/catalog.py`.
2. Проверить зафиксированные малые тесты AC-1–5 и сценарии AC-7/8 в `tests/test_models.py`; не дублировать и не менять тесты автора. Выполнить планку AC-6/9 штатной командой `plank-run`.
3. Регенерировать карту кода, проверить diff и артефакт через `scripts/guard.py`, записать результаты и передать PLAN со статусом ready.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1: штатные источники, отсутствие пересчёта и действий | 1, 2 (AC-6) |
| 2: ручная, пробная и условная приёмка, момент прогноза | 1, 2 (AC-1/2/7) |
| 3: состав и исключения истории, без набора и канарейка | 1, 2 (AC-3/5/9) |
| 4: текущий состав, история и локальная обработка сбоев | 1, 2 (AC-4/8/9) |
| 5: реальный new на изолированном стенде | 2 (AC-7/8), 3 |

## Влияние на систему

Меняется только диагностический вывод `new --set`. Допуск, пробный порог, автогейт, состояния, записи БД и политика гейтов не меняются. `gates.py`, `store.py`, `fsm_autogate.py` используются только для чтения. Зафиксированные тесты остаются неизменными; дополнительных сценариев нет. Полный набор запускают CI и приёмка. Откат — revert коммита изменения кода; миграций и новых сохранённых данных нет. Бюджет SPEC достаточен.

## Риски

Перехват ошибки создания вместо диагностики исказил бы успешность команды: обработка ограничена отдельным участком после создания. Отсутствие пробной причины не должно обещать одобрение: сообщение явно оставляет остальные условия на гейте. Сбой чтения текущего состава не подменяется повреждением исторической строки.

## Предложения системе

- После ANSWER-1 обнаружен следующий штатный отказ: фиксация модульной функции через `amend-tests` закрыла перечень общего файла, но не смешение стилей относительно базы ветки. `scripts/guard.py::pytest_style_errors_from_files` и `advance_gates/test_form.py` проверяют это отдельно. Предложение: перед фиксацией изменения тестов проверять также форму полного diff ветки; нынешний отказ не обходить изменением гейта.
- Отказ `advance`: `tests/test_models.py::test_forecast_blank_diagnostic_error_is_not_success` добавлен разработчиком вне закреплённого перечня общего файла. `coding-standards` допускает свои малые тесты на непокрытые свойства, но не уточняет запрет добавлять их в общий файл с закреплёнными функциями; `orchestrator/advance_gates/module_code.py::_file_findings` такие добавления отклоняет. Уточнить скил: новые проверки разработчика размещать отдельно либо предварительно получать мандат `amend-tests`. Нынешний тест сохранён; удаление/перенос существующей функции требует решения Оператора.

## Результаты реализации и проверки

Ниже сохранены результаты первой сдачи; результаты исправления возврата
и воспроизводимый изолированный опыт приведены после них.

- `orchestrator/models.py:1404`: добавлена чистая `acceptance_forecast`; использует штатный разбор текущего состава, возвращает ручной, пробный, условный или неопределённый прогноз. Порог и история не скопированы.
- `orchestrator/catalog.py:1023`: после создания выводятся прежние имя/состав и новый прогноз. Снимок читается через `store.get_task`, политика — через `gates.policy("acceptance")`, причина — через `models.set_trial_reason`. Штатные ошибки моделей, SQLite, OSError и локальный SystemExit чтения превращаются в сообщение, не охватывая создание.
- `python3 -m pytest tests/test_models.py -p no:cacheprovider -p timeout -o timeout=120`: **45 passed**, 2.97 s. Покрыты все семь новых методов автора тестов, включая два сценария команды; тесты не менялись и не дублировались. Собственных новых тестов нет, отдельная мутационная проверка разработчика не требуется.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA03C4465HXDTPPNEYE2FZ8Y`: **6 passed**, exit 0. AC-6: сохранённый состав A при каталоге B, различимые политика и штатная причина, повторяемость чистой функции, отсутствие изменений БД/git/конфигурации и действий ради сообщения. AC-9: путь без набора не читает пробную историю; отказ допуска оставляет прежнее состояние; реальные ошибки вставки SQLite/SystemExit сохраняют исход и не становятся успехом.
- `python3 -m pytest tests/test_catalog_new_race.py tests/test_catalog_pin_divergence.py tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py -p no:cacheprovider -p timeout -o timeout=120`: **15 passed**, 10.00 s. Проверены соседние сценарии создания и действующий пробный барьер.
- `python3 scripts/codebase_map.py`: карта регенерирована. Полный набор tests/ не запускался; слияние и коммиты роли не выполнялись.
- `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA03C4465HXDTPPNEYE2FZ8Y/PLAN.md`: **GUARD: ок (1 файлов)**. `git diff --check`: без замечаний.

## Изолированный опыт возврата merge_gate

Разовый опыт требования 4 / AC-8: код выполняется из корня worktree,
использует общую `RealGitSandbox`, временные БД/git/документы и дублёры
внешних эффектов. Два завершения того же состава заведены до `new`;
ошибка вводится только при диагностике уже созданной строки. Опыт не
добавляет постоянного сценария и не обращается к рабочим задачам/сети.
Код сохранён здесь для воспроизведения, отдельного внешнего скрипта нет.

```python
# BEGIN empty-diagnostic-experiment
import io
import json
import sqlite3
from contextlib import ExitStack, redirect_stdout
from unittest import mock
from orchestrator import catalog, config, doctor, gates, models, store, workspace
from orchestrator.doctor import project_checks
from tests.sandbox import RealGitSandbox

for label, error in [("empty", sqlite3.OperationalError()),
                     ("whitespace", sqlite3.OperationalError(" \t\n ")),
                     ("normal", None)]:
    stand = RealGitSandbox()
    stand.setUp()
    try:
        stand.use_role_map()
        stand.use_catalog_fixture()
        members = {"developer": "model-alfa", "reviewer": "model-beta"}
        conn = store.db()
        for prior_id in ("history-first", "history-second"):
            store.insert_task(conn, prior_id, "История", "done", "history/" + prior_id,
                              config.DEFAULT_TARGET, config.DEFAULT_BUDGET_USD,
                              model_set="amber", model_set_members=json.dumps(members))
        before = {row["id"] for row in store.all_tasks(conn)}
        original_trial = models.set_trial_reason
        diagnosed = []

        def diagnose(connection, task):
            assert task["id"] not in before
            assert store.get_task(connection, task["id"])["state"] == "spec_writing"
            diagnosed.append(task["id"])
            if error is not None:
                raise error
            return original_trial(connection, task)

        out = io.StringIO()
        with ExitStack() as stack:
            for obj, name, value in [
                (models, "admitted_set_members", members),
                (gates, "policy", "auto"),
                (project_checks, "commit_author_checks", []),
                (workspace, "ensure", (stand.root, None)),
                (doctor, "fetch_origin_main_sha", (None, "нет origin")),
            ]:
                stack.enter_context(mock.patch.object(obj, name, return_value=value))
            stack.enter_context(mock.patch.object(models, "set_trial_reason", side_effect=diagnose))
            stack.enter_context(redirect_stdout(out))
            task_id = catalog.cmd_new("Пустая ошибка диагностики", model_set="amber")
        assert {row["id"] for row in store.all_tasks(conn)} - before == {task_id}
        assert diagnosed == [task_id]
        row = dict(store.get_task(conn, task_id))
        assert row["state"] == "spec_writing"
        assert row["model_set"] == "amber"
        assert json.loads(row["model_set_members"]) == members
        text = out.getvalue()
        assert text.count("создана (target") == 1
        assert f"[{task_id}]" in text
        assert "amber" in text and models.members_text(members) in text
        if error is not None:
            assert "недоступен — OperationalError." in text
            assert "решение зависит от остальных условий" not in text
            assert models.acceptance_forecast(row, "auto", None, "OperationalError") in text
        else:
            reason = original_trial(conn, row)
            assert "3 из 3" in reason
            assert reason in text and "недоступен" not in text
            assert models.acceptance_forecast(row, "auto", reason, None) in text
        ref = f"refs/artifacts/{task_id}"
        paths = stand.git("ls-tree", "-r", "--name-only", ref).splitlines()
        specs = [path for path in paths if path.endswith("/SPEC.md")]
        assert len(specs) == 1
        assert task_id in stand.git("show", f"{ref}:{specs[0]}")
        print(f"{label}: OK; one new ID, spec_writing, SPEC retained")
        print(next(line.strip() for line in text.splitlines() if "Прогноз приёмки" in line))
    finally:
        stand.doCleanups()
# END empty-diagnostic-experiment
```



## Результаты исправления возврата

- `orchestrator/catalog.py:1040`: `str(exc).strip() or type(exc).__name__`
  сохраняет непустую причину для всех уже перехватываемых типов ошибок.
  Перечень исключений и границы `try` не расширены; создание вне него.
- `orchestrator/models.py:1418`: проверка `is not None` различает ошибку
  без текста и отсутствие ошибки. Пустая/пробельная строка получает причину
  «ошибка диагностики без сообщения». Ручная политика сохраняет приоритет.
- `tests/test_models.py:1217`: добавлена одна малая функция
  `test_forecast_blank_diagnostic_error_is_not_success` без фикстур,
  файлов, процессов и БД. Проверяет пустой/пробельный текст и парный `None`.
  Закреплённые функции, существующие утверждения и код вне тестов не менялись.
- До исправления: `python3 -m pytest tests/test_models.py -k
  blank_diagnostic_error -p no:cacheprovider -p timeout -o timeout=120` —
  **1 failed, 45 deselected**, 0.15 s: обычный прогноз вместо недоступности.
- После исправления: `python3 -m pytest tests/test_models.py -p
  no:cacheprovider -p timeout -o timeout=120` — **46 passed**, 2.27 s.
  Прежние AC-1–5, AC-7/8 сохранены и проходят.
- Мутация сторожа: временная замена `if diagnostic_error is not None:`
  на `if diagnostic_error:`. Тот же адресный прогон — **1 failed,
  45 deselected**, 0.14 s. Мутация снята; повтор после восстановления —
  **1 passed, 45 deselected**, 0.13 s.
- Изолированный опыт выше выполнен на исправленном коде: **3/3 OK**.
  `OperationalError()` и `OperationalError(" \t\n ")` дают сообщение
  «Прогноз приёмки на момент создания задачи: недоступен — OperationalError».
  В обоих случаях создан ровно один новый ID; возвращён тот же ID,
  сообщение о создании одно, имя/состав сохранены, строка `spec_writing`,
  SPEC существует в единственной новой ссылке документов. Контроль без
  ошибки при двух завершениях даёт штатную «3 из 3 — приёмка ручная» и
  те же гарантии единственной задачи. Все утверждения опыта прошли.
- Штатный `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py
  plank-run 01MA03C4465HXDTPPNEYE2FZ8Y` — **6 passed**, exit 0.
  AC-6 и AC-9 по-прежнему подтверждают штатные источники, отсутствие
  побочных эффектов прогноза и сохранение реальных ошибок создания.
- `python3 scripts/codebase_map.py` выполнена; карта обновлена.
  `git diff --check` — без замечаний. `scripts/guard.py` на итоговом
  PLAN.md — **GUARD: ок (1 файлов)**.
- Полный набор не запускался. Изменения оставлены в worktree; коммиты,
  слияние и изменения гейтов не выполнялись. PLAN: `ready`.

## История эскалации (закрыта ANSWER-1)

### Вопросы

1. Как легализовать малую регрессионную проверку
   `tests/test_models.py::test_forecast_blank_diagnostic_error_is_not_success`?
   Рекомендуемый вариант: Оператор через `amend-tests` включает существующую
   функцию в закреплённый перечень задачи, сохраняя её код и утверждения.
   Альтернатива: дать явный мандат на перенос этой функции без изменения
   имени и утверждений в `tests/test_models_forecast_diagnostics.py` с
   удалением прежнего определения из общего файла. Дефолт при отсутствии
   ответа — оставить код и тест без изменений, задача остаётся `escalate`.

### Контекст

Текущий шаг после отказа `advance`: БД через `artel.py show` подтвердила
задачу `01MA03C4465HXDTPPNEYE2FZ8Y`, состояние `in_dev`, ожидаемую ветку.
Рабочее дерево при входе чистое. Исправление причины возврата merge_gate
уже сохранено: `orchestrator/catalog.py:1040` сохраняет текст ошибки или
имя класса; `orchestrator/models.py:1418` отличает `None` от пустой ошибки.
Новая малая проверка находится в `tests/test_models.py:1217`.

`orchestrator/advance_gates/module_code.py::_file_findings` явно отклоняет
добавленную функцию общего файла вне перечня задачи; это штатный отказ,
не ложное срабатывание. Его устранение требует изменения перечня либо
переноса теста. Перечень закрыт для разработчика, а удаление/перенос
существующего метода по скилу `coding-standards` требует предварительной
эскалации. Закреплённые функции, гейты и код в этом шаге не изменялись.
Предыдущие результаты выше сохранены как история; текущий статус —
`escalate`, прежняя отметка `ready` не является итогом этого шага.

### Блокирует

Переход из `in_dev`: повторная сдача `ready` с тем же перечнем снова
получит отказ гейта. Функциональное исправление выполнено; заблокировано
согласование размещения регрессионного теста.

### Проверка текущего шага после отказа advance

- `python3 -m pytest tests/test_models.py -p no:cacheprovider -p timeout -o timeout=120`: **46 passed**, 2.19 s, exit 0. Сохранённое исправление и прежние AC файла проходят.
- Полный набор и повтор планки не запускались: код и тесты в этом шаге не менялись. Изолированный опыт пустой/пробельной ошибки и нормального случая сохранён выше с результатами предыдущего шага.
- `python3 scripts/guard.py <каталог документов>/PLAN.md`: **GUARD: ок (1 файлов)**. `git diff --check` — без замечаний, рабочее дерево кода чистое.


## Продолжение после ANSWER-1

Оператор 17.12.2026 выполнил `amend-tests --from-branch`: закреплённый
перечень `380d14c5` включает существующую малую функцию
`test_forecast_blank_diagnostic_error_is_not_success`; семь прежних
хешей сохранены (ANSWER-1). Причина эскалации снята регистрацией теста,
перенос и новые изменения кода не требуются. Раздел эскалации выше —
история предыдущего шага, не открытый вопрос.

БД через `artel.py show` подтверждает `in_dev` и ожидаемую ветку;
рабочее дерево чистое. Адресное чтение подтверждает сохранение
`str(exc).strip() or type(exc).__name__` в `catalog.py:1040` и проверки
`diagnostic_error is not None` в `models.py:1418`. Код и все тесты
сохраняются согласно ANSWER-1.

Проверка текущего шага: итоговый `tests/test_models.py`, штатная планка,
повтор сохранённого изолированного опыта AC-8 и guard PLAN. Результаты
будут записаны ниже; полный набор не запускается.


### Итог проверки после новой фиксации

- `python3 -m pytest tests/test_models.py -p no:cacheprovider -p timeout
  -o timeout=120`: **46 passed**, 2.39 s, exit 0. AC-4 подтверждён в том
  числе теперь закреплённой функцией
  `test_forecast_blank_diagnostic_error_is_not_success`: пустой и
  пробельный `diagnostic_error` дают недоступность с непустой причиной,
  парный `None` сохраняет условный прогноз. Все прежние проверки модуля,
  включая AC-8, проходят без изменения утверждений.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py
  plank-run 01MA03C4465HXDTPPNEYE2FZ8Y`: **6 passed**, exit 0
  (вывод pytest: 1.28 s; сводка пульта: 0.71 s). Штатные источники AC-6
  и границы создания AC-9 сохранены.
- Повторён дословно сохранённый выше опыт `empty-diagnostic-experiment`:
  **3/3 OK**, exit 0. AC-8: `OperationalError()` и пробельное сообщение
  дают «недоступен — OperationalError»; возвращается единственный новый
  ID, сообщение создания одно, имя и состав сохранены, строка остаётся
  `spec_writing`, SPEC присутствует в единственной новой ссылке документов.
  Контроль без ошибки при двух завершениях сохраняет причину «3 из 3».
- Код, тесты, закреплённый перечень и гейты в этом шаге не менялись;
  новая фиксация выполнена Оператором до шага по ANSWER-1. Карта не
  регенерировалась: Python-файлы не менялись и main не подтягивался.
  Полный набор не запускался; коммитов и слияния роль не выполняла.

Итоговый статус PLAN — `ready`. Открытых вопросов эскалации нет;
основание прежнего отказа закрыто `amend-tests`, доказательства AC-4/AC-8
обновлены на сохранённом коде и тестах.

Проверка итогового PLAN через `python3 scripts/guard.py <каталог документов>/PLAN.md`: **GUARD: ок (1 файлов)**, exit 0. `git diff --check` — без замечаний; рабочее дерево кода чистое.


## История эскалации формы (закрыта ANSWER-2)

### Вопросы

1. Разрешить устранение смешения стилей закреплённого теста через
   `amend-tests`? Рекомендуемый вариант: Оператор переносит
   `tests/test_models.py::test_forecast_blank_diagnostic_error_is_not_success`
   в `tests/test_models_forecast_diagnostics.py` с тем же именем, телом и
   утверждениями; добавляет нужный импорт `models`, удаляет прежнее
   определение и обновляет закреплённые перечни. Семь прежних функций
   остаются побайтно неизменными. Альтернатива: Оператор переводит эту
   функцию в метод подходящего unittest-класса и заново фиксирует её,
   сохранив все проверки. Дефолт без ответа: код, тесты и гейты сохраняются,
   задача остаётся `escalate`. Самостоятельный перенос разработчиком
   противоречит ANSWER-1 и фиксации теста.

### Контекст

Это новая эскалация после последнего отказа формы, а не повтор закрытого
вопроса о включении функции в перечень. Все предыдущие отметки `ready`
выше — история; итог текущего шага — `escalate`.

- `artel.py show 01MA03C4465HXDTPPNEYE2FZ8Y` подтвердил `in_dev`,
  ожидаемую ветку и существующую задачу перед записью документов.
- `tests/test_models.py:1217` содержит отдельную тест-функцию рядом
  с классами unittest. `acceptance_tests/long_lived_functions.sha256.txt:8`
  закрепляет её хеш `5b876a55920c95d82bca894d98222369526ce7821e9f3e80b786fb736cb9d246`.
- Прямой вызов `guard.pytest_style_errors_from_files` для этого файла
  воспроизвёл единственную находку: «смешение стилей: тест-функции модуля
  и класс с тестовыми методами в одном файле — выбери один стиль (ADR-0027)».
  Правило находится в `scripts/guard.py:4757`; гейт
  `orchestrator/advance_gates/test_form.py::form_gate` сравнивает ветку
  с её базой. Фиксация теста не устраняет смешение относительно базы.
- Исправления диагностики сохранены в `orchestrator/catalog.py:1040`
  и `orchestrator/models.py:1418`. Рабочее дерево кода чистое;
  закреплённые файлы, перечни и гейты не изменялись.

### Блокирует

Выход из `in_dev`: новый `ready` без изменения формы повторит штатный
отказ. Для исправления требуется изменение закреплённого теста через
`amend-tests` Оператором. Скил `escalation-rules` требует остановиться
при нехватке прав; мандат ANSWER-1 прямо требует сохранить проверки
без изменения и не разрешает перенос.

### Проверки текущего шага

Результаты адресного прогона и guard приведены ниже. Полный набор,
планка и изолированный опыт повторно не запускались: функциональных
изменений нет, блокер находится в форме закреплённого файла.

- `python3 -m pytest tests/test_models.py -p no:cacheprovider -p timeout -o timeout=120`: **46 passed**, 2.44 s, exit 0. Функциональное исправление проходит, отказ формы сохраняется.
- `python3 scripts/guard.py <каталог документов>/PLAN.md`: **GUARD: ок (1 файлов)**. `git diff --check` — без замечаний; `git status --short` — пусто. Карта не регенерировалась: Python-файлы не изменены.


## Продолжение после ANSWER-2

Текущий шаг проверяет перенос, уже выполненный Оператором в коммите
`40b326bb3`: тест `test_forecast_blank_diagnostic_error_is_not_success`
размещён в существующем классе `RolesModelFieldTest`
(`tests/test_models.py:1216`). Восьмая строка закреплённого перечня
называет новый адрес метода и хеш
`969b552e5ced6c3b60e8d781ad2444c83f96a0d8e2ea68290c675886d592b453`.
Прежний запрет размещения снят ANSWER-2; предыдущие эскалации и результаты
выше сохранены как история. Открытого вопроса о переносе больше нет.

Перед записью документов `artel.py show` подтвердил `in_dev`, ID и
ожидаемую ветку; рабочее дерево чистое. Исправления в
`catalog.py:1040` и `models.py:1418` сохранены. План текущего шага:
проверить форму относительно базы ветки, исполнить `tests/test_models.py`
и штатную планку, проверить актуальность карты и guard итогового PLAN.
Реализация и тесты сохраняются без новых изменений согласно ANSWER-2.

### Итог проверки ANSWER-2

- `test_form.form_findings` для `tests/test_models.py` относительно
  штатной базы `gitcmd.diff_base`
  (`39d82ab7b344a76d5993a7aa970461f36458d195`) вернул `[]`.
  Прямая `guard.pytest_style_errors_from_files` без послаблений базы
  также вернула `[]`. Последний отказ смешения стилей снят переносом
  Оператора; гейты не менялись. Проверка выполнена чтением текстов
  через `gitcmd.show` и вызовом чистых проверок формы, без перехода FSM.
- `python3 -m pytest tests/test_models.py -p no:cacheprovider -p timeout
  -o timeout=120`: **46 passed**, 2.43 s, exit 0. В том числе проходит
  перенесённый метод `RolesModelFieldTest.test_forecast_blank_diagnostic_error_is_not_success`
  и все прежние AC-1–5/7/8. Тела и утверждения тестов роль не меняла.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py
  plank-run 01MA03C4465HXDTPPNEYE2FZ8Y`: **6 passed**, exit 0
  (pytest: 1.37 s; сводка пульта: 0.77 s). AC-6 и AC-9 подтверждены
  на текущем коде штатным раннером.
- `python3 scripts/codebase_map.py`: карта обновлена после переноса
  Оператора; из списка публичных функций модуля tests/test_models.py
  исчезло прежнее модульное определение, обновлён built_at_sha.
  Это единственное изменение рабочего дерева текущего шага.
- `git diff --check`: без замечаний. Полный набор не запускался;
  реализация, тесты, перечни и гейты сохранены, merge не выполнялся.

Итог текущего шага — `ready`. Обе прежние эскалации закрыты ANSWER-1
и ANSWER-2. Новых вопросов нет; результаты прошлых шагов выше являются
историей, а не текущим статусом.

Итоговый `python3 scripts/guard.py <каталог документов>/PLAN.md`: **GUARD: ок (1 файлов)**, exit 0. В рабочем дереве изменена только docs/codebase-map.md.
