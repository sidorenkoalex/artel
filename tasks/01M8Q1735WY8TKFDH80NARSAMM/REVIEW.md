---
task: 01M8Q1735WY8TKFDH80NARSAMM
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: гейт исходов — отчёт базы у ближайшего предка точки ответвления с тем же деревом кода

## Фаза A: план
- Таблица покрытия PLAN.md полна: требования 1–10 привязаны к шагам 1–2,
  у каждого названа функция (`_judge_ci`, `_first_code_path`,
  `_not_executed`, `_ancestor_report`, `_find_base_report`,
  `BASE_ANCESTOR_LINE`, `base_report_search`).
- Шаги размера MR: одна смена механики в одном модуле + проверка
  долгоживущим файлом test_author. Подход (выделить чистый
  `_find_base_report`, журнал оставить в обёртке `_ci_base_report`,
  поверхность зовёт тот же поиск) не конфликтует с архитектурой: гейт и
  поверхность делят одно правило, чего и требует AC-6.
- «Влияние на систему» = diff: затронут только
  `orchestrator/advance_gates/outcome_integrity.py` (+128/−12); путь отката
  — revert коммита.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `_judge_ci`: `ancestors = repo_context.is_artel(target) and not ci_base`; в `_find_base_report` ветка предков идёт после прежнего поиска по родителям. |
| 2 | OK | `_first_code_path`: `git -c core.quotePath=false diff --no-renames --name-only -z <предок> <точка>` — дифф целиком с точкой, перенос обоими путями, без кавычек; правило — `ci_push_class.is_doc_path` через модуль (AC-3 подменой подтверждает). Первый предок с другим деревом — `return` с остановкой. |
| 3 | OK | `_not_executed`: `unread` → `None`; задания нет → `True`; статус не прочитан/перезапуск (`status is None`) → `None`; иначе `status == "skipped"` (признак хостинга, не последняя попытка). |
| 4 | OK | `_ancestor_report`: первый исполнявшийся предок — единственный кандидат, негодный отчёт → остановка с `attempt.why`. |
| 5 | OK | `ci.MAIN_LINE_MAX_COMMITS` читается при каждом вызове, `ci.first_parent_line` с точкой первой; предел отличён от начала истории проверкой родителя последнего коммита. |
| 6 | OK | Поиск только при `_not_executed(at_point)` истинном; `None`/`False` — прежняя причина. |
| 7 | OK | `BASE_ANCESTOR_LINE` пишется `_ci_base_report` под `BASE_REPORT_ACTION`; в запись прохода идёт через прежний `parent_line`. |
| 8 | OK | Причины `_ancestor_report` называют sha предка (12 знаков) и причину: путь кода, негодность, неустановленное исполнение, предел числом, начало истории. |
| 9 | OK | Для внешних записей и `ci_base: branch` `ancestors=False`; текст причины и запись журнала родителя прежние; классификатор не тронут. Подтверждено прогоном тестов внешних записей, названных в SPEC «Не входит». |
| 10 | OK | Долгоживущий файл `tests/test_01m8q1735wy8tkfdh80narsamm_base_report_search.py` (40 тестов), у каждого «Ловит мутацию: …»; существующие тесты не меняются (diff `tests/` пуст). |

## Замечания
Замечаний blocker/major/minor нет.

Наблюдения (не замечания разработчику):
- `base_report_search` переводит `_Prepare` (сбой git в поиске по
  родителям) в «нет отчёта базы: …», тогда как гейт пропускает `_Prepare`
  наружу своим текстом. Расхождение только на отказе git, вне критериев
  SPEC; на AC-6 не влияет.
- Долгоживущий файл задачи медленный: 89,8 с в CI (порог 60 с), 322 с
  локально. Файл закреплён (лок), правка — `amend-tests` Оператора.
- PLAN «Предложения системе» верно отмечает: при одном компоненте в
  `components:` префикса «компонент <имя>: » нет (`is_multi` ложно),
  а SPEC AC-6 его утверждал; закреплённый тест учитывает это через
  `project_profile.is_multi`, код с ним согласован. Для Оператора — в
  сведение, не дефект.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: в итерации 1 замечаний не заведено.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_01m8q1735wy8tkfdh80narsamm_base_report_search.py -p no:cacheprovider -q`
  — 40 passed (322 с).
- `artel.py plank-run 01M8Q1735WY8TKFDH80NARSAMM` — отказ «планки нет: в
  источнике нет файлов test_*.py»: планка задачи — только долгоживущий
  файл выше, он прогнан напрямую.
- Временная мутация `ancestors = not ci_base` (поиск для всех записей) в
  `_judge_ci`: `pytest … -k test_ac7` — 2 failed (оба рубежа случая
  «внешний проект, ci_base по умолчанию»), 6 passed; код возвращён,
  `git status` чист.
- Тесты внешних записей и `_ci_attempt` из SPEC «Не входит»:
  `tests/test_ci_base_push_guard.py` + `tests/test_01m6tt4fkd1jwsjfvj7328k03y_ci_base_gate.py -k "ac3 or ac14 or push_guard"` — 10 passed;
  `tests/test_01m5xzskk8h096fd3cpn05bqnm_ci_outcome_gate.py -k "test_ac2_ or test_ac3_ or test_ac4_"` — 23 passed;
  `tests/test_01m6bmg29kzv1rx21hfaxzg3cm_verifying_outcome_gate.py -k test_ac7_no_base_report_escalates_at_once` — 2 passed.
- `python3 scripts/codebase_map.py` — разница с закоммиченной картой только
  в строке `built_at_sha` (карта свежа); файл возвращён `git checkout`.

## Предложения системе
- `scripts/codebase_map.py` не разбирает аргументы: `--help` молча
  перегенерирует карту в рабочей копии — у ревьювера нет безопасного
  режима проверки (`--check`).
- Миссия ревью «прогон планки — только `plank-run`» не говорит, что
  делать, когда планка задачи целиком в `tests/` (`plank-run` отказывает
  «планки нет»).
