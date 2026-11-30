# Записка spec_auditor (визит по SPEC 41e4ddbf, третий круг)

## Выяснено
- Номера строк SPEC по main 4a90f245 сходятся; origin/main теперь b251f901: acceptance.py сдвинут на +6 после :90 (секреты в _pytest_env), project_checks.py compose_record_checks всё ещё :768.
- Решения гейта №1.1–1.10 и №2.1–2.5 перенесены в SPEC полностью.
- Опыт ls-files --error-unmatch (временный каталог, python subprocess): отслеживаемый 0, .gitignore 1, нет файла 1, каталог 0, глоб `deploy/*.env` 0, удалённый отслеживаемый 0, вне репо 128.
- Отклонение 1: дерево с приложениями PLAN (appendix_tree._checked_out + git apply без --index, :133 _carry_uncommitted) — новый защищённый файл, добавленный приложением, в дереве прогона неотслеживаемый → требование 9 откажет законный путь; SPEC это состояние не называет.
- Отклонение 2: шаблон/compose_file — символьная ссылка под no_paths на незащищённый файл: env_file сверяется по realpath, поля записи — нет.
- Мелкое: pathspec-глоб в ls-files; ключ `format` у env_file (иная форма?).
- Существующие тесты не ломаются: fake docker отвечает на любой config; часы — сдвигом; профили стендов — через with_tools (project заполнен).

## Не сработало
- Составные shell-команды с $() / for — песочница отклоняет; работает python3 -c и git show/grep.

## Где остановился
- SPEC-AUDIT.md: verdict concerns, status ready.

## Чего не хватило
- Где строится дерево мержа внешнего проекта и накладываются ли там приложения без --index (смотрел appendix_tree.py:150-200).
