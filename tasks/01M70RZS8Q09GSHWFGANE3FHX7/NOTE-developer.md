# Записка developer — 01M70RZS8Q09GSHWFGANE3FHX7

## Выяснено
- Реализация: config.path_mask_matches (перенос из project_profile), any_dir_mask_name,
  ветвление is_protected_path; project_profile.mask_matches — обёртка;
  targets._no_paths_mask_error в check (только name != DEFAULT_TARGET).
- Малый долгоживущий файл: 95 passed.

## Не сработало
- `pytest -n 8` в шаге роли: воркеры xdist падают «node down» — гонять без -n.
- tests/test_targets.py не существует.

## Где остановился
Готово, PLAN ready. Затронутые тесты (zone_gate + 13 файлов-соседей по
is_protected_*/mask_matches): 168 passed, 222 subtests, 16:48 последовательно.
Карта регенерирована, guard на PLAN — ок.

## Чего не хватило
—
