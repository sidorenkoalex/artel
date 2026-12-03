## Выяснено
- Итерация 2: R1-F1 закрыт (accepted). `_reported_component` требует `PROFILE_PRESENT`; непрочитанный профиль даёт прежний отказ «не прочитан». Вердикт approved.
- 15 passed (tests/test_mutation_run_profile.py + файл задачи); мутация в памяти (условие снято) → profile_refusal '' вместо отказа, тест её ловит.
- Карта свежа (разница только built_at_sha).
- Дубль: test_read_component_profile_with_own_runner_refuses ≈ AC-3 runner_pytest_own — записан наблюдением, не замечанием.

## Не сработало
- pytest.main внутри `python3 -` сторож считает полным прогоном; мутацию проверял прямым вызовом profile_refusal.
- Правка файла через cp/heredoc в одной команде требует подтверждения — мутацию делал подменой в памяти.

## Где остановился
- REVIEW.md итерации 2 записан, status approved.

## Чего не хватило
- Правила, как быть с minor-замечанием при гейте реестра «все accepted».
