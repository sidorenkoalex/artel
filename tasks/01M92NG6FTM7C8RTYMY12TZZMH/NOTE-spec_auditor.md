# Записка spec_auditor (SPEC sha 45722c3d)

## Выяснено
- Вердикт fail, SPEC-AUDIT.md готов (status: ready), guard ок.
- В1: `zone_lock.cmd_zone_release('T001', None)` на базе даёт TypeError (опыт). Гейт tests_writing (`_check_failure_kind`, advance_gates/tests_writing.py:1094) засчитывает только провал проверки; failure_errors артели — [AssertionError, Failed: DID NOT RAISE] (targets.yaml:70). Значит, AC-4 в форме SPEC гейт отклонит.
- В2: для AC-2/5/6/7 `guard.ci_marker_wording_ok` возвращает False: нет ключевых слов `scripts/guard.py:574`. Для AC-5–7 (их держат функции, которые правит разработчик) остаются только manual/skip, а они выключают автогейт (fsm_autogate.py:443-452).
- В3: `record_calls` в tests/test_artel.py записывает (args, kwargs), поэтому AC-3 навязывает позиционную передачу reason.
- В5: `_approve_reason_indices` берёт `rest.index` (первое вхождение). Если новые ключи добавить в этот кортеж как есть, сломается случай «ключ как значение другого ключа + sha после».
- Утверждение «Материалы» п.1 (method_literal_keys, assertion_changes) проверено опытом и верно.

## Где остановился
- Шаг завершён.

## Чего не хватило
- Правила трассируемости критерия, который держит правка разработчиком (guard.traceability_errors_from_content:3542, ci_marker_wording_ok:577). Искал дольше всего.
