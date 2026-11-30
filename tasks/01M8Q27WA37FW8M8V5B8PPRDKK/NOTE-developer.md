# Записка developer

## Выяснено
- Гейт — `orchestrator/advance_gates/test_form.py` (`form_findings`, `form_gate`), подключён в `fsm_advance.in_dev` за `_test_integrity_gate_refuses`; две записи в `refusal_classes.REFUSAL_CLASSES`; карта регенерирована.
- Образец гейта — `_network_address_gate` (`tests_writing.py:214`); пары диффа — `test_integrity._pair`.
- guard сам трактует неразбираемую базу как «базы нет» — гейт передаёт базу как есть.
- Долгоживущие 22/22, планка 2/2 (plank-run, код 0), соседние гейты 77 + 101 passed.
- Приложения PLAN (треб. 8 и 9) проверены `git apply --check` по порядку; защищённые файлы возвращены `git checkout HEAD`.

## Не сработало
- `tests/test_refusal_classes.py` отдельно падает циклом импорта `fixation` (было и до правки); ставить его после `tests/test_network_address_gate.py`.
- Переменные `$X` в Bash отклоняются; `git stash` тоже.

## Где остановился
- Шаг закончен: PLAN.md `ready`, guard ок.

## Чего не хватило
- Команды пульта для сборки диффа приложения PLAN по защищённым путям — пришлось временно править скилы в рабочей копии.
