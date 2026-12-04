# NOTE reviewer — итерация 1

## Выяснено
- Вердикт approved, реестр пуст. Тесты задачи 61 зелёный; plank-run 4 passed; invariants+suite_lock+merge_closing 109 passed.
- `MergeSandbox` файла закрытия — свой класс (merge_closing.py:231), подмена в main_ci его не накрывает.
- Действие входа в приёмку `state -> acceptance` совпадает с форматом журнала переходов (brief.py:1533).
- Сжатие/перебазирование ветки — на in_dev -> verifying (pull.prepare_branch), подтяжка на приёмке — git merge: отметку не снимает.

## Не сработало
- `pytest -n 8` в шаге — «node down» воркеров xdist; прогон с `-p no:xdist` работает.

## Где остановился
- REVIEW.md записан, шаг завершён.

## Чего не хватило
- Хвост `_plank_sources` (семантика has_files при долгоживущих) — пришлось читать fsm_autogate.py:183–193.
