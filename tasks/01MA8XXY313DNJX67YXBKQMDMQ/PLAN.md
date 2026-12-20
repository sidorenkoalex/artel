---
task: 01MA8XXY313DNJX67YXBKQMDMQ
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: measure — восстановление замеров в штатной очереди

## Подход

Предыдущий шаг по ANSWER-8: закрыть пять групп: проверка оснований при публикации, единый снимок внешней карты и повторная сверка declared, согласованные дополнения описи после ожидания, целостность DONE/records, структурная валидация JSON. Затем последовательно проверить модули и планку. Закреплённые тесты не меняются; новые постоянные проверки SPEC поручает test_author.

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

Повторно подтверждено отсутствие cat в PATH роли (command not found); временная проба записана через apply_patch.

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


## Доработка по ANSWER-8

Входной HEAD 927161e063b94660c8e235b3c8d481a5bb44d206, дерево чистое; состояние in_dev подтверждено штатным show. Это одна разрешённая доработка пяти групп. Исторические результаты выше относятся к предыдущим шагам.

Изменён только orchestrator/measure.py и регенерирована docs/codebase-map.md. SHA-256 measure.py: 9a517f395e2064ed5c6f0ea27fe2a4c79170ea96363d10eeefbf1cd5985f3a2b. AST всех прежних функций/классов относительно базы SPEC совпадает, кроме разрешённого run_queue. tests/ и планка не менялись, новых тестовых функций нет. REVIEW approved предыдущего шага не изменён.

1. C04/C07: запись обновляет в доверенном снимке только свой путь; изменение другого файла вызывает отказ. Перед паспортом и после отчёта выполняется публичная проверка basis через run_queue без работы. Ни восстановление, ни проверка истории не дублируются в командном слое.
2. Карта разбирается и хешируется из одних байтов, затем сверяется перед использованием. Declared повторно проверяется по составу и суммам при check_out, включая ожидание окна; git apply получает именно сохранённые байты патча через временный файл. procs/wait-lock не добавлены в параметры неизменности.
3. C03: scan после ожидания читает согласованное дополнение описи, сохраняя зарегистрированные задания соседа. Внешняя карта учитывается при принятии появившегося out; появившийся план читается после контроля вместо пересчёта.
4. DONE: перед _saved строго проверяются JSONL, принадлежность id и завершённость всех тестов. Отсутствующий статус по-прежнему допускает новый запуск; CUT/JOB_NO_RECORDS не приравниваются к DONE. _saved, _save, job_status и остальные защищённые узлы не менялись.
5. JSON: опись должна быть списком корректных заданий с ids; командные JSON должны быть объектами. Ошибки разбора называют файл, ошибки DONE — ключ. Широкого перехвата ошибок обработчиком не добавлено.

Влияние: прежний маршрут Оператора и запрет роли сохранены (SPEC §1, conventions-core). Новое правило усиливает проверки §7.4 в разрешённом командном слое/очереди. Лимиты, гейты, инструкции и замки неизменны; малые AC-1/2 проверяют маршрут роли. Откат — отмена diff этого шага и регенерация карты, без удаления данных замеров.

### Проверки пяти групп

- Сквозная управляемая проба cmd_measure ниже: status/records/map/plan/parameters/external-map дают 2, passport.json отсутствует, чужие изменения сохранены; success даёт 0. Подмена records здесь меняет завершённый контроль passed→failed. Отдельные состояния создаются для каждой пробы, процессы/git не запускаются.
- C03 через настоящую run_queue: исходный part(a), запрос part(ab); в выдаче окна сосед завершает part(ab). Итог a,b passed. Второй вариант — сосед записывает independent(z) группы other. Итог a,b passed, independent сохранён. В обоих вариантах публичная проверка с обоими basis успешна. Управляемый run_job возвращает три стадии passed, окно имеет clock=0; чужое выполнение происходит до yield окна. Ключи сохранённых исходных заданий part и independent; расширение назначается штатной очередью.
- DONE: по отдельным каталогам после настоящего сохранения part(a) удалён records, записано `{`, записан скаляр `1`, заменён id a→z, удалена стадия teardown. Все пять запросов дают ValueError «противоречивые records DONE part», побайтовый снимок файлов после внесённого повреждения сохраняется.
- Опись со значением 5 даёт «queue-history.json: ожидается список заданий», запись без ids — «опись: неверное задание или отсутствует ids». parameters.json со списком даёт «parameters.json: ожидается объект JSON».
- Замена/удаление mutation-001.diff после снимка declared даёт «изменён --declared: состав или сумма патчей». Прямая проба check_out, без применения патчей.
- Начальный прогон resume: 313 passed, один отказ из-за сообщения JSON без ключа part. Исправлен общий диагностический путь _measure_json. Тест не менялся.
- Модули окончательного дерева: 32 passed, 11 subtests passed, 1.51 с; команда из раздела проверок выше, timeout=120.
- Командная планка до последнего добавления чтения прибывшего плана: 17 passed, 55.70 с. Финальные результаты будут дописаны ниже.

