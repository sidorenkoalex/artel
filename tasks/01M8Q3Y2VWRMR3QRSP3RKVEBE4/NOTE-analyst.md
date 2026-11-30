# Записка analyst — 01M8Q3Y2VWRMR3QRSP3RKVEBE4

## Выяснено
- ТЗ полное (факты со строками, 9 требований, 8 AC, зоны, «не входит») — пишется SPEC, без QUESTIONS.
- Перечень файлов: `scripts/guard.py:5265` (имя), `:5324-5345` (render/parse); чтение — `orchestrator/advance_gates/acceptance.py:56-89` (`long_lived_manifest`), узел сверки `:92-150`, ветка `if digests:` `:119`.
- `docs/adr/` защищён (`orchestrator/config.py:861-867`) — строка 0030 README только приложением PLAN, в zones не внесена.
- Сигналы деления: файлов зоны ≥5 и механизм инварианта 27 — дано обоснование монолита (выход, сверка и amend-tests атомарны).
- Имена поверхностей, введённые SPEC: `guard.long_lived_function_digests`, `guard.render_long_lived_functions_manifest`, `guard.parse_long_lived_functions_manifest`, `guard.LONG_LIVED_FUNCTIONS_MANIFEST_NAME`, `acceptance.long_lived_functions_manifest` (три ответа: dict/(None,"")/(None,причина)).

## Не сработало
- `ls` в Bash недоступен (command not found) — пользоваться Read/grep.

## Где остановился
- SPEC.md написан (status: ready, budget_usd 45, 8 AC), `scripts/guard.py` — «ок».
- Первый прогон guard отказал: `docs/adr/README.md` не классифицирован — путь приложения назван в разделе «Материалы» (проверяемые разделы: Контекст/Требования/Критерии; объявляющие: Не входит/Материалы, `scripts/guard.py:6600-6601`).

## Чего не хватило
- Правило, вносить ли путь приложения PLAN (защищённый) в `zones:` — в скиле прямо не сказано; решено не вносить.
