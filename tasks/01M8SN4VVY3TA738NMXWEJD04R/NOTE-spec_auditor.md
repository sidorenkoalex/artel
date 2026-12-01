# Записка spec_auditor

## Выяснено
- Аудит второй редакции SPEC (sha cc887170…): номера строк notes.py все верны (`_sent_line` :1642, пакет :1754, флаш конфигурации :1837-1846, `_attempt` :1563-1572, `_run` :1849, удержание :1885, `--apply` :1995, doc-commit :2144).
- Решение Оператора 1 внесено в AC-4 (исходы (а) отказ push, (б) SystemExit), решение 2 — budget_usd 25.
- Существующих тестов, которые сломаются, нет: точный подсчёт строк — только batch_flush :641-655 (doc-путь `docs/**`, не конфигурация); флаш конфигурации batch_flush :538-551 проверяет коммиты/push, не вывод.
- Клон песочницы (`clone_artel_from_origin` → `workspace.ensure_clone`) получает `core.hooksPath` = `<ROOT>/scripts/git-hooks` (workspace.py:217): хук в `.git/hooks/` не сработает; прецедент — свой core.hooksPath (batch_flush :195-201).
- Карта: CI свежести карты — только на main (ci.yml:336), зона карты не нужна.

## Вердикт
pass (наблюдения без отклонений).

## Где остановился
SPEC-AUDIT.md написан, status: ready; guard прогнан.

## Чего не хватило
Где у клона note хуки (core.hooksPath ставит ensure_clone) — искал по workspace.py.