Полный набор, независимые 100 сценариев и живой AC-8 здесь не выполнялись. По ANSWER-8 диагностику до третьего ревью исполняет сессия Оператора; AC-9 с независимыми журналами остаётся reviewer. Этот шаг не запускает цикл и не мержит.

### Воспроизводимая проба публикации и внешней карты

Запуск: PYTHONPATH=. python3 <файл с кодом ниже>. Код сохранён здесь, временный файл /private/tmp/measure-answer8-probe.py не является единственным носителем.

```python
import tempfile, json, io, contextlib
from pathlib import Path
from unittest.mock import patch
from orchestrator import measure as m, suite_hold
class W:
    deadline = suite_hold.limit_bound()
    def clock(self): return 0
    def close(self): pass
def windows(*args):
    while True: yield W()
def read(clone, *args, **kw):
    return "tests/test_x.py\n" if args[0] == "ls-tree" else "revision\n"
def run(copy, revision, job, window):
    rows = [dict(kind="stage", id=t, stage=s, outcome="passed", duration=1)
            for t in job.ids for s in ("setup", "call", "teardown")]
    return dict(status=m.JOB_DONE, tests=dict.fromkeys(job.ids, m.PASSED), records=rows)
for case in ("status", "records", "map", "plan", "parameters", "external-map", "success"):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d); out = root / "out"; external = root / "map.json"
        mapping = dict(revision="revision", seed="s1", tests={"tests/test_x.py::fast":dict(
            outcome="passed", cost=1, functions=[], processes=0, python_processes=0)},
            outside_tests={}, outside_files={}, general_order_files=[])
        external.write_text(json.dumps(mapping))
        fired = []; foreign = {}
        original = Path.write_text
        def write(path, text, **kw):
            result = original(path, text, **kw)
            if path.name == "outcomes.tsv" and not fired and case not in ("external-map", "success"):
                fired.append(True)
                if case in ("status", "records"):
                    target = sorted((out / "jobs").glob("*." + ("status.json" if case == "status" else "records.jsonl")))[0]
                    if case == "status": target.unlink(); foreign[target] = None
                    else:
                        original(target, target.read_text().replace("passed", "failed")); foreign[target] = target.read_bytes()
                else:
                    target = external if case == "map" else out / (case + ".json")
                    value = json.loads(target.read_text()); value["per_function" if case == "parameters" else "foreign"] = 9
                    original(target, json.dumps(value)); foreign[target] = target.read_bytes()
            return result
        def declared(*args):
            if case == "external-map":
                original(external, json.dumps(dict(mapping, tests={})))
            return []
        err = io.StringIO()
        with patch.object(m.runner, "in_role_environment", return_value=False), patch.object(m.workspace, "repo", return_value=root), patch.object(m, "_measure_read", read), patch.object(m, "_measure_declared", declared), patch.object(m, "lock_windows", windows), patch.object(m, "make_copies", return_value=[root / "copy"]), patch.object(m, "run_job", run), patch.object(Path, "write_text", write), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = m.cmd_measure(["tests/test_x.py", "--no-declared", "--rev", "revision", "--map", str(external), "--out", str(out), "--procs", "1"])
        assert code == (0 if case == "success" else 2), (case, code, err.getvalue())
        assert (out / "passport.json").exists() == (case == "success")
        for target, data in foreign.items():
            assert (target.read_bytes() if target.exists() else None) == data
        print(case, code, err.getvalue().strip())
```

