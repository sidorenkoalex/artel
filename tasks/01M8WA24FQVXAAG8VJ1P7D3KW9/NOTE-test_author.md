# Записка test_author

## Выяснено
- По ADR-0033 А7а (А7б не исполнен): мандатные функции (AC-1–AC-5, ANSWER-1) правит разработчик; критерии нового поведения покрыты разовыми тестами планки. Существующие функции tests/ test_author не правил.
- AC-6 — два метода `test_ac6_*`, дописаны в существующий класс `MapStatsTest` в tests/test_codebase_map.py (новый класс дал бы «код вне тестовых функций изменён»).
- Планка: test_fresh_map_choice.py (AC-1–4, TmpRootTest + заглушка git с rev-parse), test_map_build_cache.py (AC-7), test_fake_python3_real_git.py (AC-5, песочница BriefStaleMapSandbox), test_three_roles_get_built_projection.py (AC-8, real_git), test_external_task_no_map_build.py (AC-9, ExternalBriefSandbox); общий _brief_map.py.
- База: все 11 тестов планки и 2 метода AC-6 красны на assert. Временный стаб (build_text/content_without_sha, кэш по (ROOT, sha)) — всё зелёное; мутации «без сверки содержимым» и «без кэша» ловятся AC-2/AC-7. Стаб откатан `git checkout --`.
- Граница компонента брифа срезает хвостовые `\n` тела — AC-8 сравнивает проекцию через rstrip("\n").
- preflight: все проверки пройдены.
- Визит 2 (отказ advance): `_brief_map.py:60` писал SPEC песочничной задачи через `config.TASKS / TASK` — guard счёл это чтением артефакта с диска. Заменено на `root / "tasks" / TASK` (временный корень TmpRootTest); то же в test_three_roles_get_built_projection.py. Неиспользуемый импорт config из _brief_map убран. Планка: 11 failed на assert; preflight пройден.
- Отказ трассируемости «нет теста» для всех AC при наличии тестов в черновике — переход читает acceptance_tests/ со ссылки документов; preflight это не проверяет. Вероятно, на момент прошлого перехода черновик ещё не был в ссылке.

## Не сработало
- `ls`, `cat` в Bash недоступны (PATH роли) — Read/python3/grep.

## Где остановился
- Шаг закончен.

## Чего не хватило
- Явного правила в скиле test-authoring, кто покрывает AC «правка существующей функции» до А7б — нашёл в docs/adr/0033-test-suite-rules.md А7а.
