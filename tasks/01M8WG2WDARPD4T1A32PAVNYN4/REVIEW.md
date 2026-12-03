---
task: 01M8WG2WDARPD4T1A32PAVNYN4
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: ранний сигнал doctor о заполнении предела объёма исходников справочника ядра

## Фаза A — план
- Таблица покрытия PLAN полна: требования 1а–1в, 2, 3, 4а–4г, 5, 6, 7 — каждое привязано к шагу.
- Шаги размера MR (поверхность + константы; подмодуль doctor + подключение; документ триггера + карта).
- Подход повторяет образец `doctor/suite_cost.py` (алерт без чисел, дедуп `raise_alert`), `_read_commit` не тронут — с конвенциями не конфликтует.
- «Влияние на систему» совпадает с diff: 8 файлов, все в `zones` SPEC; пределы `CORE_REFERENCE_MAX_*` не изменены; путь отката — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1а | OK | `reference_cache.py` `source_volume`: тот же `_list_tree` со сроком `CORE_REFERENCE_GIT_TIMEOUT_SEC`, без `cat-file`; возвращает (len, сумма size) тех же записей |
| 1б | OK | `VolumeUnavailable(Exception)` с `reason`; `_Failure` переводится `from None`, наружу не выходит; нет клона — `NO_CLONE`, как у сборки |
| 1в | OK | `source_fill_level`: `over` строго `>`, пороги `>=` умножением, по каждому пределу, уровень по большей (первый сработавший при обходе alert→warn) |
| 2 | OK | `_read_commit` в diff не тронут |
| 3 | OK | `config.py`: 0.75/0.85 рядом с пределами, комментарий с текстом SPEC; прочие пределы не тронуты |
| 4а | OK | `core_reference(name) is None` и `TargetsError` → `[]` |
| 4б | OK | `branch_commit` → `None` — `skip` с причиной; `VolumeUnavailable` — `skip` с `reason`. `entry["base"]` у нормализованной записи есть всегда (`targets.py:934`) |
| 4в | OK | Текст и уровни дословно по SPEC; доля `value / limit * 100:.1f` = `share * 100:.1f`; статус `ok` только при уровне `ok` |
| 4г | OK | Алерт `trigger`/`core_reference.volume` при `alert`/`over`, текст без чисел и sha; дедуп и повтор после ack — по `alerts.raise_alert` (alerts.py:93–108) |
| 5 | OK | `doctor/cli.py` — сразу за `check_project_conventions`, до `recovery_check`; фасад импортирует подмодуль и `reference_cache` |
| 6 | OK | `docs/triggers.md` — строка №34 в формате №33, все пять колонок по SPEC |
| 7 | OK | Значения пределов и поведение сборки не меняются |

Тесты: AC-1 (`tests/test_reference_cache.py`) и AC-2 (`tests/test_doctor_core_reference_volume.py`) — новые файлы, pytest, параметризация литералами, только открытые имена, без git; «Группа: долгоживущий» верна (это свойства кода). Заявки «Ловит мутацию» называют наблюдаемое расхождение и подтверждены временными мутациями (см. ниже). Существующие тесты не изменены (diff `tests/` — только два новых файла). Помощник `volume_alerts` и фикстура `project` состояние меняют только через `initialized_tmp_root`/`monkeypatch`.

## Замечания
Замечаний уровня blocker/major/minor нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_reference_cache.py tests/test_doctor_core_reference_volume.py -p no:cacheprovider -q` — 14 passed.
- `artel.py plank-run 01M8WG2WDARPD4T1A32PAVNYN4` — 13 passed, код выхода pytest 0 (AC-3..AC-6).
- Временные мутации (внесены Edit, после прогона возвращены; `git status --short` пуст, повторный прогон — 14 passed):
  - `_ALERT_LEVELS` += `"warn"` (алерт на уровне warn) — `test_ac2_line_level_and_alert_without_numbers` FAILED;
  - `>=` → `>` у порогов `source_fill_level` — FAILED варианты `[0-25165824-warn]`, `[1500-0-warn]`, `[1700-0-alert]`, `[1700-25165824-alert]`.
- `grep '"base"' orchestrator/targets.py` — `flat["base"]` задаётся при нормализации записи (строка 934): `entry["base"]` не даёт KeyError.

## Предложения системе
- Песочница шага ревью отклоняет `cp` во `/tmp` и составные команды — приём «временная мутация» из review-checklist пришлось делать парой Edit туда-обратно; стоит назвать этот способ в скиле прямо.
