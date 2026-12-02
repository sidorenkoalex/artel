---
task: 01M8WG2WDARPD4T1A32PAVNYN4
type: plan
author_role: developer
status: escalate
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

## Эскалация

**Вопросы** (по блокирующести):

1. Отказ «AC-1 — теста нет в отчёте прогона ветки» — ложный, дефект гейта
   пульта, не кода задачи. Как его снять?
   - A. Оператор чинит `orchestrator/advance_gates/acceptance.py:637`
     (`file_records`) отдельной задачей/MR: сравнивать полное имя записи
     без хвоста параметризации `[...]` с именем узла; затем повтор
     `advance` этой задачи без правок кода.
   - B. Мандат в эту задачу: расширить зоны на
     `orchestrator/advance_gates/acceptance.py` (+ тест в
     `tests/test_advance_gates_acceptance*`), разработчик чинит сравнение
     здесь.
   - C. `amend-tests`: AC-1 переписать без параметризации (13 отдельных
     функций `test_ac1_…` либо один тест с циклом) — расходится с формой
     тестов SPEC («варианты — параметризацией pytest литералами»).
   - Дефолт при молчании: A.
2. Первый пункт отказа — «push не удался: `[remote rejected] … (failed)`»
   — выглядит разовым сбоем сервера: сейчас `origin/task/01m8wg2wdarpd4t1a32pavnyn4-…`
   указывает на голову ветки `43d57f529`. Повторить `advance` без
   действий? Дефолт: да.

**Контекст**
- Перечень долгоживущих функций задачи
  (`acceptance_tests/long_lived_functions.sha256.txt`) задаёт AC-1 узлом
  `tests/test_reference_cache.py::test_ac1_source_fill_level_boundaries`;
  функция параметризована 13 вариантами (форма тестов SPEC).
- `reporters/outcome._junit_location` сохраняет имя junit как есть:
  `test_ac1_source_fill_level_boundaries[0-0-ok]` и т.д.
- `advance_gates/acceptance.file_records:637` кладёт запись узлу только
  при `node.name == f"{node.rel}::{where[2]}"` — с хвостом `[0-0-ok]`
  равенство не выполняется ни для одного варианта, у AC-1 ноль записей.
  AC-2 (не параметризован) совпадает — потому отказ только по AC-1.
- Код задачи готов: долгоживущие 14/14 passed, планка (`plank-run`)
  13/13 passed на голове `43d57f529`; diff от `origin/main` — только зоны
  SPEC.
- Долгоживущий тест залочен, гейт — вне зон задачи и защитный механизм:
  ни то, ни другое разработчик без мандата не правит.

**Блокирует**: переход `in_dev -> review` (отказ гейта тестов критериев
в отчёте прогона ветки повторится на любой голове, пока AC-1
параметризован, а сравнение точное).
