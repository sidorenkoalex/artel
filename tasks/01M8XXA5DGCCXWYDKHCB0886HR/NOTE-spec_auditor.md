# Записка spec_auditor

## Выяснено
- Аудит второй редакции SPEC (sha 818a7eb…) сдан: verdict pass, status ready, guard ок.
- Все три решения гейта SPEC перенесены (AC-2 равенство classname, AC-3 держатель holder.resolve(), адреса :624/:689).
- Опыт (macOS, /private/tmp + ссылка): с pytest.ini в корне, абсолютный каталог-планка + `tests/test_x.py::test_a` — по ссылке `classname=""`, по настоящему пути `tests.test_x`. `shutil.rmtree(ссылка, ignore_errors=True)` ничего не удаляет — AC-3 красный на базе.
- Существующие тесты suite_tree не ломаются (mkdtemp держателя не подменяют, readonly_db сравнивает через realpath).

## Не сработало
- Bash с `$?`/`$VAR` отклоняется (simple_expansion) — использовать `&& echo OK`.

## Где остановился
- Готово.

## Чего не хватило
- Ничего существенного.
