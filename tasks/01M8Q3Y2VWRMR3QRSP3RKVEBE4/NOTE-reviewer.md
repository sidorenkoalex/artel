# Записка ревьювера, итерация 1

## Выяснено
- Три файла задачи зелёные: function_digests 20/20, manifest_boundaries 19/19 (~2 мин), amend_functions 16/16 (~2 мин).
- plank-run: планки test_*.py нет (все AC в долгоживущих файлах tests/).
- Приложение PLAN к docs/adr/README.md: `git apply --check` проходит.
- Карта docs/codebase-map.md свежа (сверка render() без записи файла, без строки built_at_sha).
- Дефект: `_FUNCTIONS_MANIFEST_LINE` (scripts/guard.py) требует `[A-Za-z_]` в начале имени, а `long_lived_function_digests` пишет любое имя Python — класс `Проверка` даёт перечень, который сам пульт не разбирает (проверено python3 -c). Замечание R1-F1 major.

## Не сработало
- `ls` в песочнице шага недоступен (command not found).

## Где остановился
- REVIEW.md написан, вердикт changes_requested (R1-F1).

## Чего не хватило
- Ничего существенного.
