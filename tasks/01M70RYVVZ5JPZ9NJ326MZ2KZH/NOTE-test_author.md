# Записка test_author

## Выяснено
- Все AC — свойства кода, планка acceptance_tests/ пуста; два долгоживущих файла:
  - tests/test_01m70ryvvz5jpz9nj326mz2kzh_suite_base_decision.py (малый): AC-2 (8 случаев
    parametrize над `orphans.live_suite_run_in(path, cleanup)`), AC-4 (3 случая над
    `hung_test_watchdog.process_cwd(pid, executable)`), AC-5 (`doctor.check_hung_test_runs`).
  - tests/test_01m70ryvvz5jpz9nj326mz2kzh_doctor_fix_suite_base.py (большой, фикстура real_git):
    AC-1 (а/б через parametrize lsof_exit None/1), AC-3 и третий случай AC-3 (мёртвый pid —
    сирота удалена, без предупреждения) по указанию на гейте п.3.
- guard (scripts/guard.py:4376-4383, 4444) запрещает долгоживущему файлу patch закрытых имён
  (`doctor._process_cwd`, `_auto_ack_gone`) и чтение `doctor._x`. Поэтому cwd задаётся
  публичными подменами: `doctor.subprocess.run` (ответ lsof), `os.readlink` (отказ только для
  /proc/<pid>/cwd), `orphans.SYSTEM_LSOF`; алерты — подмена `doctor.alerts`. Указание п.1
  (канал фасада `doctor._process_cwd`) буквально в долгоживущем файле не выполнить; цель
  (подмена доходит до уборки) держится, потому что subprocess.run зовёт сам `_process_cwd`.
- Малый файл не может импортировать subprocess (размер): CompletedProcess — через doctor.subprocess.
- AC-1 PATH: каталоги PATH, где лежит lsof, выкинуты (а не замена PATH целиком: git роли —
  обёртка role_bin/git, симлинк на неё ломается).
- Предупреждение AC-1 тест ищет в ОДНОЙ строке stdout: pid, str(run_path) (или resolve),
  «каталог процесса не узнан», `не удал[её]н`.
- Проверено заглушкой (откатана): 19/19 зелёные, включая tests/test_canary_doctor_owner.py; мутация
  «сторож получает cleanup=True» краснит AC-5.
- Без кода задачи: 13 красных (AC-2, AC-4, AC-1 — AttributeError), 3 зелёных (AC-5, AC-3×2).

## Не сработало
- Составные команды bash с `$`-подстановкой отклоняются.

## Где остановился
- Готово: preflight пройдена.

## Чего не хватило
- Нестыковка указания на гейте (подмена закрытого `doctor._process_cwd`) с запретом guard на
  закрытые имена в долгоживущих файлах — искал исключение в guard, его нет.
