# Записка analyst — 01M8MJWNEHMJXQ8GK74QWF2NDB

## Выяснено
- `_cmd_kill` (orchestrator/cleanup.py:621-689): при нетерминальном состоянии и несдвинутой голове зовёт `_refuse_unsynced_docs` (:716) → `artifact_branch.origin_sync_refusal` (artifact_branch.py:619; уже одна отправка за вызов) → `sys.exit`.
- Переход в `killed` идёт через `store.set_state` (store.py:1262): при `drift is None` пишет коммит паспорта (`_append_passport_line` → `artifact_branch.append_passport_line`, коммит + отправка) и `record_fixation`. Значит, даже без коммита закрытия `kill` сдвинет ссылку на коммит паспорта и сделает вторую отправку — противоречит требованию 2 ТЗ / AC-1 («локальная ссылка равна прежней голове») и «не больше одной отправки». `store.py` вне зон ТЗ. Тест `test_synced_ref_kills_with_a_closing_commit_in_origin` (tests/test_artifact_ref_sync.py:282) подтверждает: паспорт + закрытие.
- `check_artifact_ref_sync` (doctor/artifact_branches.py:210): закрытая задача без записи о коммите закрытия не сверяется вовсе (ни live, ни closed) — для требования 4 нужен новый признак (например, запись журнала нового действия).
- Мандат на правку тестов машинно читается только строкой «Ослабление тестов разрешено:» (advance_gates/mandate.py:38) в ANSWER/решении гейта; текст ТЗ мандатом не является. Правка трёх методов меняет вид утверждения (`assertIn("SystemExit")` → `assertNotIn`), в «Меняемое поведение» не оформляется.

## Где остановился
- Написан QUESTIONS.md (2 вопроса: паспорт/store.py вне зон; канал мандата на три метода). SPEC.md не писался.

## Чего не хватило
- Что `set_state` сам пишет паспорт в ссылку документов — в ТЗ не учтено; нашлось только чтением store.py:1293-1313.
