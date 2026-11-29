## Выяснено
- Diff — только `orchestrator/acceptance.py` (init=True в `_compose_override`, версия правила «3: … +init»). Соответствует SPEC 1–4.
- Тесты задачи + ядра compose: 138 passed. Мутация «setdefault init» ловится AC-2 (3 красных).
- Карта свежа (только built_at_sha). Планки acceptance_tests нет — plank-run отказывает «планки нет».

## Не сработало
- plank-run: нет файлов планки (ожидаемо, критерии в tests/).

## Где остановился
REVIEW.md iteration 1 — approved, реестр пуст.

## Чего не хватило
Ничего существенного.
