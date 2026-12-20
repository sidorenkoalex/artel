---
task: 01MA8XXY313DNJX67YXBKQMDMQ
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: measure — восстановление замеров в штатной очереди

## Подход

Текущий шаг по ANSWER-7: воспроизвести R1-F1, проверить появившиеся параметры и суммы до принятия карты, повторить пробы несовместимости/совместимости и штатные проверки. Закреплённые тесты не меняются.

Командная часть перенесена с донора 9b4296d87c644e8f2d33e0a1b36aab8ebb218c6a без самостоятельного восстановления saved_attempts/restore_finished/project_history и прежнего execute_batch. Восстановление принадлежит _QueueHistory внутри run_queue. Оба режима очереди используют один цикл окон, потоков и сохранения; _queue_children задаёт общий алгоритм потомков для чтения истории и живого исполнения.

ANSWER-6 выполнен: parameters.json и целочисленное per_function сохраняются при чтении и записи, параметры публикуются после первого окна и повторно проверяются после ожидания. Временный адаптер test_author не включён в производственный код.

## Шаги

1. Сверить базу, зоны, закрепление и совместимые форматы. Выполнено; прежний вопрос схемы параметров закрыт ANSWER-6.
2. Расширить run_queue параметром resume, добавить проверку истории и происхождения, актуальный отбор, продолжения прочих и проверяемые основания. Выполнено; прежний вызов сохраняет проверки и форму результата.
3. Подключить команду: ранние отказы, карта, контроль, план, мутации, зависимые прогоны, отчёты. Выполнено. Команда делит задания split_job и передаёт основания между пакетами и перед публикацией. Прямой run_job остаётся только у карты с ids=None.
4. Проверить затронутые модули и закреплённую планку, сверить защищённые узлы, обновить карту и PLAN. Выполнено; результаты ниже. Живой AC-8 передан на приёмку Оператора, независимый AC-9 — ревьюверу согласно SPEC.

## Покрытие требований

| Требование SPEC | Шаг |
|---|---|
| 1: CLI, порядок отказов, коды | 3, 4 |
| 2: окна, копии, очередь, split_job | 2, 3, 4 |
| 3: карта и общий повтор сбора | 3, 4 |
| 4: шесть контролей и агрегирование | 3, 4 |
| 5: выборка и патчи | 3, 4 |
| 6: зависимые прогоны и исходы | 2, 3, 4 |
| 7, 7.1–7.4: восстановление и целостность | 1, 2, 3, 4 |
| 8: файлы отчёта и вывод | 3, 4 |
| 9: границы и уборка | 2, 3, 4 |
| AC-10: договор resume, матрицы M/Q/C | 2, 3, 4 |

## Влияние на систему

Изменение касается команды Оператора и расширенного вызова очереди. Прежний вызов без resume, Job, split_job, job_status, _saved, _save, run_job, отпечаток, лимиты, замки и гейты сохраняются. Сверка AST с базой SPEC 4e0f3b6c2a8e04369a7adcab640df477e942623a показала единственный изменённый прежний узел: run_queue. _QueueHistory не запускает процессы; командный слой не восстанавливает retry/rest или STOPPED.

Роль не получает права запускать measure: обработчик проверяет runner.in_role_environment первым действием, диспетчер не включает команду в белый список. Это соответствует требованию 1 SPEC и проверено AC-1/2. Инструкции роли менять не требуется. Откат — отмена изменения двух производственных файлов и регенерация карты; сохранённые каталоги замеров не удаляются.

Входной HEAD первого шага реализации: d6b587e188fda7a7a086010cef0aa9df563124e6. Дерево на входе чистое. Состояние проверено командой пульта show: in_dev. На первом шаге REVIEW.md не был доставлен; текущий шаг получил REVIEW R1-F1 и ANSWER-7. Решение zone-release от 20.12.2026 07:50:26Z разрешает один цикл варианта Б; прежняя задача остаётся на паузе.

Закрепление по доставленному журналу: ac24fca99446a24fcce6453bed0ee223dcc8fa8f, код a6bc82516b37cfdf86cf07161f88748790e306ca. long_lived.sha256.txt пуст; long_lived_functions.sha256.txt закрепляет пять функций tests/test_measure.py: test_ac1_measure_command_role_and_dispatch, test_ac2_measure_command_argument_boundaries, test_ac3_measure_command_output_formats, test_ac4_measure_command_mutation_outcomes, test_ac10_measure_queue_resume_selection. Дополнительные тесты и общий код тестового модуля не менялись; diff tests/ пуст. Новые постоянные проверки SPEC поручает только test_author; дубликаты уже покрытых свойств не добавлялись.

