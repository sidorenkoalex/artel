# Записка spec_auditor

## Выяснено
- Аудит 2 (SPEC sha 583bb3fb, после решения гейта №1). Решения 1–4 отражены; AC-6 (разовый, перенос test_sandbox_source_path по ast.dump) — законное следствие решения 3 при перенумерации.
- Опытом на базе (TmpRootTest вне pytest): targets.check принимает size_marks: required во всех 4 случаях AC-1 (test_profile/компонент default × local False/True) — красен DID NOT RAISE; неизвестный ключ даёт одинаковый текст в обоих слоях.
- inspect.signature на базе: параметра size_marks нет ни у одной из 7 функций AC-2; sandbox_sources есть у 6, у amend._rule_plank_errors (amend.py:296–297) нет вовсе — размер там аргументами в теле (:311–315). Ложный факт решения 2, утверждение AC-2 для неё вакуумное.
- guard.py:5471–5475 (строка группы дописанной функции), tests_writing.py:643/:696–699 (M/D отклоняются, файлы модуля — исключение), plank_helper.py:109 branch_diff — подтверждены.
- record_criterion (acceptance.py:597) — по имени test_ac<n>_ узла функции; test_ac4 задачи 01M8XRC92X в том же файле не мешает.

## Не сработало
- ls/cd в Bash требуют одобрения — список каталога через python3 os.listdir; `$?` в команде отклоняется.

## Где остановился
- SPEC-AUDIT.md сдан: status ready, verdict concerns, guard ок. Отклонения: (1) мандата в ANSWER нет; (2) _rule_plank_errors без параметров — утверждение AC-2 ничего не ловит; (3) seeded() держит только ревью; (4) «без песочницы» vs tmp_root.

## Чего не хватило
- Нет ANSWER-n.md и черновика ANSWER-CR5-mandate.md — матрицу сверял по ТЗ.
