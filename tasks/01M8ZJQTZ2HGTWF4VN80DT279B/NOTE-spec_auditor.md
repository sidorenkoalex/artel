# Записка spec_auditor — 01M8ZJQTZ2HGTWF4VN80DT279B

## Выяснено
- Все адреса ТЗ/SPEC сверены с e9941480 (worktree): tests_writing.py:536/559/662/691/717/721/740/742/746/752, fsm_advance.py:639/885, fsm_merge_gate.py:211, test_lint.py:296/297/375, test_form.py:36/57/64/69, preflight.py:138/159/199/274/315/337/343 — совпадают.
- Опыт: SOURCE из AC даёт ровно 2 находки (test_bad, test_module_rng), form_findings — те же строки; guard-проверки гейта по SOURCE — ни одной находки (нет ложных «::test_plain»).
- Опыт: random_input_findings на «def test_x(:» бросает SyntaxError; guard-проверки гейта долгоживущих файлов (long_lived_errors_from_files, long_lived_group_errors, plank_ban_errors) на неразбираемом файле молчат — ошибку разбора называет сухой сбор (_tests_writing_dry_collect_gate), не guard. Утверждение SPEC треб.1 / AC-2 «ошибку разбора называют проверки guard того же гейта» неточно.
- Опыт: правка 8 литералов — guard.assertion_changes пусто; guard.weakened_helpers называет fixture_source и long_lived_source (смена литерала) — это только запуск поиска вызывающих вне диффа, не находка.
- Сторож SentryTest (test_01m4p4zp...preflight.py:1079) сверяет только функции guard — новая функция tests_writing его не ломает.

- Пробелы критериев: AC-4 не держит новый файл модуля в предпроверке (вызов до `long_lived += new_modules`, preflight.py:315, проходит); состояние «внешний проект» условия не держит никто (tests/test_01m5633…_long_lived_imports.py:128 — внешний образец без зерна, утверждения только о признаке импорта). ADR-0033 А4 такое допускает.

## Не сработало
- Write в /tmp и heredoc в Bash отклоняются; опыт шёл временным файлом в каталоге документов, убран через task-rm.

## Где остановился
- SPEC-AUDIT.md сдан: verdict concerns (Ф1, В2, В3), guard ок.

## Чего не хватило
- Нужно было знать, где на выходе называется ошибка разбора нового файла: это сухой сбор (fsm_advance.py:646), а не guard.
