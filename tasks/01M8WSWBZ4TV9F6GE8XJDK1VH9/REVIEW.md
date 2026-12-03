---
task: 01M8WSWBZ4TV9F6GE8XJDK1VH9
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: номер критерия записи — по имени без хвоста варианта

## Фаза A: план
- Таблица покрытия полна: требования 1–4 → шаг 1; тесты AC-1/AC-2 — от
  test_author, своих тестов разработчик не добавлял (повтора долгоживущих
  нет).
- Шаг размера MR, проверка названа командами.
- «Влияние на систему» совпадает с диффом: тронуты только
  `orchestrator/advance_gates/acceptance.py` (`record_criterion`) и две
  функции в `tests/test_advance_gates_acceptance.py`; вызывающие
  (`branch_criterion_problems`, `tests_writing.py:1350/1396`) не тронуты.
  Откат — revert условия, обратимо.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `acceptance.py:610` — `node_test_name(name)` только при `not cfile.labelled and not vitest`, до `rsplit(sep, 1)`; `node_test_name` режет по первой `[` (`acceptance.py:618`). |
| 2 | OK | при `vitest` имя не трогается — ни у файла с меткой, ни без; разделитель прежний. |
| 3 | OK | прочие ветви `record_criterion` прежние; тексты находок не менялись; существующие тесты не тронуты (дифф `tests/` — только дописанные функции в конце файла). |
| 4 | OK | AC-1/AC-2 — функции pytest в `tests/test_advance_gates_acceptance.py`, без parametrize/песочницы/git, открытые имена; AC-3 — планка с «Зелёный с рождения:» (plank-run — 1 passed). |

Тесты: обе функции несут `Группа: долгоживущий` (свойство кода — верно),
заявки «Ловит мутацию» называют наблюдаемое расхождение и подтверждены
временными мутациями (см. ниже). Дописанные функции не меняют состояние
модуля/окружения. Ветки под литералы планки нет — правило общее.

## Замечания
Нет blocker/major/minor к разработчику.

Наблюдение для Оператора (не замечание — разделение решено SPEC, требование 4):
требование 2 (vitest не снимает хвост) держит только разовая планка AC-3.
Мутация «снять условие `not vitest`» (`acceptance.py:610`) оставляет
`tests/test_advance_gates_acceptance.py` зелёным (8 passed) и краснит
только планку; после мержа планку никто не гоняет, и эта регрессия
останется без сторожа в `tests/`. Поскольку SPEC сам назначил AC-3
разовым, правка — на уровне SPEC/шаблона анализа, не разработчика.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_advance_gates_acceptance.py -q -p no:cacheprovider` — 8 passed.
- `artel.py plank-run 01M8WSWBZ4TV9F6GE8XJDK1VH9` — 1 passed, код выхода 0.
- Тесты вызывающих: `tests/test_advance_gates_acceptance.py tests/test_01m5aa5ts90rdj2afxb882wtpd_labelled_gates.py tests/test_fsm_advance_tests_writing_test_groups.py tests/test_01m6mzaeg0m8q2gpbx4rsak71z_junit_hidden_dir.py tests/test_01m8rmm649bjkfcaq894xbyfw5_targets_texts.py` — 73 passed, 59 subtests passed.
- Временные мутации `acceptance.py:610–611` (каждая откачена, `git status` чист):
  - M1 хвост не снимается — `test_ac1_…` и `test_ac2_…` красные (2 failed);
  - M2 хвост с последней `[` (`rsplit("[",1)`) — `test_ac1_…` красный;
  - M3 без условия `not vitest` — тесты модуля 8 passed, планка 1 failed (см. наблюдение);
  - M4 без условия `not cfile.labelled` — планка 1 failed.
- `python3 scripts/codebase_map.py` — расхождение с закоммиченной картой только в строке `built_at_sha`; изменение откачено.

## Предложения системе
- Шаблон SPEC/скил analyst: свойство «поведение не меняется» у ветви,
  которую новая правка явно исключает условием (здесь `not vitest`),
  стоит закреплять долгоживущим тестом в `tests/`, а не разовым
  «Зелёный с рождения» — иначе условие можно снять после мержа без
  красного CI (01M8WSWBZ4TV9F6GE8XJDK1VH9, мутация M3).
- Bash-хук отклоняет `f(){…}` и составные команды с `|` внутри `;`-цепочки
  — приём «временная мутация» из review-checklist пришлось делать
  Edit'ами по одной; стоит дать в пульте команду временной мутации с
  гарантированным откатом.