## Итоговая проверка ANSWER-8

Окончательное дерево measure.py SHA-256 9a517f395e2064ed5c6f0ea27fe2a4c79170ea96363d10eeefbf1cd5985f3a2b; после проверок код не менялся.

- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8XXY313DNJX67YXBKQMDMQ test_measure_resume.py`: 314 passed, 65.41 с, код 0.
- Та же команда с `test_measure_command.py`: 17 passed, 55.10 с, код 0. Последовательные прогоны; выкладку убрал пульт.
- Модули: 32 passed + 11 subtests, 1.51 с, код 0.
- Дополнительная сквозная проба C03: cmd_measure сначала создаёт полный готовый каталог staged при внешней карте. В первом окне второго вызова staged переименован в запрошенный ранее отсутствовавший out. Второй вызов дал 0, ноль run_job; байты plan.json сохранены. Оба вызова используют управляемые окна и run_job из пробы выше. Попытка моделировать соседа вложенным cmd_measure в одном процессе была корректно отклонена guarded («уже открыт»); проба заменена последовательным созданием состояния и его появлением при ожидании.
- `python3 scripts/codebase_map.py`: успешно. `git diff --check`: успешно; diff tests/ пуст.
- `python3 scripts/guard.py <каталог документов>/PLAN.md`: успешно.

PLAN ready; код оставлен в worktree для checkpoint пульта. Это результат разработчика, не независимое ревью или разрешение запуска следующего цикла. 100 сценариев Оператора, AC-8 и независимые журналы AC-9 остаются обязательными по ANSWER-8.


## Точечная доработка по ANSWER-9

Входной HEAD 9a04c902ef8c1c8f345c92ef17087656e2215eb5; штатный show подтвердил in_dev, дерево чистое. План: учесть исчезновение ровно собственного временного пути при успешном атомарном переименовании во всех публикациях JSON; проверить прерывания и чужой .tmp; последовательно прогнать затронутые модули и планку, обновить карту. Остальные решения ANSWER-8 сохраняются.

Причина C06: snapshot_out включает оставшийся JSON.tmp, а write_json/save_parameters после replace вызывают written без удалённого пути. Требование 7/C06 закрывается передачей именно этого пути; общий written по-прежнему сверяет все остальные файлы и идентичность каталога. Атомарность, основания, маршрут Оператора и запрет роли (§1 SPEC) сохраняются; тесты и лимиты не меняются. Откат — отмена этой точечной правки и регенерация карты. Новые постоянные тесты не добавляются по прямому ограничению SPEC; разовые пробы разрешены ANSWER-9.

### Свидетельство C06 текущего шага

Сквозная управляемая проба cmd_measure: настоящий обработчик, очередь, сохранение и guarded; управляемые окна, чтение ревизии и run_job. Interrupted(15) в Path.replace после записи tmp моделирует точку сигнала, настоящий сигнал и уборку процессов независимо проверяет Оператор. Для каждого из map.pending.json, plan.pending.json, passport.json и повторного parameters.json получено 143 → 0. Серия map → plan → parameters → passport: 143 → 143 → 143 → 143 → 0. Итог result паспорта во всех случаях равен непрерванному эталону. На всю цепочку каждого случая ровно семь run_job: map-0 (ids=None) и шесть file-control по s1/s2/s3, прогоны 1/2, единственный id tests/test_x.py::fast; повторных ключей нет.

Посторонний foreign.tmp существовал перед возобновлением, изменён во время replace passport.json: получен код 2 «--out изменён во время записи; чужие данные сохранены», его новые байты сохранены. Это проверка отказа, паспорт мог быть записан до обнаружения конфликта, успех не выдан.

Воспроизводимый код разовой пробы (запуск PYTHONPATH=. python3 <файл>; не добавлен в закреплённые тесты):

```python
import contextlib, io, json, tempfile
from pathlib import Path
from unittest.mock import patch
from orchestrator import measure as m, suite_hold
class W:
    deadline = suite_hold.limit_bound()
    def clock(self): return 0
    def close(self): pass
