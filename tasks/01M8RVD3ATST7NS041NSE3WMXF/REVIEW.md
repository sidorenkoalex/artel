---
task: 01M8RVD3ATST7NS041NSE3WMXF
type: review
author_role: reviewer
status: approved
iteration: 2
schema_version: 5
---

# REVIEW: amend-tests в общем файле модуля и флаг --accept-module-code (Т6а-2)

## Фаза A: план
- Таблица покрытия PLAN полна (требования 1–9 → шаги 1–3), шаги размера MR;
  итерация 2 дописала в PLAN правку R1-F1 и новый тест — совпадает с diff.
- «Влияние на систему» соответствует diff итерации 2: изменены только
  `orchestrator/amend.py` (3 строки вызова `_branch_traceability_errors`),
  новый `tests/test_amend_shared_traceability.py`, `docs/codebase-map.md`.
  Файлы «только чтение» и залоченные тесты задачи не тронуты.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | Без изменений с итерации 1. |
| 2 | OK | Без изменений с итерации 1. |
| 3 | OK | Без изменений с итерации 1. |
| 4 | OK | Без изменений с итерации 1. |
| 5 | OK | R1-F1 закрыт: `--from-branch` передаёт `review.trace` в `extra_sources` `_branch_traceability_errors` (`orchestrator/amend.py:1846-1849`) — тот же источник, что у формы из рабочей копии (`orchestrator/amend.py:1526`). Отказ для функции другой задачи сохраняется (в `review.trace` только функции задачи). |
| 6 | OK | Без изменений с итерации 1. |
| 7 | OK | Без изменений с итерации 1. |
| 8 | OK | `review is None` → `[]`, прежний путь. |
| 9 | OK | Подписи закрытых функций не менялись. |

## Замечания

Блокирующих и major нет.

- minor — tests/test_amend_shared_traceability.py:12-15 — новый тест
  импортирует песочницу и помощники из долгоживущего файла задачи
  (`tests/test_01m8rvd3atst7ns041nse3wmxf_amend_shared.py`); правка того
  файла через `amend-tests` может неявно сломать этот. Не требует правки:
  связка явная, падение будет громким (ImportError/красный тест).
- minor (перенесено из итерации 1, в реестр не заносится) — `_review_shared`
  опирается на закрытый `module_code._file_findings`; риск назван в PLAN.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | accepted | orchestrator/amend.py:1846-1849 | `--from-branch` не учитывал тексты функций задачи общего файла (`review.trace`) в трассируемости | ложный отказ «AC-n: нет теста» в `--from-branch` и в пути восстановления | accepted (reviewer, итерация 2): `review.trace` добавлен к `extra_sources`; тест `tests/test_amend_shared_traceability.py` (обе формы команды × обе формы лока) несёт заявку «Ловит мутацию», мутация проверена ревьювером — оба случая `--from-branch` краснеют |

## Вердикт
approved — R1-F1 исправлен и закрыт сторожем в `tests/`; новых blocker/major нет.

## Проверено исполнением
- `python3 -m pytest -p no:cacheprovider -q tests/test_amend_shared_traceability.py` — 4 passed (33 с).
- Временная мутация: в `orchestrator/amend.py:1848` снят `+ (review.trace if review else [])` — `test_criterion_covered_only_by_shared_task_function_passes[True-long]` и `[True-plank]` красные (2 failed, 2 passed — формы из рабочей копии зелёные, как и ожидается); код возвращён `git checkout`, `git status` чист.
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m8rvd3atst7ns041nse3wmxf_amend_shared.py -k "from_branch or traceability"` — 19 passed (все случаи `--from-branch` и трассируемости залоченного файла задачи, включая отказ по функции другой задачи).
- `python3 -m pytest -p no:cacheprovider -q tests/test_amend_long_lived.py` — 12 passed, 9 subtests passed.
- `python3 scripts/codebase_map.py` + `git diff -U0 docs/codebase-map.md` — расхождение только в `built_at_sha`; файл возвращён.
- Планки (`acceptance_tests/test_*.py`) у задачи нет — тесты задачи долгоживущие файлы `tests/` (см. итерацию 1); `plank-run` не гонялся.

## Предложения системе
- Сторож свойства «обе формы команды», добытый ревью, лёг в отдельный файл `tests/`, импортирующий песочницу из залоченного долгоживущего файла задачи — класс «незалоченный тест зависит от залоченного модуля»; аналитику стоит ставить критерий сразу на обе формы (см. итерацию 1).
