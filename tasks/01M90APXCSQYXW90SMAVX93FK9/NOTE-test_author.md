# Записка test_author

## Выяснено
- AC-1–AC-8 — 14 функций test_ac1..test_ac8, дописанных в конец tests/test_notes_module.py (без parametrize, по SPEC). AC-9–AC-20 — 19 тестов в acceptance_tests/test_operator_commit_git.py (группа «разовый»). Стенд: real_git + clone_artel_from_origin, origin с зелёным tests/, AGENTS.md -> CLAUDE.md, хук pre-push (копия логики scripts/git-hooks/pre-push), core.hooksPath у клона.
- Ловушка песочницы schema_root: первые вызовы store.db() засевают счётчики задач (store.seed_task_counters -> coldstart) и зовут gitcmd.in_repo клона. Поэтому в AC-6/AC-7 шпион in_repo ставится ПОСЛЕ подготовки БД, иначе «шпион не вызван» ложно красен.
- Замок полного прогона лежит под config.LOGS (в песочнице), так что с машиной он не конкурирует. В AC-9/AC-11 идёт настоящий прогон через шпиона с real=True: шпион записывает корень прогона, а тест потом проверяет, что каталог снят.
- Валидация стабом корректной реализации (notes.py + строка диспетчера в artel.py): 14/14 и 19/19 зелёные; мутации «нет проверки ссылок» и «журнал канарейки на каждой проверке» ловятся. Стаб снят (`git checkout`), в рабочей копии изменён только tests/test_notes_module.py.

## Не сработало
- Отладочный pytest-файл в каталоге документов сторож роли принял за полный прогон: отлаживал обычным python-скриптом с TmpRootTest.

## Где остановился
Шаг завершён: preflight пройден, планка на базе — 19 failed (assert hasattr), долгоживущие — 14 failed тем же образом.

## Чего не хватило
Знания, что store.db() в песочнице на втором вызове ходит в git клона (coldstart): искал, откуда у шпиона in_repo посторонние вызовы.
