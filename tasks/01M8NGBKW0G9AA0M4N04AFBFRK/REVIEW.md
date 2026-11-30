---
task: 01M8NGBKW0G9AA0M4N04AFBFRK
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Два нестабильных теста: постоянный вариант параметризации и префикс id после заведения родителя

## Фаза A: план
- Таблица покрытия полна (требования 1–5 → шаг 1); один шаг размера MR оправдан — правка двух методов.
- Подход в рамках мандата ANSWER-1, код `orchestrator/` не тронут; «Влияние на систему» совпадает с диффом (два метода + строка `built_at_sha` карты), путь отката — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `tests/test_acceptance_pycache_guards.py:185` — `str(10 ** 11)`; `--collect-only` даёт id `[100000000000]`, от часов не зависит |
| 2 | OK | `:197-201` — `assert int(content) > time.time()` над самим параметром `content` (решение 2), только для числового варианта; AC-5 планки зелёный |
| 3 | OK | `tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_division_finish.py:483-486` — `make_parent` до `unique_prefix`, деление `divide_parent` (`:677`); `divide`/`unique_prefix` не тронуты. `divide_parent` равнозначен `divide` для этого вызова (`spec_kwargs`/`frames` в тесте не передавались) |
| 4 | OK | `stand.rng.choice([dependency, unique_prefix(...)])` сохранён, порядок потребления зерна прежний (randint в `unique_prefix`, затем choice, затем `titles`) |
| 5 | OK | Утверждения, докстринги и «Ловит мутацию» обоих методов не изменены; прочие методы и код вне `tests/` не тронуты (дифф — 2 хунка + карта) |

## Замечания

Нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved. Смена варианта параметризации, отмеченная гейтом неослабления, покрыта мандатом ANSWER-1 и матрицей неослабления; условия матрицы (AC-2, AC-3, AC-4, AC-5) подтверждены прогоном планки. Расхождение карты — только строка `built_at_sha`, не дефект.

## Проверено исполнением
- `artel.py plank-run 01M8NGBKW0G9AA0M4N04AFBFRK` — 9 passed in 33.58s, код выхода 0 (AC-1…AC-6, в т.ч. мутации `age < 0`, подмена генератора id, сырой префикс, подмена часов).
- `python3 -m pytest -q -p no:cacheprovider tests/test_acceptance_pycache_guards.py tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_division_finish.py` — 33 passed.
- `pytest --collect-only -q tests/test_acceptance_pycache_guards.py` — варианты `[не число]` и `[100000000000]`, постоянные.
- `git diff 125167d37...HEAD -- docs/codebase-map.md` — меняется только `built_at_sha`.

## Предложения системе
