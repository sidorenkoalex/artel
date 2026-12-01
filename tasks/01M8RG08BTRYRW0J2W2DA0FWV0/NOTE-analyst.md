# Записка analyst

## Выяснено
- Признак `_commit_not_found_in_origin` (orchestrator/ci.py:876) вызывают `verifying_status` (:1159) и `main_line_status` (:1818-1820). `branch_status` (:1330) его НЕ вызывает.
- `main_line_status`: `note` = `_main_line_note` → «CI main <ref[:8]> не подтверждён: <why>» (:1761-1764); why — «GitHub ещё не видит коммит <ref[:8]> (…)» (:1823) или «статус CI коммита <commit[:8]> неизвестен: <reason>» (:1827).
- `tests/test_ci_status.py::CommitNotFoundInOriginTest` зовёт закрытое имя — его нельзя убирать (AC-3); поверхность — публичное `ci.commit_not_found_in_origin`.

## Не сработало
- Визит 2: в AC-2 тексты note main_line_status были даны без префикса «CI main … не подтверждён: » — аудит fail.

## Где остановился
- Возврат аудита 1 закрыт: AC-2 пункт main_line_status — полный note с префиксом (403: равенство; 422: начинается с префикса + «GitHub ещё не видит коммит»). status: ready, guard ок.

## Чего не хватило
- Не проверил построение note до конца функции в прошлом визите — `_main_line_note` в конце main_line_status.
