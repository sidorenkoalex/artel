---
task: 01M8Y3AMYESVF3JK1AK4KX18KQ
type: plan
author_role: developer
status: escalate
schema_version: 5
---

# PLAN: итог задания CI принимается для дерева с приложениями PLAN в режиме `full_suite: ci`

## Подход
Одна правка в `orchestrator/acceptance.py::_ci_job_run`: база записи
`entry.get("base") or config.MAIN_BRANCH` вынесена в локальную `base`, и
`_ci_result_conditions` получает ту же проверку доказательства приложений,
что режим `local`: `appendix_refusal=lambda head: _appendix_ci_refusal(conn,
task_id, repo, head, base)`. Остальное — уже существующая механика
`_ci_result_conditions`: при равных деревьях проверка не зовётся (AC-3), при
пустой причине добавляется основание `CI_BASIS_APPENDICES` (AC-1), непустая
причина уходит в «не начат» с нормализацией пробелов (AC-2). Основание в
запись зелёного итога уже дописывает `_basis_suffix(bases)`.

## Шаги
1. Правка `_ci_job_run` (передача `appendix_refusal` с базой записи);
   регенерация `docs/codebase-map.md` (новые долгоживущие файлы tests/ от
   test_author). Проверка: `python3 -m pytest
   tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_appendix_tree.py
   tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_equal_trees.py
   tests/test_01m6trky1a41qszmcxy9tkyxg7_ci_result.py
   tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py` — 82 passed.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 (механика `_ci_result_conditions` + `_basis_suffix`) |
| 3 | 1 (прежняя ветка «не принят» в `_ci_job_run`) |
| 4 | 1 (`gate_tree != head_tree` в `_ci_result_conditions`) |
| 5 | 1 (режим `local`, условия 3а–3з, гейт мержа не тронуты; `both` идёт тем же `_ci_job_run`) |

## Влияние на систему
Меняется только CI-путь (`ci`, CI-половина `both`): дерево гейта, отличное от
дерева головы, теперь принимается при доказательстве CI (условия 3а–3з
`_appendix_ci_refusal`, не тронуты); без доказательства — прежний «не начат»
с причиной проверки вместо общей `TREE_DIFFERS`. Для проекта не-артели
`_appendix_ci_refusal` возвращает `TREE_DIFFERS` — поведение прежнее. Гейты,
тесты и лимиты не ослабляются; юнит-тесты своих не добавлял — все три AC
закрыты долгоживущими тестами задачи. Откат — revert одного коммита.

## Риски
Красный итог CI на дереве с приложениями пишется без основания
`CI_BASIS_APPENDICES` (как и прежде для свежести) — SPEC этого не требует.

## Предложения системе
- В шаге роли `ls`/`cat` в Bash недоступны (command not found) — уже
  отмечено test_author; стоит упомянуть в миссии шага.
- Гейт формы (случайный вход без закреплённого зерна) не проверяется на
  выходе `tests_writing` / в `preflight` test_author: долгоживущие тесты с
  `random.randrange` прошли фиксацию и уронили только выход `in_dev`, где
  разработчик их править не вправе. Повтор класса: 01M8XXA5DGCCXWYDKHCB0886HR
  (коммит 44e682022, та же правка через amend-tests). Стоит включить
  `test_lint.random_input_findings` в гейт выхода `tests_writing` и в
  `preflight`.

## Эскалация
**Код причины:** правка долгоживущих тестов задачи (гейт формы на
`in_dev -> verifying`).

**Вопросы**
1. (блокирующий) Отказ перехода `in_dev -> verifying`: гейт формы находит
   случайный вход без закреплённого зерна в фикстурах `stand` долгоживущих
   тестов задачи —
   `tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_appendix_tree.py::stand`
   (строки 69, 71) и
   `tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_equal_trees.py::stand`
   (строки 67, 69): `s.seed = random.randrange(1 << 32)` →
   `s.rng = random.Random(s.seed)`. Файлы зафиксированы перечнем сумм —
   разработчик их не правит.
   Варианты: (а) `amend-tests`: закрепить зерно литералом
   (`s.seed = 20261203`), как в прецеденте 01M8XXA5DGCCXWYDKHCB0886HR
   (коммит 44e682022); утверждения и проверки не меняются; (б) иное решение
   Оператора.
   Дефолт при молчании: (а).

**Контекст**
- Код задачи готов и закоммичен пультом (75c6c943d):
  `orchestrator/acceptance.py::_ci_job_run` передаёт
  `appendix_refusal=lambda head: _appendix_ci_refusal(conn, task_id, repo,
  head, base)`, `base = entry.get("base") or config.MAIN_BRANCH`;
  карта регенерирована. 4 файла тестов — 82 passed.
- Нарушение — только в форме фикстур долгоживущих тестов, не в коде задачи.

**Блокирует:** переход `in_dev -> verifying` (гейт формы) — без правки
двух строк зерна в двух долгоживущих файлах шаг сдать нельзя.
