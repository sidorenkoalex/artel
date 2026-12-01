# Записка developer

## Выяснено
- Правка: `orchestrator/ci.py` — `_HTTP_422_RE = \bHTTP 422\b`, публичная `commit_not_found_in_origin`, алиас `_commit_not_found_in_origin`; вызовы в `verifying_status`/`main_line_status` на публичное имя. Карта регенерирована.
- Долгоживущий файл задачи 23 passed, tests/test_ci_status.py 77 passed, plank-run 14 passed.

## Не сработало
- `sed -i` в шаге требует подтверждения — правки через Edit.

## Где остановился
- PLAN.md status: ready; код не закоммичен (коммитит пульт).

## Чего не хватило
- Ничего.
