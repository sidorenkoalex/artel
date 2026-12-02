# Записка test_author

## Выяснено
- AC-1…AC-4 — долгоживущий файл `tests/test_01m8w0w7zgmhs3bre00mxv9yxb_role_missions.py` (pytest, фикстура `tmp_root`); на базе все 8 случаев красны провалом assert (hasattr / фрагменты текста).
- AC-5 — планка `acceptance_tests/test_ac5_other_missions_unchanged.py`, эталоны developer/reviewer/spec_auditor сняты с `role_prompt.py` базы.

## Не сработало
- В шелле шага нет `ls`/`cat` — читать файлы через Read.

## Где остановился
- Готово: планка (AC-5) 6 passed на базе; долгоживущий файл 8 failed на базе (assert). Стаб реализации (публичная `long_lived_author_note(..., artel)`, пункт 2 «в стиле pytest … функция test_ac<n>_», бюджет «в пределах потолка ролей, в обе стороны … командой `budget`») — всё зелёное; стаб откатан, `role_prompt.py` без диффа. preflight — все проверки пройдены.
- AC-3 принимает путь и с id задачи, и с буквальным `<id>`.

## Чего не хватило
- Ничего существенного.
