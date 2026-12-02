# Записка spec_auditor

## Выяснено
- Третий круг (spec_sha 078a8f72…): SPEC-AUDIT.md — verdict pass, status ready.
- Прошлые замечания сняты решением гейта №2 (перенос двойного превышения в AC-3; позиция строки только на внешнем проекте).
- `_list_tree` (orchestrator/reference_cache.py:345) принимает deadline (monotonic), не срок — `source_volume` должен передать monotonic()+CORE_REFERENCE_GIT_TIMEOUT_SEC.
- Запись артели песочницы (tests/sandbox.py:1157) без `core_reference` → существующие тесты all_checks строку не увидят; AC-2 должен сам писать targets.yaml песочницы с полем core_reference.
- 2000*0.85 == 1700.0 в float; (1072, 25165823) печатается «75.0 %» при уровне ok — формат ТЗ.

## Не сработало
- `ls`, `$VAR`, `awk` в bash отклоняются/просят подтверждения — `git ls-files`, grep, Read.

## Где остановился
- Шаг завершён; guard ок.

## Чего не хватило
- Ничего существенного.
