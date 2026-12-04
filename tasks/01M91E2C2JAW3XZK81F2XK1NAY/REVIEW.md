---
task: 01M91E2C2JAW3XZK81F2XK1NAY
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: answer — сверка «Чем покрыто после» с кодовой веткой задачи и мандатом

## Фаза A — план
- Таблица покрытия PLAN полна (требования 1–9 → шаги 1–4). Шаги — единицы
  размера MR. Подход (одно распознавание ссылок `_cell_refs` на основе
  `_covered`; одно вычисление контекста `coverage_context`/`_cell_context`
  для формы и сверки) соответствует требованию 5 и не конфликтует с
  архитектурой. «Влияние на систему» сходится с diff: `matrix_refusals`
  изменён только выносом вычисления профиля в `_cell_context` (тот же код),
  `zones-extend` не тронут.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `answer.py:136-137` — сверка после `_refuse_without_matrix`, только при мандате, требующем матрицы (`_matrix_mandate_elements` не `None`, в т.ч. зоны и мандат по идентификатору); отказ `sys.exit` со своим заголовком `COVERAGE_REFUSAL_HEADER`, до коммита ANSWER. Все четыре состояния идут через `_read_checked_answer_file` (`answer.py:307, 480, 485, 501`). |
| 2 | OK | `mandate.py` `_cell_refs`: ячейка сверяется только при `_covered(cell, profile, bounds)` или `_covered(cell, other, True)`; артель — `_TEST_REF_RE` с IGNORECASE по тексту со снятым выделением; профиль — `_PY_PATH_RE` в области; компонентные ссылки — из `cell.strip()` теми же `_backtick_spans`/`_TOKEN_SPLIT_RE`/`_FILE_PATH_TOKEN_RE`, что у `_component_covered`. Хвост — `_REF_TAIL_RE` по грамматике SPEC. Пустые ссылки признанной ячейки — «не удалось выделить». |
| 3 | OK | `_existence_reason` + ветка `files is not None and not present`; не-`.py` — только наличие; `files=None`/`read→None` — пропуск. Проверка `_within(name, ref.name)` — имя либо класс-префикс с границей `::`. `coverage_warning` различает пустую ветку и непрочитанное дерево/текст. |
| 4 | OK | `_weakened_elements` берёт все элементы всех строк обоих маркеров ослабления (не зон); `_weakened_reason` — пути целиком, все шесть условий, «W — весь файл» раньше «назовите покрывающий тест» (О-10), `:N` без текста/не-`.py` — «строку нельзя отнести». |
| 5 | OK | Сигнатуры совпадают с SPEC; `answer._refuse_uncovered` берёт `**coverage_context(...)` — то же `_cell_context`, что у `matrix_refusals`. Дерево — `gitcmd.ls_tree_files(code_branch, ".", repo=task_repo)` (сбой git → `None` → предупреждение, fail-open), текст — `gitcmd.show` с кэшем. |
| 6 | OK | Правила формы, `_covered`, `mandate.refusals`, заголовок формы, `zones-extend` не менялись. |
| 7 | OK | `docs/operator-gates.md:95-105` — сверка и форма «не покрыто» + «ок при условии». |
| 8 | OK | Правка входов по ANSWER-1: способ А — `commit_covering`/`covering_source` в `weakening_answer` и в ac5 только для канала `answer`; `commit_cell_file` в `cell_outcome`; способ Б — `mandate_matrix.matrix`, `operator_mandate`, `operator_answer`/`grant` (оба умолчания), `test_outcome_prior_module.grant`, parametrize `weakening_answer`, Ac19, `mandate_answer`; ac14 — `other` без `broken`. Утверждения не менялись; гейт исходов: находок, покрытых мандатом, 0. Случайная строка ac5 — `randrange(1, 99)`, тело `covering_source` покрывает строки 1–100. |
| 9 | OK | Прочие тесты не тронуты (diff --stat). |

## Замечания
Нет замечаний blocker/major/minor.

Наблюдения (не замечания):
- `commit_covering` вызывается и для отказных подслучаев канала `answer`
  (ссылка вне области) — коммит файла вне области исход не меняет, отказ
  формы наступает раньше сверки.
- Файл `.py` в ветке с синтаксической ошибкой даёт «в файле нет тестов»
  (`guard.qualified_test_methods` → `{}`), не трейсбек — приемлемо.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Замечаний в итерации 1 нет; записей прошлых итераций нет.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_mandate.py -q -p no:cacheprovider` — 58 passed (AC-1…AC-7, AC-10).
- `python3 -m pytest tests/test_01m91e2c2jaw3xzk81f2xk1nay_answer_coverage.py -q -p no:cacheprovider` — 2 passed (AC-8, AC-9, настоящий git).
- `artel.py plank-run 01M91E2C2JAW3XZK81F2XK1NAY` — отказ «планки нет» (в refs/artifacts нет test_*.py; тесты задачи — долгоживущие в `tests/`).
- Попытка временной мутации подменой в памяти (`_within` без `::`, только первая ссылка ячейки, непрочитанный текст без предупреждения) отклонена правами шага; заявки сверены чтением: AC-2 `K::test`, AC-1 третий случай и AC-10 `text-unread` соответственно покраснели бы.
- Файлы требования 8 не гонялись (по PLAN — ~15 мин последовательно); CI коммита ea83348a зелёный (21 проверка), гейт исходов без находок.

## Предложения системе
- Шаг ревьювера: запуск `python3 <скрипт временной мутации>` вне рабочего каталога требует подтверждения, которого в шаге нет — приём «временная мутация» из review-checklist фактически недоступен без правки кода; стоит разрешить запуск скрипта из каталога документов задачи либо дать штатную команду пульта.
