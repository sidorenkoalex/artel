# Записка spec_auditor 01M8RJA4KVBFVN2KKTYK71ZBM3

## Выяснено
- Третий визит аудита: SPEC aa5b98c1… (после решения Оператора №2, К1). К1 снят: обёртка гейта, одна запись журнала каркасом, без совета advance — сверено с _base.py:34-37, test_form.py:77-78/63-64, tests_writing.py:231-232/257-258 (HEAD 86a1d95).
- set_state(escalated) не пишет escalated_from (store.py:1274-1344) → approve возвращает в in_dev (fsm.py:1877). Печать set_state — только «-> escalated (detail)».
- Новое К3: AC-4 «гейт … (подменой)» — точка подмены не названа; fsm_merge_gate смешивает `from … import` (:38) и импорт модуля (:37) → тест может навязать устройство. Те же случаи достижимы подменой gitcmd.show (форма читает базу, адреса — только голову).
- origin/main (74e45265) ушёл вперёд: tests_writing.py сдвинулся на +2 строки; fsm_merge_gate.py не менялся.
- tests/test_long_lived_transitions.py (merge_gate_body, не подменяет новую проверку) — зелёный с внедрённой проверкой (опыт в памяти через python -c, 10 passed).
- Мандата ANSWER-n всё ещё нет (К2).

## Не сработало
- pytest.main из python -c без sys.argv=['pytest',…] — сторож роли отказывает; -n (xdist) — воркеры без подмены, падают.

- Прогон с внедрённой проверкой по 10 файлам, зовущим тело гейта мержа: 208 passed, 1 failed (test_artifact_ref_sync.py:245 — артефакт места внедрения до _protected_path_diff_gate, при месте требования 2 не задет).

## Где остановился
- SPEC-AUDIT.md сдан: verdict concerns (К2 — мандата нет; К3 — точка подмены гейтов в AC-4), status ready, spec_sha aa5b98c1…, guard ок. Работа закончена.

## Чего не хватило
- —