def windows(*args):
    while True: yield W()
def read(clone, *args, **kw):
    return 'tests/test_x.py\n' if args[0] == 'ls-tree' else 'revision\n'
def exercise(cuts, foreign=False):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d); out=root/'out'; calls=[]; fired=[]; codes=[]
        def run(copy, revision, job, window):
            calls.append((job.key, job.group, job.ids))
            ids=job.ids or ['tests/test_x.py::fast']
            rows=[dict(kind='stage',id=t,stage=s,outcome='passed',duration=1)
                  for t in ids for s in ('setup','call','teardown')]
            return dict(status=m.JOB_DONE, tests=dict.fromkeys(ids,m.PASSED), records=rows)
        original=Path.replace
        remaining=list(cuts)
        def replace(path, target):
            if remaining and path.name == remaining[0]+'.tmp' and (remaining[0]!='parameters.json' or Path(target).exists()):
                fired.append(remaining.pop(0))
                raise m.Interrupted(15)
            result=original(path,target)
            if foreign and path.name=='passport.json.tmp':
                (out/'foreign.tmp').write_text('changed')
            return result
        with patch.object(m.runner,'in_role_environment',return_value=False), patch.object(m.workspace,'repo',return_value=root), patch.object(m,'_measure_read',read), patch.object(m,'lock_windows',windows), patch.object(m,'make_copies',return_value=[root/'copy']), patch.object(m,'run_job',run), patch.object(Path,'replace',replace):
            for attempt in range(len(cuts)+1):
                if foreign and out.exists(): (out/'foreign.tmp').write_text('original')
                err=io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(err):
                    code=m.cmd_measure(['tests/test_x.py','--no-declared','--rev','revision','--out',str(out),'--procs','1'])
                codes.append(code)
                if code not in (0,143) and not foreign: raise AssertionError((codes,err.getvalue()))
        assert fired==list(cuts), fired
        assert codes==[143]*len(cuts)+[2 if foreign else 0],codes
        assert len(calls)==len({row[0] for row in calls}),calls
        result=json.loads((out/'passport.json').read_text())['result']
        if foreign: assert (out/'foreign.tmp').read_text()=='changed' and 'изменён во время записи' in err.getvalue()
        print(json.dumps(dict(cuts=cuts,foreign=foreign,codes=codes,calls=calls,error=err.getvalue().strip()),ensure_ascii=False))
        return result
baseline=exercise([])
for name in ('map.pending.json','plan.pending.json','passport.json','parameters.json'):
    assert exercise([name])==baseline
assert exercise(['map.pending.json','plan.pending.json','parameters.json','passport.json'])==baseline
exercise(['plan.pending.json'],foreign=True)
```

Контроль красного примера: та же проба с модулем из git show HEAD:orchestrator/measure.py (9a04c902), загруженным в память, для всех четырёх имён воспроизвела 143 → 2 с диагностикой изменения во время записи. Рабочий код при этом не откатывался.

Модули: 32 passed, 11 subtests passed, 1.45 с; команда четырёх модулей выше, timeout=120. Карта регенерирована; diff --check успешен. Diff текущего шага — два вызова written в measure.py и заголовок карты; tests/ неизменны.

SHA-256 окончательного measure.py: 1acae572a5cb339640f323a493ae5895783f62bd6fdaec1b50a92b441d9e14b2.

Планка восстановления: штатный plank-run test_measure_resume.py — 314 passed, итог пульта 65.31 с, код 0. Проверка всех мест _measure_write подтвердила ровно два вызова, оба исправлены. GUARD текущего PLAN успешен.

### Завершение ANSWER-9

Командная планка: штатный plank-run test_measure_command.py — 17 passed, итог пульта 55.20 с, код 0. Все проверки последовательные; после них код не менялся. PLAN ready, бюджет не повышен. REVIEW approved предыдущего шага не изменён. Новые постоянные тесты, защищённые функции и гейты не менялись. Полный набор и платные шаги не запускались. Настоящие сигналы, повтор 100 сценариев и третье независимое ревью остаются последующим контрольным точкам Оператора по ANSWER-9.
