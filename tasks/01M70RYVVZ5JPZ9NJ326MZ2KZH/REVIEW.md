---
task: 01M70RYVVZ5JPZ9NJ326MZ2KZH
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Уборка doctor не удаляет базу живого suite-run, если каталог процесса не узнан

## Фаза A — план
- Таблица покрытия полна: требования 1–7 привязаны к шагам; шаги размером с MR.
- Подход (параметр `cleanup` у `_temp_owner_alive` с дефолтом `True`, явный
  `cleanup=False` у сторожа, алиас `_process_cwd = process_cwd`) отвечает
  ANSWER-1 п. 1 («параметр или отдельная функция») и сохраняет реэкспорт
  `orchestrator/doctor/__init__.py:157,177` без правки (SPEC «Не входит»).
- «Влияние на систему» совпадает с diff: тронуты только `orphans.py` и
  `hung_test_watchdog.py` (+ сгенерированная карта); гейты, лимиты и тесты
  не изменены; откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orphans.py:100-101` — при `cleanup=True` неузнанный cwd живого прогона защищает базу; `_orphan_temp_dirs`/`_fix_orphan_temp_dirs` зовут `_temp_owner_alive` с дефолтом `True`. |
| 2 | OK | `orphans.py:158-178`, вызов `:194` в `_fix_orphan_temp_dirs`: строка `[WARN]` с pid, путём `run.json`, «каталог процесса не узнан», «база … не удалена». Ветви «маркер владельца» и «cwd внутри» отсеяны раньше, так что строка выходит только для баз, которые держит именно неузнанный cwd. |
| 3 | OK | `hung_test_watchdog.py:191` — `cleanup=False`; ветвь `cwd is None -> continue` сторожа не тронута. |
| 4 | OK | `hung_test_watchdog.py:69-89`: на `linux*` сначала `os.readlink("/proc/<pid>/cwd")`, `OSError` → прежний `lsof`; на darwin ветвь не входит. |
| 5 | OK | `orphans.py:64` `SYSTEM_LSOF = "/usr/sbin/lsof"`, читается на каждом вызове (`:82`) — подмена доходит; боевой выбор прежний. |
| 6 | OK | Мёртвый pid (`:80-81`) и cwd вне каталога — прежние ветви; держит AC-2 (строки dead/outside) и AC-3 (мёртвый pid — сирота удалена без предупреждения). |
| 7 | OK | Два долгоживущих файла `tests/test_01m70ryvvz5jpz9nj326mz2kzh_*.py`, у каждого теста «Ловит мутацию: …» с наблюдаемым расхождением; настоящие `config.LOGS` не трогаются (`real_git`/`tmp_path`). |

## Замечания
Blocker/major нет. Замечаний к разработчику нет.

Наблюдение без оценки (вкус, в реестр не заносится): `_warn_unrecognized_suite_bases`
(`orphans.py:168-175`) повторяет проверки маркеров из `_temp_owner_alive`
(`:137-141`) и заново зовёт `lsof` для каждой оставшейся базы. Если
`lsof` зависает, `--fix` ждёт ещё по 10 с на базу × живой прогон сверх
тех, что уже уходили на `_orphan_temp_dirs` и повторную проверку. На
корректность это не влияет: если две ветви разойдутся, пострадает только
предупреждение, решение об удалении от этой функции не зависит.

### Наблюдения для Оператора (указание на гейте SPEC)
- п. 1 (В1): AC-2 подменяет не `doctor._process_cwd`, а `doctor.subprocess.run`
  (ответ `lsof`) и `os.readlink`, поэтому cwd проходит через настоящий
  `process_cwd`. Свойство таблицы решения проверено, но не той подменой,
  что названа в указании.
- п. 5 (В5): AC-5 лежит в файле с `pytest.mark.size("small")`, а указание
  называет размер «средний». Алерты подменены через `doctor.alerts`, БД
  пульта не открывается — это соответствует указанию.
- п. 2, 3, 4, 6 выполнены: предупреждение читается из stdout `doctor --fix`;
  случай мёртвого pid есть (`test_ac3_dead_pid_run_removes_orphan_without_warning`);
  AC-4 сделан малым через `doctor.subprocess.run` с журналом argv;
  `readlink` подменён только для `/proc/<pid>/cwd`, `PATH` без каталогов с `lsof`,
  cwd владельца в AC-1 лежит вне базы.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет.

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M70RYVVZ5JPZ9NJ326MZ2KZH`: отказ «планки нет — в
  refs/artifacts нет test_*.py», pytest не запускался. Критерии держат
  долгоживущие файлы.
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m70ryvvz5jpz9nj326mz2kzh_doctor_fix_suite_base.py tests/test_01m70ryvvz5jpz9nj326mz2kzh_suite_base_decision.py tests/test_canary_doctor_owner.py tests/test_01m4axpy1py4ps1yafamd47vby_canary_doctor.py`:
  24 passed, 4 subtests passed.
- `python3 -m pytest -p no:cacheprovider -q tests/test_doctor.py tests/test_doctor_closed_ref_fix.py tests/test_liveness.py tests/test_pin_prune_orphan_guards.py tests/test_prune_abolished_rules.py`:
  133 passed, 11 subtests passed.
- Временные мутации, внесены одновременно и потом вернуты:
  (1) сторож без `cleanup=False` (`hung_test_watchdog.py:191`);
  (2) убран вызов `_warn_unrecognized_suite_bases()` (`orphans.py:194`).
  Прогон двух долгоживущих файлов: 3 failed — `test_ac5_…` и
  `test_ac1_…[None]`, `test_ac1_…[1]`; 13 passed. Код вернул,
  `git status` чистый.
- `python3 scripts/codebase_map.py` + `git diff -- docs/codebase-map.md`
  без строки `built_at_sha`: пусто, карта свежа. Регенерацию откатил.

## Предложения системе
- `orchestrator/prune.py::_run_pid_alive`: неизвестное состояние процесса,
  возможно, по-прежнему читается как «мёртв» (по PLAN); стоит проверить
  отдельной задачей.
- Миссия шага ревью требует прогнать планку `plank-run`, но у этой задачи
  планки нет вовсе (все критерии ушли в `tests/`). Брифу стоит заранее
  говорить, что планка пуста, чтобы отказ команды не выглядел сбоем.
