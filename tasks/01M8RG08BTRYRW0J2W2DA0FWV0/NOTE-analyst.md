# Записка analyst

## Выяснено
- Признак `_commit_not_found_in_origin` (orchestrator/ci.py:876) вызывают только `verifying_status` (:1159) и `main_line_status` (:1820). `branch_status` (:1330) его НЕ вызывает — на любом отказе check-runs без Actions даёт «статус CI коммита <sha> неизвестен: <причина>». ТЗ AC-2 про branch_status на настоящем 422 «голова не в origin, как сейчас» прочитан как «нынешний исход без изменений» — отмечено в SPEC («Материалы», «Не входит»).
- `tests/test_ci_status.py::CommitNotFoundInOriginTest` (стр. 466-478) зовёт закрытое имя — его нельзя убирать (AC-3); поверхность — публичное `ci.commit_not_found_in_origin`, закрытое остаётся с тем же поведением.
- Бюджет 25 вместо «Рамки $20» ТЗ — пол калибровки `BUDGET_CALIBRATION_FLOOR_USD`.

## Не сработало
- —

## Где остановился
- SPEC.md написан, status: ready, guard ок.

## Чего не хватило
- ТЗ называет `branch_status` вызывающим признак — пришлось сверять код; карта не говорит, кто зовёт закрытую функцию.
