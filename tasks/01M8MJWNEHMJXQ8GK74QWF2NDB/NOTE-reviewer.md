# NOTE-reviewer (итерация 1)

## Выяснено
- Diff прочитан: cleanup._unsynced_docs/_report_unsynced_docs/_skip_closing_unsynced, store.unsynced_kill_refusal + docs_unsynced, doctor _unsynced_killed/_fix_unsynced_killed_ref. Хелперы (ref_head, task_repo, remote_ref_state, push без force, snapshot._closing_failed) существуют и используются по контракту.
- «коммит закрытия не записан» + _closing_failed — тот же шаблон, что в snapshot.commit_closing.
- Три мандатных метода под прежними именами; в test_ac9 части doctor/merge gate не тронуты.

## Не сработало
-

## Где остановился
- Готово: REVIEW.md итерации 1 — approved, реестр пуст. Тесты задачи и смежные — 157 passed; планка — 5 passed; карта свежа (отличие только built_at_sha).
- Наблюдение без записи: при отсутствии локальной ссылки вывод kill советует doctor --fix, а нужен docs --fetch-all.

## Чего не хватило
-
