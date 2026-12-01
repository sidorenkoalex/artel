# Записка test_author

## Выяснено
- `ci.verifying_status`/`branch_status`/`main_line_status` при repo=None не трогают диск: `_project_context(None)` → (None, ""). Подмена публичных `ci.gh`, `ci.head_sha`, `ci.first_parent_line` даёт малый тест без git.
- Четыре файла AC-3 вместе идут ~5.5 мин — в планку прогон не влезает (таймаут 120 с); их зелень держит полный набор пульта, планка проверяет только «не изменены» через `changed_paths()`.
- Стаб `commit_not_found_in_origin = re.search(r"\bHTTP 422\b", why)` + закрытое имя как ссылка на него: все 23 долгоживущих и 14 тестов планки зелёные. Стаб снят, `ci.py` не изменён.

## Не сработало
- Малый долгоживущий файл не может импортировать `subprocess` (guard размера) — ответ подменённого `gh` сделан `SimpleNamespace`.

## Где остановился
- Готово: tests/test_01m8rg08btryrw0j2w2da0fwv0_http422.py (AC-1 публичное имя, AC-2), acceptance_tests/test_ac1_private_alias.py (закрытое имя, разовый), test_ac3_existing_tests_untouched.py (разовый). preflight пройден.
- docs/codebase-map.md не регенерировал: test_author правит только свои новые файлы tests/ — карту освежит разработчик.

## Чего не хватило
- Ничего существенного.
