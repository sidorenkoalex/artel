# NOTE test_author

## Выяснено
- AC-1 — метод `test_ac1_aged_files_selects_old_plain_top_level_files` класса `PruneLogCandidatesTest(TmpRootTest)` в tests/test_prune.py; AC-2 — функция `test_ac2_backup_copy_is_0600_and_never_overwrites` в tests/test_projects_target_set.py (`projects` импортируется внутри теста — модульный код файла не трогался).
- AC-3..AC-6 — разовые файлы планки (`test_ac3_…`, `test_ac4_…`, `test_ac5_…`, `test_ac6_…`) на фикстурах `initialized_tmp_root`/`tmp_root`/`real_git`; каталоги для `cmd_prune` в AC-4 — только под `prune.temp_root()` песочницы.
- Строки отчёта, на которые опираются тесты: «временный каталог <имя>: оставлен — есть .git», «каталог .artel/runners/<имя>: <число> МиБ … вне политики пульта, не убирается», «права копии targets <имя>: … 0600», «<имя файла> … не удалён: <ошибка>»; имена старых файлов в плане.
- На базе: 14 тестов планки и 2 долгоживущих красные провалом `assert hasattr(...)`. Стаб реализации (prune/projects/config/sandbox) — все 16 зелёные, прежние тесты prune зелёные; 9 мутаций стаба (суффикс строкой, ссылка в temp_orphans/runners/aged_files/targets, порог 90 дней, «нечего убирать» подавлен, сбой молча, нет chmod) — каждая ловится. Стаб откатан (`git checkout` четырёх файлов), скрипты убраны task-rm.
- preflight: все проверки пройдены.

## Не сработало
- `ls`/`cat` в Bash не найдены в PATH роли, переменные shell (`$X`) запрещены — python-скрипты в каталоге документов + task-rm.

## Где остановился
Шаг завершён: планка и два долгоживущих теста готовы.

## Чего не хватило
- Карта кода (`scripts/codebase_map.py`) не регенерирована: правка docs/ вне права test_author, пульт откатил бы.
