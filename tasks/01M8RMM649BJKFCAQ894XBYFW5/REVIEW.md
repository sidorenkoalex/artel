---
task: 01M8RMM649BJKFCAQ894XBYFW5
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: прогоны и проверка критериев по перечню функций задачи

## Фаза A: план
- Таблица покрытия полна (требования 1–8 → шаги 1–5), шаги размера MR.
- Подход (две публичные функции `long_lived_targets`/`long_lived_texts`,
  все читатели перечня переходят на них) соответствует SPEC и разделу
  «Оценка объёма» (монолит). «Влияние на систему» совпадает с diff: пять
  файлов зоны, `tests/` разработчик не трогал (долгоживущие файлы — от
  автора тестов, AC-2 поправлен `amend-tests` по ANSWER-1).

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/advance_gates/acceptance.py:192-211` — ключи перечня файлов ∪ идентификаторы, чей путь (`_ident_path`, до первого `::`) не в перечне; ошибка любого чтения → `(None, причина)`; «перечня функций нет» (`functions` None, причина пуста) → ключи. Обработка `(None, …)` в местах вызова — как прежде (`_acceptance_run_body` `:932-934`, `pull.py:673-686`, `fsm_autogate.py:138-141`). |
| 2 | OK | `long_lived_texts` `:247-283`: вход `gitcmd.show(t["branch"], path, repo=…)` как прежде; строки функции по правилу Т5 (`_function_span`: первый декоратор/`def` … `end_lineno`), отбор `guard.qualified_test_methods`; отсутствующая функция — `(None, …)` с идентификатором; непрочитанный файл — причина с путём и «не прочитан»; пометка с отступом на строках span (включая строку между декоратором и `def`) — причина с идентификатором и номером строки файла. Литералы исключены разбором всего файла (`guard.indented_ac_marker_hits`). |
| 3 | OK | `_acceptance_run_body` и `pull.py` берут цели; `_seed_repeats_escalate` `:397-414`: файлы — прежним одним вызовом и именем отчёта, узлы — по одному `run_repeat`, деталь называет узел вызова (`node or test.node`). |
| 4 | OK | `_node_criterion_file` `:547-569`: компонент по `long_lived_dir`, текст функции из `gitcmd.show("HEAD", path, repo=run_cwd)`, номера только по тексту функции; сбой → элемент с `problem`; `CriterionFile.problem` последним с умолчанием `""`; `branch_criterion_problems` начинает находки с проблем элементов; подпись `criterion_files` прежняя. |
| 5 | OK | `fsm_autogate._plank_sources` — тексты `long_lived_texts`, ошибка → прежняя ветка ошибки источников; начала причин («перечень долгоживущих файлов не прочитан», «долгоживущий файл планки не прочитан») сохранены. |
| 6 | OK | `guard.module_test_files` `scripts/guard.py:5026-5047` (fullmatch `tests/test_[a-z0-9_]+\.py`, `config.is_protected_path`, отсев `<26 знаков id>_`); `plank_run._long_lived_arg(arg, t, task_id, target)` — (а) шаблон имени, (б)/(в) только при `repo_context.is_artel(target)`; оба вызова передают `t`. Зоны — `zones` ∪ `zones_extension` (`None` пропускается). |
| 7 | OK | Перечень файлов, `long_lived_manifest`, `review.py` не тронуты; названные закрытые функции сохранили имена и подписи; `indented_ac_marker_errors_from_files` — ответы прежние (тело вынесено, `splitlines` и фильтр литералов те же). |
| 8 | OK | Три долгоживущих файла задачи, стиль pytest, через публичные имена; заявки «Ловит мутацию» у каждого теста и правдоподобны (AC-5 повторов — удвоенный узел/чужой узел, AC-3 — диск vs голова, `main` без функции). |

## Замечания
Блокирующих и major нет. Наблюдения без требования правки:
- minor (наблюдение) — `orchestrator/advance_gates/acceptance.py:633-636` — `file_records` сопоставляет запись узлу по `node.name == f"{rel}::{where[2]}"`; совпадёт ли полное имя метода в `CaseResult` с формой `Класс::метод` идентификатора перечня — зависит от `project_profile.parse_test_id` и формы отчёта компонента. Путь — задел (требование 4, у артели не исполняется), долгоживущим тестом не покрыт; при переводе артели на компоненты стоит проверить. Замечанием разработчику не ставлю: SPEC эту сторону не требует.
- minor (вкус) — `acceptance.py:282` повторяет вырезание строк, которое уже делает `_function_text`; можно звать его — не обязательно.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Замечаний в реестр нет (наблюдения выше — не замечания).

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -p no:cacheprovider -rfE tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py tests/test_01m8rmm649bjkfcaq894xbyfw5_module_test_files.py tests/test_01m8rmm649bjkfcaq894xbyfw5_targets_texts.py tests/test_fsm_autogate_long_lived.py tests/test_plank_run_edges.py tests/test_guard_plank_bans.py` — 43 passed за 235 с (долгоживущие файлы задачи + тесты затронутых `fsm_autogate`, `plank_run`, `guard` пометок/позиционного `CriterionFile`).
- `artel.py plank-run 01M8RMM649BJKFCAQ894XBYFW5` — отказ «планки нет: … нет файлов test_*.py»: у задачи только долгоживущие тесты (перечень лока), разовой планки нет; они прогнаны пунктом выше.
- Точечно прочитаны `plank_run._long_lived_target` (узел файла модуля с `::` проходит как есть), схема `tasks.zones_extension` (колонка есть, `None` отсекается), `record_location`, импорт `idgen` в `scripts/guard.py`.
- CI коммита 4c038e5f — зелёный (16 проверок, из пакета).

## Предложения системе
- Пакет ревью: `pytest` в рабочей копии без `-rfE`/`tail` не печатает итоговую строку при `-q` (похоже, conftest глушит сводку) — ревьювер теряет прогон на поиск формы вывода; стоит упомянуть форму команды в review-checklist.
