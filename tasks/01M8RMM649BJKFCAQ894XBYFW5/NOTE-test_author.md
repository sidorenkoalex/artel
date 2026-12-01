# Записка test_author

## Выяснено
- Все AC — свойства кода: планка целиком долгоживущая, в acceptance_tests/ файлов нет. Файлы в tests/ рабочей копии:
  - tests/test_01m8rmm649bjkfcaq894xbyfw5_module_test_files.py (small): AC-6 guard.module_test_files;
  - tests/test_01m8rmm649bjkfcaq894xbyfw5_targets_texts.py (medium): AC-1, AC-3, AC-5 (автогейт, пометка с отступом), AC-6 (request_file_refusal, cmd_plank_run);
  - tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py (large, пульт сам запускает pytest): AC-2, AC-4, AC-5 (повторы).
- Стенд — FunctionsSandbox из tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py (lock(files, functions)).
- Автогейт: box.advance() из review, подменены только публичные gates.policy, fsm.guard_refuses, config.CANARY_SKIP_FULL_SUITE.
- AC-4: подтяжка через настоящий fsm.cmd_advance без патча закрытых гейтов: PLAN, зоны в строке задачи, ветка запушена в origin.
- AC-5, повторы: S с функцией модуля и классом лежит в базе (main), иначе гейт формы тестов (ADR-0027, смешение стилей) отклоняет in_dev.
- CriterionFile: новое поле тест ищет как последнее в dataclasses.fields (имя не задано SPEC).
- Тесты проверены временным стабом реализации: все 29 зелёные; стаб снят (git checkout), рабочая копия — только 3 новых файла. preflight: все проверки пройдены.

## Не сработало
- В шелле нет ls/cat (PATH урезан) — читать через Read, git ls-files; правки скриптом — python3 heredoc.
- Первая проверка детали повтора по всему выводу ловила строку отчёта о времени («<узел> — время не измерено») — проверка теперь по детали записи «state -> escalated».

## Где остановился
- Шаг закончен: три файла, preflight пройден.

## Чего не хватило
- Как вести переход из review с настоящим автогейтом без патча закрытых имён (в песочнице такого помощника нет) — собрал из публичных подмен.
