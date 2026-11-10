---
task: 01M70RYVVZ5JPZ9NJ326MZ2KZH
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Уборка doctor не удаляет базу живого suite-run, если каталог процесса не узнан

## Подход
Разбор `run.json` и сопоставление cwd выносятся в закрытый помощник
`orphans._suite_run_cwds(path) -> (cwd внутри, [(pid, run.json) с
неузнанным cwd])`. Над ним — публичное решение
`orphans.live_suite_run_in(path, cleanup)`: «cwd внутри» либо, только при
`cleanup=True`, «есть живой прогон с неузнанным cwd» (закрыто по
умолчанию). Закрытое имя `_live_suite_run_in` остаётся тонкой обёрткой
(на него ссылаются докстринги `prune.py` и теста).

Вызовы разводятся параметром `_temp_owner_alive(path, cleanup=True)`:
уборка (`_orphan_temp_dirs`, `_fix_orphan_temp_dirs`) зовёт его как
раньше и получает защиту; сторож (`hung_test_watchdog._find_hung_test_runs`)
передаёт `cleanup=False` явно — его поведение прежнее (ANSWER-1, п. 1).
Значение по умолчанию `True` — безопасная сторона для любого нового
вызывающего: неизвестное не удаляется.

Предупреждение печатает `_fix_orphan_temp_dirs` после удаления: для каждой
оставшейся базы `artel-suite-base-*`, которую держит не маркер, а только
живой прогон с неузнанным cwd, — строка `[WARN]` с pid, путём `run.json`,
причиной «каталог процесса не узнан» и «база не удалена». В проверке без
`--fix` строки нет: вывод проверок — строки `Check`, а удаления там нет.

`SYSTEM_LSOF = "/usr/sbin/lsof"` — публичная константа `orphans`, выбор
исполняемого `lsof` читает её на каждом вызове (подмена в тесте доходит).

`hung_test_watchdog.process_cwd(pid, executable)`: при `sys.platform`,
начинающемся с `linux`, сначала `os.readlink(f"/proc/{pid}/cwd")`; `OSError`
— прежний путь `lsof`. `_process_cwd` остаётся именем того же объекта
(`_process_cwd = process_cwd`) — реэкспорт `__init__.py` и подмены
`doctor._process_cwd` в тестах не меняются.

## Шаги
1. `orchestrator/doctor/hung_test_watchdog.py`: `process_cwd` с чтением
   `/proc` на Linux, алиас `_process_cwd`; сторож зовёт
   `doctor._temp_owner_alive(temporary, cleanup=False)`.
2. `orchestrator/doctor/orphans.py`: `SYSTEM_LSOF`, `_suite_run_cwds`,
   `live_suite_run_in`, параметр `cleanup` у `_temp_owner_alive`,
   предупреждение в `_fix_orphan_temp_dirs`.
3. Прогон долгоживущих файлов задачи и тестов затронутых модулей
   (`tests/test_canary_doctor_owner.py`,
   `tests/test_01m4axpy1py4ps1yafamd47vby_canary_doctor.py`, тесты doctor/
   prune), регенерация карты `scripts/codebase_map.py`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 2 |
| 2 | 2 |
| 3 | 1, 2 |
| 4 | 1 |
| 5 | 2 |
| 6 | 2 (ветви мёртвого pid и cwd вне каталога не меняются) |
| 7 | долгоживущие файлы test_author; шаг 3 — прогон |

## Влияние на систему
Затронуты только решения уборки временных каталогов и источник cwd
процесса. Уборка становится строже (удаляет меньше): база может
пережить `--fix`, пока живёт прогон с неузнанным cwd, — это закрыто по
умолчанию и сопровождается предупреждением. Сторож не меняется: явный
`cleanup=False`. `/proc` на Linux даёт тот же cwd, что и `lsof`, там, где
`lsof` отвечал. Гейты, лимиты и существующие тесты не трогаются. Откат —
revert merge-коммита задачи.

## Риски
- Долгоживущий `run.json` с переиспользованным живым pid чужого процесса и
  неузнаваемым cwd держит все базы до смерти процесса — видно по
  предупреждению, удаление вручную.

## Предложения системе
- `orchestrator/prune.py::_run_pid_alive` и `hung_test_watchdog._find_hung_test_runs`
  (`cwd is None -> continue`) — ещё места, где неизвестный cwd читается как
  «нет связи»; для сторожа это сознательно (ANSWER-1), для `prune` стоит
  проверить отдельной задачей.
