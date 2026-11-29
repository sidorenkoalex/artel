---
task: 01M70RZS8Q09GSHWFGANE3FHX7
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Защищённые пути: маски со звёздочкой в no_paths действительно защищают

## Фаза A — план
- Таблица покрытия полна: требования 1–8 сопоставлены шагам (6 — долгоживущие файлы test_author, 7 — без правок `tests/`).
- Шаги размера MR (три модуля + карта), подход не конфликтует с архитектурой: формула остаётся в `config` без импорта модулей пульта.
- «Влияние на систему» сходится с diff: тронуты только `config.py`, `project_profile.py`, `targets.py` (+ карта); откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `config.py:915-917` — запись со звёздочкой вне прежних форм идёт в `path_mask_matches` (регулярка перенесена дословно из `mask_matches`: `*` → `[^/]*`, `**` → `(?:[^/]*/)*` / хвостовой `.*`, прочее `re.escape`). |
| 2 | OK | Сверено чтением (указание Оператора, п. 3): `project_profile.mask_matches` (`project_profile.py:46-50`) — однострочная обёртка над `config.path_mask_matches`; второй копии регулярки нет (grep по `orchestrator/`, `scripts/`). `config` импортирует только `re`. |
| 3 | OK | `any_dir_mask_name` (`config.py:924-935`) признаёт прежней формой только `**/<один компонент без * и />[/]` — для них ветка прежняя дословно. `**/a/b`, `**/*.env`, `**/` уходят в маску — по SPEC это записи-маски. `PROTECTED_PATHS` артели (`config.py:861-867`) записей-масок не несёт. AC-4 зелёный. |
| 4 | OK | Запись без `*` — прежний префикс (`config.py:918`), `?[{` буквальны; пары D1 в `test_ac4_plain_entry_special_chars_are_literal`. |
| 5 | OK | `targets.py:1015-1020` + `_no_paths_mask_error`: отказ на `?`/`[`/`{` для записи не `DEFAULT_TARGET`; текст `поле 'no_paths' — '<значение>': …`. Проверка идёт после валидации `no_paths` как списка строк (`targets.py:1005-1012`) — `entry["no_paths"]` гарантированно есть. |
| 6 | OK | Долгоживущие `tests/test_01m70rzs8q09gshwfgane3fhx7_{mask_formula,zone_gate}.py`, литералы, заявки «Ловит мутацию» у каждого теста. |
| 7 | OK | diff `tests/` вне файлов задачи пуст. |
| 8 | OK | Условие `endswith("/") and "*" in value and any_dir_mask_name(value) is None` покрывает и `src/*/`, `**/node*/`, и `**/a/b/` (в нём есть `**`); `**/.claude/` и `ci/` проходят. |

Указание Оператора на гейте SPEC: п. 3 — устройство «одной формулы» проверено чтением, копии нет; п. 4 — пары требования 4 (D1) есть в `test_ac4_plain_entry_special_chars_are_literal`, проверка неизменности головы ветки в `origin` и `refs/artifacts/<id>` при отказе (D2) есть в `test_ac6_zone_gate_uses_mask_formula` (`git_heads` до/после). Расхождений тестов с указанием нет.

## Замечания

Нет замечаний уровня blocker/major/minor.

Наблюдения (не замечания):
- `workspace.py:346-373` (`_wrapper_pattern`, `_wrapper_pathspec`, `wrapper_covers`) по-прежнему решают «маска или нет» префиксом `**/`, а не `any_dir_mask_name`/наличием `*`: запись обвязки `foo*/` пойдёт как буквальный путь. Это поле `agent_wrapper` — вне задачи (SPEC «Не входит»), упомянуто для копилки.
- `brief.py:717-748` зовёт `is_protected_path` со списком обвязки: записи обвязки со звёздочкой теперь сверяются маской — поведение расширяется в ту же сторону, что требование 1; в действующих записях таких масок не видел.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

(записей нет)

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m70rzs8q09gshwfgane3fhx7_mask_formula.py tests/test_01m70rzs8q09gshwfgane3fhx7_zone_gate.py` — 97 passed за 10.5 с.
- `artel.py plank-run 01M70RZS8Q09GSHWFGANE3FHX7` — отказ «планки нет: в refs/artifacts нет test_*.py»: у задачи только долгоживущие тесты в `tests/`, pytest не запускался.
- Существующие тесты, зовущие формулу: `pytest tests/test_project_profile.py tests/test_01m5t19041xe2kb6a52f0at0nf_wrapper_entry.py tests/test_01m4s0jvb85w9ty1esgnbh97fp_card_match.py tests/test_protected_test_settings.py tests/test_01m3ychp14179r32sfjvkqb32g_model_sets.py tests/test_01m55vgdhxq55yr2yxxbpahtnb_zones_long_lived.py tests/test_checkpoint_zone_mandate.py` — 89 passed, 126 subtests passed.
- Временная мутация в памяти (код не правился): `targets.NO_PATHS_GLOB_CHARS = ('?', '[')` → `test_ac7_check_refuses_glob_chars_in_no_paths('a{b}.yml')` падает «DID NOT RAISE TargetsError» — заявка теста подтверждена.
- `grep -rn -e PROTECTED_PATH_ANY_DIR_MASK -e mask_matches -e is_protected_path orchestrator scripts` — других копий формулы масок нет; все места сверки защищённых путей зовут `config.is_protected_path`.

## Предложения системе
- Сторож роли отклоняет `python3 -c "…pytest.main([<один файл>])"` как полный прогон набора — временную мутацию в памяти через pytest не прогнать, пришлось звать тест-функции напрямую. Адрес: сторож полного прогона (`orchestrator/role_prompt.py`/хук роли), класс «ложное срабатывание на прогон одного файла».
