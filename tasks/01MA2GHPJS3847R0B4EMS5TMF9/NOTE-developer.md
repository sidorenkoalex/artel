## Выяснено
Готовы spec_decision_labels, spec_feedback, spec_feedback_html в orchestrator/report.py:181/279/357; подключение к _render на общей выборке :1689. Состояния и pass визита разделены по задачам; парные записи аудита не считают второй вердикт/возврат. A2/D2 проверяют таблицу совместимости, version строго int=1, SHA-256 без восстановления из Git blob. Регламент меток и сравнения следующих десяти задач — docs/operator-gates.md:217.

## Не сработало
guard.py --help трактует аргумент как путь; штатный вызов с PLAN прошёл. Первый пробный вызов helper test_functions_without_mutation_claim с одним аргументом дал TypeError; повтор с base/head вернул [].

## Где остановился
PLAN ready, guard прошёл. tests/test_report.py — 74 passed; после временной мутации sha.lower() → sha новый малый тест упал на unique=2 вместо 1; код восстановлен, plank-run с явным tests/test_report.py снова дал 74 passed, exit 0. Ручной эталон AC-9 и parse → store.journal → report._all_steps в SQLite :memory: совпали, таблица и воспроизведение в PLAN. AC-1/AC-9 остаются manual для Оператора; отметки приёмки не менялись. AST-сравнение подтвердило неизменность всех прежних/зафиксированных методов, импортов, помощников. Добавлен только MetricsHtmlTest.test_early_revision_hex_case_is_same_digest. Карта регенерирована, diff --check чист. Полный набор не запускался; merge/коммита нет, изменения оставлены пульту.

## Чего не хватило
Форма вердикта spec_audit.leave и структура parse потребовали адресного чтения. Для планки общего файла нужен явный путь tests/test_report.py; это было известно из записки test_author.
