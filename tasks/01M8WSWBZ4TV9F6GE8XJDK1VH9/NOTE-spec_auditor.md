# Записка spec_auditor

## Выяснено
- Второй аудит (SPEC после решения гейта №1). Факты о коде верны; опыт в памяти: база AC-1 → None/None/3/None, AC-3 → 4 и 5, AC-2 → []; правка → 1/2/None/1, 4, 5, одна находка.
- Новое отклонение: признак `not cfile.labelled` один снимает хвост и у файла без метки в отчёте pult-vitest (долгоживущий файл явной пары без шаблона long_lived → labelled=False, acceptance.py:541–542, 566–568); `d [x] > test_ac4_y` база 4 → None; AC его не ловят.
- Существующие тесты не ломаются (имена без `[`).

## Не сработало
- heredoc с `{"..."}` в Bash отклоняется («brace with quote»); опыт — файлом в каталоге документов + runpy, затем task-rm.

## Где остановился
- SPEC-AUDIT.md: verdict concerns, status ready.

## Чего не хватило
- Как получается labelled=False у vitest — через project_profile.long_lived_rule (None без шаблона long_lived).
