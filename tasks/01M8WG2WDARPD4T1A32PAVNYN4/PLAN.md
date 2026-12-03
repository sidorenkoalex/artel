---
task: 01M8WG2WDARPD4T1A32PAVNYN4
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: ранний сигнал doctor о заполнении предела объёма исходников справочника ядра

## Подход
Только наблюдение, предел не трогается (класс «лимит» ADR-0002).

- `orchestrator/reference_cache.py`: исключение `VolumeUnavailable(reason)`,
  `source_volume(clone, sha)` — тот же `_list_tree` (тот же отбор `.py`,
  тот же пропуск blob крупнее `CORE_REFERENCE_MAX_BLOB_BYTES`) со сроком
  `CORE_REFERENCE_GIT_TIMEOUT_SEC`, без `cat-file`; `_Failure` переводится
  в `VolumeUnavailable` с текстом «<алерт>: <подробность>» (`from None` —
  внутреннее исключение наружу не выходит, даже цепочкой). Отсутствие
  клона — тот же `NO_CLONE`, что у `_read_commit`.
  `source_fill_level(files, total)` — сравнение умножением, по каждому
  пределу отдельно, уровень по большей доле.
- `_read_commit` не меняется вовсе: переиспользование `source_fill_level`
  допустимо, но не обязательно (требование 2); дословно прежняя проверка
  гарантирует порядок «сначала файлы» и прежние тексты без риска.
- `orchestrator/config.py`: `CORE_REFERENCE_SOURCE_WARN_RATIO = 0.75`,
  `CORE_REFERENCE_SOURCE_ALERT_RATIO = 0.85` рядом с пределами.
- Новый подмодуль `orchestrator/doctor/core_reference_volume.py` по образцу
  `doctor/suite_cost.py`: обращается к `doctor.reference_cache.<имя>` в
  момент вызова (подмена атрибутов модуля в тестах действует), алерт
  `trigger`/`core_reference.volume` с текстом без чисел и sha (дедуп
  `raise_alert` среди неподтверждённых).
- Фасад `doctor/__init__.py` импортирует `reference_cache` и функцию;
  `doctor/cli.py` зовёт проверку сразу за `check_project_conventions`.
- `docs/triggers.md` — строка №34 в формате №33.

## Шаги
1. `reference_cache.py` + `config.py`: исключение, две функции, две доли;
   долгоживущий `tests/test_reference_cache.py` (AC-1) зелёный.
2. Подмодуль doctor, фасад, подключение в `cli.py`; долгоживущий
   `tests/test_doctor_core_reference_volume.py` (AC-2) и планка AC-3..AC-6
   зелёные.
3. `docs/triggers.md` №34; регенерация `docs/codebase-map.md`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1а–1в | 1 |
| 2 | 1 (`_read_commit` не тронут) |
| 3 | 1 |
| 4а–4г | 2 |
| 5 | 2 |
| 6 | 3 |
| 7 | 1, 2 (пределы и сборка не меняются) |

## Влияние на систему
- Пределы справочника (`CORE_REFERENCE_MAX_*`) и поведение сборки при
  превышении не меняются: `_read_commit` и `_list_tree` не правятся,
  `source_volume` только читает `ls-tree` (тот же вызов, что сборка).
- `doctor` получает одну строку на проект со включённым справочником и
  один вызов `git rev-parse` + `git ls-tree` на проект (локально, без сети,
  со сроком). Любой сбой — строка `skip`, команда не падает.
- Новый алерт-источник `core_reference.volume` вида `trigger` — один
  открытый на проект; гейты, тесты, инварианты не затрагиваются.
- Откат — revert merge-коммита задачи.

## Проверка
- Долгоживущие `tests/test_reference_cache.py`, `tests/test_doctor_core_reference_volume.py`
  — 14 passed; свойства поверхности покрыты ими и планкой, своих тестов в
  `tests/` не добавлено.
- Планка (`plank-run`) — 13 passed (AC-3..AC-6).
- Тесты doctor и справочника (15 файлов, в т.ч. `test_doctor.py`,
  `test_01m4s24963r9h18an2xdp6r15b_cache.py`, `test_reference_command.py`,
  `test_01m6n7cykdamakenx60cbk7vqx_doctor_lines.py`) — 372 passed.
- `docs/codebase-map.md` регенерирована.

## Риски
- `ls-tree` большого клона в `doctor` — до 60 с срока; у артели ~1000
  файлов — доли секунды.

## Предложения системе
- `orchestrator/advance_gates/acceptance.py:637` (`file_records`): запись отчёта сопоставляется с узлом долгоживущей функции общего файла точным равенством `node.name == f"{node.rel}::{where[2]}"`; у параметризованного теста полное имя в отчёте несёт хвост `[<id>]` (`reporters/outcome._junit_location` его не срезает), поэтому параметризованная функция-узел никогда не находит своих записей — ложный отказ «теста нет в отчёте прогона ветки». Чинить сравнением имени без хвоста `[...]` (и тестом на параметризованный узел).
- coding-standards.md советует гонять тесты затронутых модулей, но `pytest -n` в шаге роли валит воркеры xdist («node down: Not properly terminated», вероятно предел процессов роли) — стоит назвать в скиле, что в шаге роли `-n` не работает.

## Ответ на эскалацию (ANSWER-2)
- Вариант A: дефект сравнения узла параметризованной функции в
  `orchestrator/advance_gates/acceptance.py` (`node_test_name`,
  `file_records`) исправлен задачей 01M8WJQ9266BZ64G4H5N3N86R9, смержен в
  main (97c8d1f3f) и подтянут в ветку задачи (dbcf67773). Код и тесты
  задачи не менялись.
- После подтяжки `docs/codebase-map.md` регенерирована
  (`python3 scripts/codebase_map.py`) — карта отставала от подтянутого main.
- Перепроверка на голове ветки: долгоживущие 14 passed, `plank-run` 13 passed.
- Разовый отказ отправки ветки — повтор перехода без действий.
