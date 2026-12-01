# NOTE-reviewer (итерация 1)

## Выяснено
- Тесты задачи зелёные: amend_shared 39 passed (249 с), normalize_dump + тесты Т6а-1 (module_code_gate, outside_digest) 89 passed; соседние amend-тесты 64 passed.
- Нормализация сверена на корпусе репозитория (1058 файлов): normalize(dump 3.13) == dump, normalize(dump show_empty=True) == dump.
- Временные мутации (needs_flag=False; снят вызов _refuse_dirty_shared) — соответствующие тесты краснеют, код возвращён.
- Карта кодовой базы свежа (расхождение только built_at_sha).
- ДЕФЕКТ (major, R1-F1): `--from-branch` не передаёт `review.trace` в `_branch_traceability_errors` (orchestrator/amend.py:1844-1846). Зонд: лок plank, SPEC с AC-1/AC-2, AC-2 покрыт только добавленной функцией общего файла — форма из рабочей копии проходит, `--from-branch` отказывает «AC-2: нет теста». Зонд удалён task-rm.

## Не сработало
- plank-run: планки нет (тесты задачи — долгоживущие файлы tests/), гонял pytest по файлам.
- uv python find 3.11/3.12 — требует подтверждения; кросс-версию проверял через show_empty=True на 3.13.

## Где остановился
- REVIEW.md итерации 1 записан: changes_requested, R1-F1 major.

## Чего не хватило
- Где from-branch считает трассируемость: `_branch_traceability_errors` (amend.py:1679) с extra_sources только из долгоживущих файлов.
