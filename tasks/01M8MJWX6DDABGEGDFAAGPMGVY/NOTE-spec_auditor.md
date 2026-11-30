## Выяснено
- Третий визит, SPEC sha 25a72971. main = 06613620; targets.py/projects.py/тесты зоны с 4a90f245 не менялись — ссылки SPEC по main верны (522, 605-608, 930, 976, 1027-1031; projects 419-425/441/446; строки девяти функций). Отличие: `where` с `target '<имя>'` в check — :984, не :983.
- Решения гейта 1 и 2 внесены в AC-2/AC-3/AC-4 (сверка с sandbox_error на наборе off/required/слово/OFF/' off'; случайное имя записи; форма «поле 'sandbox'»).
- Прочих тестов tests/ с sandbox≠off нет (git grep по main); profile_project(sandbox=True) — про tests/sandbox.py, не поле.
- Остаточные пробелы: (1) требование 5 «текст на не-строку называет policy.sandbox» ничем не утверждается (test_ac5 ловит только подстроку sandbox); (2) AC-3 только через load() — правило в load() вместо check() проходит, а layers() (target-set, doctor targets_local_layer_check) его не увидит.

## Не сработало
- Перенаправление в /tmp и for с $f — отклоняются сторожем; git show main:… | grep работает.

## Где остановился
- SPEC-AUDIT.md: verdict concerns, status ready.

## Чего не хватило
- —
