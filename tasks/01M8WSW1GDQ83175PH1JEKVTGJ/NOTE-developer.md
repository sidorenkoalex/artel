# Записка developer

## Выяснено
- Профиль S: до 44 (= BASE_RUNS_S), после 29 (L=33). Таблица по этапам — в PLAN.md.
- Реализация: orchestrator/docs_batch.py; artifact_branch.read_files/_read_files/_cat_paths, write_commit → _stage_index (ls-tree -z + один update-index -z --index-info; сбой ls-tree → _stage_by_files = прежний код); acceptance.materialize_from_branch через read_files при разрешённой ревизии; store.record_fixation: артефакты= = sha.
- `--index-info` на `..` — код 0 со stderr: отказ по непустому stderr обязателен; конфликт файл/каталог `--index-info` сам не ловит — проверка file_dir_conflicts до запуска.
- Мандатный тест test_checker_refuses_unreadable_source_file: модульный код не трогать, поэтому ответ подмены — mock.Mock(returncode=1, stdout=b"", stderr=b""), без import subprocess.
- plank-run: 124 passed; затронутые модули — 196 + 141 passed. Карта регенерирована.

## Не сработало
- `cat`/`ls` в Bash недоступны, `find` после `cd` — отказ; `-n 4` (xdist) роняет воркеры — гонять без -n.

## Где остановился
- Шаг завершён: PLAN.md status: ready, guard ок. Код не закоммичен (коммитит пульт).

## Чего не хватило
- Команды пульта для профиля запусков git на сценарии — снимал временным pytest-файлом.
