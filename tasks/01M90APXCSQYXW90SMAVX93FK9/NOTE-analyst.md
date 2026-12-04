# Записка analyst — 01M90APXCSQYXW90SMAVX93FK9

## Выяснено
- Шаг 3 (второй возврат со spec_gate, решения 1–4 по SPEC-AUDIT concerns круга 2) — все внесены в SPEC.
- Решение 1: AC-5 — `store.db` подменён шпионом (config.DB при импорте, config.py:14; store.py:404); проверка «нет файлов в tmp_path» убрана.
- Решение 2: AC-1 — входы «CLAUDE.md\x» и «templates\PLAN.md». Опыт: «CLAUDE.md\x» защищён и каноничен для PurePosixPath (ловит только запрет `\`); «templates\PLAN.md» не защищён — отказ и так, вход дополнительный.
- Решение 3: общий абзац стенда AC-9–AC-20 (real_git tests/fixtures.py:79, clone_artel_from_origin из tests/sandbox.py, как apply_box tests/test_notes_module.py:216; утверждение путей под временным каталогом).
- Решение 4: треб. 7(а) — `--from` = корень рабочего дерева (`rev-parse --show-toplevel` после realpath); AC-17 — сценарий подкаталога.

## Не сработало
- Составные bash-команды (`D=…; ls …`) требуют подтверждения — по одной команде.

## Где остановился
- SPEC.md: status ready, 20 AC, budget_usd 80, guard ок.

## Чего не хватило
- —
