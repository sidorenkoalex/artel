## Выяснено
- Круг 2 (возврат аудита 1 из 2). SPEC переписан, guard ок, status: ready, budget 45, 9 AC.
- В1: AC-4 — первая проверка по `inspect.signature(cmd_zone_release).parameters` («reason»): на базе прямой вызов с 2 аргументами даёт TypeError, а гейт tests_writing засчитывает только провал проверки (targets.yaml failure_errors).
- В2: AC-5–7 перефразированы с «существующий тест tests/…» → `guard.ci_marker_wording_ok` True (проверено), автору тестов — пометка `ci` (автогейт её не выключает, в отличие от manual/skip).
- В3: AC-3 — подмена функцией `(task_id, reason=None)`, сравнение значений; AC-1/2 — сравнение по `inspect.signature(fsm.cmd_approve).bind`.
- В5: AC-1 случаи 3–4: `--accept-red --accept-audit-fail <H>` и `--accept-red --no-answer <H>` → sha H, значение ключа None.
- В4/В6 исправлены; Р1 и О1 вынесены в раздел «Решения Оператору на гейте SPEC»; мандат поимённо (helper-правки названы через вызывающие функции; test_ac8 — в классе AdviceAfterMarkedEscalationTest; interrupted_wait зовут test_ac1/ac2/ac7).

## Не сработало
- python heredoc с большим текстом в Bash — «Parser aborted»; переписал файл через Write.
- `$?`/`$D` в команде Bash отклоняются («simple_expansion»).

## Где остановился
- Шаг завершён.

## Чего не хватило
- Как рубеж неослабления называет правку помощника (test_integrity `_helper_callers` → вызывающие функции) — искал дольше всего.
