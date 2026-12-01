# Записка developer

## Выяснено
- Реализация в orchestrator/notes.py: `_sent_line`→`sent_line`; печать в `_run`
  для видов заметок (не doc-commit/apply) после успешного `_commit_and_push`;
  печать `sent_line(request, request["path"], sha)` в `_flush_pending` после
  успешного `_attempt`. Карта перегенерирована.
- Тесты задачи + notes/batch_flush/doc_commit — 236 passed; прочие файлы с
  cmd_note — 88 passed.

## Не сработало
- `pytest -n 4` в шаге роли: все воркеры «node down» — гонял без -n.

## Где остановился
Готово, PLAN.md status: ready.

## Чего не хватило
Ничего существенного: записка test_author сразу назвала места правки.