Производственные файлы после исправления R1-F1 (правка оставлена для штатного checkpoint пульта):
- `orchestrator/measure.py`: SHA-256 `e49ad49136fd95d9671616dc47055061e7ab0e51552c5fd557ba90e5aceac99c`.
- `orchestrator/artel.py`: SHA-256 `ac174ce5fb5960bc5229de0fdfd1c56a91f2245a65c32d30fce883aeff66d9c5`.

## Риски

История возобновления включает старые форматы и параллельные завершения. Основание сверяет байты результатов и сохранённый префикс описи происхождения; согласованные добавления частей разрешены. Фильтрация отчёта не заменяет проверку фактического назначения работы, поэтому матрица проверялась целиком.

Живой AC-8 на окончательной версии этот шаг не исполнял: по SPEC это опыт сессии Оператора на приёмке. Независимый AC-9, полный набор tests/ и CI остаются проверками следующих этапов. Мерж, публикация и массовые замеры не выполнялись.

## Проверки

Ниже — исторические результаты первого шага; результаты текущего ограниченного исправления приведены отдельно.

- `python3 -m pytest tests/test_measure.py tests/test_measure_executor.py tests/test_measure_plug.py tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py -p no:cacheprovider -p timeout -o timeout=120 -q`: 32 passed, 11 subtests passed, 1.40 с.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8XXY313DNJX67YXBKQMDMQ test_measure_resume.py`: 314 passed, 46.34 с, код 0.
- Та же команда с `test_measure_command.py`: 17 passed, 49.19 с, код 0; включает реальный учебный замер и повтор трёх заданий.
- После этих прогонов восстановлено точное прежнее условие QueueStalled при пустом окне для resume=None; расширенный режим не изменён. Финальный прогон четырёх модулей выше выполнен после этой правки.
- Ошибки промежуточных прогонов исправлены: пропущенные импорты, Copies.index, закрытие итератора карты, единое представление списков в описи. Закреплённые проверки не правились.
- `python3 scripts/guard.py <каталог документов>/PLAN.md`: GUARD ок (1 файлов).
- `python3 scripts/codebase_map.py`: карта регенерирована. `git diff --check`: без замечаний.

## Предложения системе

В бриф разработчика стоит включать последнее решение zone-release: обязательная сверка зон прежде потребовала чтения журнала, хотя разрешение уже было дано перед запуском роли.

В PATH роли отсутствует ps (код 127 при диагностике длительного plank-run). Нужен штатный просмотр активной проверки или явное описание доступных средств диагностики.

## Свидетельство R1-F1 по ANSWER-7

Разовая проба через cmd_measure: временный каталог, подменены только чтение клона, окна и запрет run_job. Вариант parameter воспроизводит REVIEW дословно по входам (per_function=9, без сохранённой суммы). Дополнительные варианты проверяют неверные map_sha256 и plan_sha256, совместимую карту с корректной суммой и карту без параметров. Исходная версия загружена из HEAD в отдельный модуль памяти; исходники рабочего дерева не откатывались. Не добавлены и не изменены тесты планки/tests/.

```text
HEAD 3f16afb6
{"case": "parameter", "code": 0, "calls": 0, "unchanged": false, "map_unchanged": true, "error": ""}
{"case": "map_digest", "code": 0, "calls": 0, "unchanged": false, "map_unchanged": true, "error": ""}
{"case": "plan_digest", "code": 0, "calls": 0, "unchanged": false, "map_unchanged": true, "error": ""}
{"case": "compatible", "code": 0, "calls": 0, "unchanged": false, "map_unchanged": true, "error": ""}
{"case": "map_only", "code": 0, "calls": 0, "unchanged": false, "map_unchanged": true, "error": ""}

