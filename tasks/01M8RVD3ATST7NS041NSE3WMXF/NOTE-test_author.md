# Записка test_author — 01M8RVD3ATST7NS041NSE3WMXF

## Выяснено
- Все AC (1–4) — долгоживущие, в tests/ кодовой ветки:
  - tests/test_01m8rvd3atst7ns041nse3wmxf_amend_shared.py (AC-1..AC-3, medium, 39 случаев, ~4.5 мин; песочница _TransitionSandbox, лок кладёт тест, формы `long`/`plank`);
  - tests/test_01m8rvd3atst7ns041nse3wmxf_normalize_dump.py (AC-4, small). Литерал 3.13 = ast.dump 3.13.12, 3.12 = show_empty=True, 3.11 = 3.12 без type_params — сверено.
- До реализации: 38 из 39 случаев AC-1..3 красны («нет изменений»/«нет расхождения»/TypeError флага); зелёный с рождения — test_ac1_task_without_shared_files_has_no_module_code_manifest. AC-4 красен (AttributeError).
- Стаб реализации (guard.normalize_ast_dump + обработка общих файлов в amend.py) — все тесты зелёные; стаб снят `git checkout`, worktree чист кроме двух новых файлов.
- Сверка Т5 — закрытая; публично держится через box.advance_in_dev() → verifying.
- Стаб поймал: коммит общего файла до проверки трассируемости — тест AC-1 traceability это различает (отказ до записей).

## Не сработало
- Первый вариант стаба коммитил общий файл до проверок — исправлен (стаб, не тесты).

## Где остановился
Готово. preflight — все проверки пройдены. plank-run отвечает «планки нет» — ожидаемо: все тесты долгоживущие, каталог acceptance_tests/ пуст.

## Чего не хватило
Публичной функции сверки перечня Т5 (`_long_lived_manifest_refuses` закрытая) — пришлось через переход in_dev.
