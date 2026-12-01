# Записка analyst

## Выяснено
- Признак `_commit_not_found_in_origin` (orchestrator/ci.py:876) вызывают `verifying_status` (:1159) и `main_line_status` (:1818-1820). `branch_status` (:1330) его НЕ вызывает — на отказе check-runs даёт «статус CI коммита <sha[:8]> неизвестен: <причина>» (:1355); решение Оператора 3 подтвердило это толкование.
- `main_line_status`: на ложном признаке (pending is None) — `MAIN_RUNNING`, note «GitHub ещё не видит коммит <ref[:8]> (…)»; без признака — `MAIN_UNKNOWN`, note «статус CI коммита <commit[:8]> неизвестен: <reason>».
- `tests/test_ci_status.py::CommitNotFoundInOriginTest` зовёт закрытое имя — его нельзя убирать (AC-3); поверхность — публичное `ci.commit_not_found_in_origin`.
- Бюджет 25 вместо «Рамки $20» ТЗ — пол калибровки.

## Не сработало
- —

## Где остановился
- Возврат с гейта (решения 1–3) закрыт: AC-1 дополнен входами левой границы (`XHTTP 422`, `_HTTP 422`, `1HTTP 422`), AC-2 — пунктом про `main_line_status` и коротким sha. status: ready, guard ок.

## Чего не хватило
- Карта не говорит, кто зовёт закрытую функцию — сверял grep'ом по ci.py.
