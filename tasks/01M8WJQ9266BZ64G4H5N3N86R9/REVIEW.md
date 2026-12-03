---
task: 01M8WJQ9266BZ64G4H5N3N86R9
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: записи вариантов параметризованной функции засчитываются её узлу

## Фаза A — план
Таблица покрытия PLAN полна (требования 1–7 → шаг 1). Шаг один, размера MR
(функция + строка сравнения + регенерация карты), подход — точное равенство
строк после снятия хвоста, архитектуре не противоречит. «Влияние на систему»
совпадает с диффом: изменены только `orchestrator/advance_gates/acceptance.py`
(+ карта) и новый `tests/test_advance_gates_acceptance.py`.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `acceptance.py:611-615` — `full_name.split("[", 1)[0]`: хвост с первой `[` всего имени, без `[` имя возвращается целиком. |
| 2 | OK | `acceptance.py:643-646` — каждая запись варианта добавляется в `found[node]` отдельно; суждение по записям не тронуто. |
| 3 | OK | Сравнение `node.name == f"{node.rel}::{node_test_name(where[2])}"` — полное имя с сегментом класса и путём; `test_x_y`, метод, другой файл не путаются (AC-2). |
| 4 | OK | Точное равенство строк, без `startswith`. |
| 5 | OK | Открытая `node_test_name(full_name: str) -> str` в модуле, её зовёт `file_records`. |
| 6 | OK | `record_criterion`, `parse_test_id`, тексты отказов, ветка `by_key` не изменены; существующие тесты не тронуты (дифф `tests/` — только новый файл; гейт исходов: 11831 → 11837, +6). Узлы — только функции Python (`_node_criterion_file` → `_function_text`), имя узла `[` не несёт, поэтому для имён без `[` поведение прежнее. |
| 7 | OK | Новый файл `tests/test_advance_gates_acceptance.py`, `Группа: долгоживущий`, pytest, без `parametrize`, без git/песочницы; только открытые имена (`file_records`, `CriterionFile`, `node_test_name`, `CaseResult`); первая строка каждой функции — `hasattr(acceptance, "node_test_name")`. |

## Замечания
Нет. Заявки «Ловит мутацию» всех шести функций проверены временными
мутациями (см. ниже) — каждая заявленная мутация красит свой тест.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_advance_gates_acceptance.py -p no:cacheprovider -q` — 6 passed.
- `artel.py plank-run 01M8WJQ9266BZ64G4H5N3N86R9` — отказ «планки нет»: тесты
  задачи живут только в `tests/` (долгоживущие), планки в refs/artifacts нет — это ожидаемо для SPEC.
- Временные мутации `acceptance.node_test_name` в памяти (подмена атрибута
  модуля, `file_records` зовёт его через глобальное имя), все 6 тестов:
  - тождество (хвост не снят) → красные `tail_removed_from_plain_function`,
    `tail_removed_keeps_class_segment`, `tail_from_first_bracket_of_full_name`, AC-2;
  - снятие хвоста и сегмента класса (последний сегмент по `::`) → красные
    `tail_removed_keeps_class_segment`, `method_without_bracket_keeps_class`, AC-2;
  - срез по последней `[` (`rfind`) → красный `tail_from_first_bracket_of_full_name`;
  - `s[:s.find("[")]` без проверки находки → красные `name_without_bracket_unchanged`,
    `method_without_bracket_keeps_class`, AC-2.
  Мутация «сравнение по началу строки» в AC-2 разобрана по входу: `test_x_y[0]`,
  `test_x_y` попали бы в `found[func]`, ожидание из двух записей краснеет.
- `python3 scripts/codebase_map.py` + `git diff -- docs/codebase-map.md` —
  расхождение только в строке `built_at_sha`; карта свежая (правка откатана).

## Предложения системе
- Миссия ревьювера велит запускать `plank-run`, а задача с тестами только в
  `tests/` (по SPEC, без планки) получает отказ «планки нет» — стоит в миссии
  (`orchestrator/role_prompt.py`) упоминать этот случай, чтобы отказ не читался как сбой.