Исправленное дерево
{"case": "parameter", "code": 2, "calls": 0, "unchanged": true, "map_unchanged": true, "error": "расхождение параметра --per-function"}
{"case": "map_digest", "code": 2, "calls": 0, "unchanged": true, "map_unchanged": true, "error": "расхождение суммы map.json"}
{"case": "plan_digest", "code": 2, "calls": 0, "unchanged": true, "map_unchanged": true, "error": "расхождение суммы plan.json"}
{"case": "compatible", "code": 0, "calls": 0, "unchanged": false, "map_unchanged": true, "error": ""}
{"case": "map_only", "code": 0, "calls": 0, "unchanged": false, "map_unchanged": true, "error": ""}
```

Сохранённый код разовой пробы:

```python
import json, tempfile, hashlib, io, contextlib
from pathlib import Path
from unittest.mock import patch
from orchestrator import measure
for case in ("parameter", "map_digest", "plan_digest", "compatible", "map_only"):
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "out"
        before = {}
        class Window:
            def close(self): pass
        def snapshot():
            return {str(p.relative_to(out)): p.read_bytes() for p in out.rglob("*") if p.is_file()}
        def windows(*args):
            out.mkdir()
            mapping = dict(revision="revision", seed="s1", tests={}, outside_tests={}, outside_files={}, general_order_files=[])
            data = json.dumps(mapping).encode() + b"  \n"
            (out / "map.json").write_bytes(data)
            params = dict(revision="revision", test_file=None, seeds=["s1", "s2", "s3"], sample_seed=20261204, per_function=9 if case == "parameter" else 4, declared={}, no_declared=False, map_only=True)
            params["map_sha256"] = "wrong" if case == "map_digest" else hashlib.sha256(data).hexdigest()
            if case == "parameter":
                params.pop("map_sha256")
            if case == "plan_digest":
                (out / "plan.json").write_text("{}")
                params["plan_sha256"] = "wrong"
            if case != "map_only":
                (out / "parameters.json").write_text(json.dumps(params))
            before.update(snapshot())
            yield Window()
        def read(clone, *args, **kw):
            return "tests/test_x.py\n" if args[0] == "ls-tree" else "revision\n"
        err = io.StringIO()
        with patch.object(measure.runner, "in_role_environment", return_value=False), patch.object(measure.workspace, "repo", return_value=Path(d)), patch.object(measure, "_measure_read", side_effect=read), patch.object(measure, "lock_windows", windows), patch.object(measure, "run_job", side_effect=AssertionError("unexpected work")) as run, contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = measure.cmd_measure(["--map-only", "--rev", "revision", "--per-function", "4", "--out", str(out)])
        after = snapshot()
        print(json.dumps(dict(case=case, code=code, calls=run.call_count, unchanged=before==after, map_unchanged=before["map.json"]==after["map.json"], error=err.getvalue().strip()), ensure_ascii=False))
```

## Ограниченное исправление по ANSWER-7

Входной HEAD: 3f16afb6cdb3c19ecdf1ed0f6a8518c1b530a697. БД подтверждена командой show: in_dev. Изменены только принятие появившейся карты и чтение связанного сохранённого плана в orchestrator/measure.py; очередь, узлы исполнителя, гейты и тесты не менялись. При принятии проверяются прежний каталог и файлы, параметры вызова и обе сохранённые суммы; отсутствие прежних параметров не маскируется новой картой. Совместимый сохранённый план читается, а не пересчитывается. Прежнее ошибочное правило принятия по одной ревизии карты заменено проверкой полного совместимого входа по C07; маршрут роли и запрет запуска measure ролью прежние (SPEC §1, conventions-core). Откат этого исправления — отмена diff measure.py текущего шага; данные замеров не удаляются. R1-F1 размечен fixed; решение accepted принадлежит ревьюверу.

Разовая проба разрешена ANSWER-7, закрепление тестов не затронуто. Новых постоянных тестов и изменения их общего кода нет.

## Проверки окончательного дерева R1-F1

Все прогоны последовательные, код после них не менялся:
- Разовая проба из раздела выше повторена на окончательном дереве: per_function=9/4, неверные суммы карты и плана — код 2, ноль run_job, побайтовая сохранность всех файлов; совместимые случаи — 0, ноль run_job, байты карты сохранены. Изменение parameters.json при успешном вызове — штатная публикация параметров, не изменение карты.
- `python3 -m pytest tests/test_measure.py tests/test_measure_executor.py tests/test_measure_plug.py tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py -p no:cacheprovider -p timeout -o timeout=120 -q`: 32 passed, 11 subtests passed, 1.37 с, код 0.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8XXY313DNJX67YXBKQMDMQ test_measure_command.py`: 17 passed, 49.23 с, код 0.
- Та же команда с `test_measure_resume.py`: 314 passed, 45.91 с, код 0. Повтор выполнен после дополнительной проверки исчезновения прежнего parameters.json.
- `python3 scripts/codebase_map.py`: успешно; карта регенерирована.
- `python3 scripts/guard.py <каталог документов>/PLAN.md <каталог документов>/REVIEW.md`: GUARD ок (2 файлов).
- `git diff --check`: без замечаний. Diff tests/ пуст; очередь и защищённые узлы исполнителя текущим шагом не изменены.

PLAN ready. Полный набор и CI не запускались; живой AC-8 остаётся на приёмке Оператора, повторное независимое ревью — следующий шаг по ANSWER-7.
